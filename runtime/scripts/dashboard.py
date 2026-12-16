"""Small loopback-only dashboard. No uploads, arbitrary paths or shell commands."""

from __future__ import annotations

import hmac
import json
import secrets
import sqlite3
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from swarm_core import board, db_path, dump, need

WEB = Path(__file__).resolve().parents[1] / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "SwarmBoard"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *args):
        pass

    def send(self, status, body=b"", mime="application/json", etag=None):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; "
            "style-src 'self'; img-src 'self'; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        if etag:
            self.send_header("ETag", etag)
        self.end_headers()
        self.wfile.write(body)

    def origin_ok(self, write=False):
        host = self.server.address
        origin = self.headers.get("Origin")
        return (
            self.headers.get("Host") == host
            and (origin == "http://" + host or (origin is None and not write))
            and self.headers.get("Sec-Fetch-Site", "same-origin") in ("none", "same-origin")
        )

    def authorized(self):
        token = self.headers.get("X-Swarm-Key", "")
        return token.isascii() and hmac.compare_digest(token, self.server.key)

    def do_GET(self):
        s = self.server
        if not self.origin_ok():
            return self.send(403)
        try:
            request = urlsplit(self.path)
            if request.netloc or request.scheme:
                return self.send(400)
            if request.path in ASSETS:
                filename, mime = ASSETS[request.path]
                return self.send(200, (WEB / filename).read_bytes(), mime)
            if request.path != "/api/state":
                return self.send(404)
            if not self.authorized():
                return self.send(403)
            after = int(parse_qs(request.query).get("after", ["0"])[0])
            need(0 <= after < 2**63, "Bad cursor")
            s.last_client = time.monotonic()
            stamp = db_path(s.project, s.run).stat().st_mtime_ns
            with board(s.project, s.run) as h:
                last = h.last()
                etag = f'"{last}-{stamp}"'
                if after == last and self.headers.get("If-None-Match") == etag:
                    return self.send(304)
                data = h.snapshot(after)
            self.send(200, dump(data).encode(), etag=etag)
        except (ValueError, OverflowError):
            self.send(400)
        except (sqlite3.Error, OSError):
            self.send(503)

    def do_POST(self):
        s = self.server
        if not self.origin_ok(True) or not self.authorized():
            return self.send(403)
        if self.path != "/api/message":
            return self.send(404)
        if (
            self.headers.get_content_type() != "application/json"
            or "Transfer-Encoding" in self.headers
        ):
            return self.send(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                return self.send(413)
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            need(isinstance(data, dict) and set(data) == {"text", "to", "key"}, "Bad message")
            need(all(isinstance(v, str) and v.strip() for v in data.values()), "Bad message")
            with board(s.project, s.run, True) as h:
                reply = h.apply(
                    [{"op": "post", "text": data["text"], "to": data["to"], "name": "user"}],
                    key="panel-" + data["key"],
                )
                if h.info()["mode"] == "teamwork":
                    h.team.export()
            s.last_client = time.monotonic()
            self.send(200, dump(reply[0]).encode())
        except (ValueError, RecursionError, TypeError, OverflowError):
            self.send(400)
        except (sqlite3.Error, OSError):
            self.send(503)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, project, run, port=0):
        need(0 <= port <= 65535, "Invalid port")
        db_path(project, run)
        self.project, self.run = project, run
        self.last_client = time.monotonic()
        self.key = secrets.token_urlsafe(32)
        self.stop = threading.Event()
        super().__init__(("127.0.0.1", port), Handler)
        self.address = "127.0.0.1:" + str(self.server_port)
        self.url = "http://" + self.address + "/#" + self.key

    def handle_error(self, request, client_address):
        # No request details or tokens in logs on disconnect.
        pass

    def loop(self, timeout):
        self.timeout = 0.5
        check_at = 0
        while not self.stop.is_set() and time.monotonic() - self.last_client < timeout:
            self.handle_request()
            if time.monotonic() >= check_at:
                with board(self.project, self.run, True) as h:
                    alert = h.scan()["alert"]
                    if alert and h.info()["mode"] == "teamwork":
                        h.team.export()
                check_at = time.monotonic() + 2


def launch(project, run, terminal=False, open=False, timeout=1800, port=0):
    need(timeout > 0, "Timeout must be positive")
    if terminal:
        from terminal import show

        return show(project, run)
    with Server(project, run, port) as server:
        # Opening from a host skill must not put the bearer key in its transcript.
        if open:
            need(
                webbrowser.open(server.url, new=2),
                "Browser unavailable. Use board in a local terminal.",
            )
            print("Opened private local board. Ctrl+C closes it.", flush=True)
        else:
            print(server.url, flush=True)
            print("Private local board. Keep this URL local. Ctrl+C closes it.", file=sys.stderr)
        server.loop(timeout)
