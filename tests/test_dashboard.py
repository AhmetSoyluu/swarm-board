"""Loopback server integration. Each fixture uses a private ephemeral port."""

import contextlib
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime" / "scripts"))
from dashboard import Server, launch
from swarm_core import create


class Dashboard(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.run = create(folder.name, "Fixture")
        self.server = Server(folder.name, self.run)
        self.th = threading.Thread(target=self.server.loop, args=(30,), daemon=True)
        self.th.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.stop.set()
        self.th.join(timeout=3)
        self.server.server_close()

    def get(self, path="/api/state", **opts):
        return self.call("GET", path, **opts)

    def post(self, data, **opts):
        return self.call("POST", "/api/message", body=json.dumps(data), **opts)

    def call(self, method, path, body=None, headers=None, auth=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        h = {"Content-Type": "application/json", "Origin": "http://" + self.server.address}
        if auth:
            h["X-Swarm-Key"] = self.server.key
        h.update(headers or {})
        try:
            conn.request(method, path, body=body, headers=h)
            res = conn.getresponse()
            return res.status, dict(res.getheaders()), res.read()
        finally:
            conn.close()

    def test_only_bundled_assets(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        for path in ["/", "/app.js", "/mark.svg", "/style.css"]:
            status, headers, body = self.get(path, auth=False)
            self.assertEqual(status, 200)
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
            self.assertNotIn(self.server.key.encode(), body)
        for path in [
            "/../scripts/swarm.py",
            "/index.html",
            "/scripts",
            "/api/approve",
            "/api/execute",
        ]:
            self.assertEqual(self.get(path)[0], 404)

    def test_browser_launch_does_not_print_key(self):
        capture = io.StringIO()
        with (
            patch("dashboard.webbrowser.open", return_value=True) as opener,
            patch.object(Server, "loop"),
        ):
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                launch(self.server.project, self.run, open=True)
        url = opener.call_args.args[0]
        self.assertTrue(url.startswith("http://127.0.0.1:"))
        self.assertNotIn(url.split("#")[1], capture.getvalue())

    def test_invalid_authentication_origin_and_host(self):
        self.assertEqual(self.get(auth=False)[0], 403)
        for header in [
            {"X-Swarm-Key": "different"},
            {"Host": "localhost.invalid"},
            {"Origin": "null"},
            {"Origin": "https://other.invalid"},
            {"Sec-Fetch-Site": "cross-site"},
        ]:
            self.assertEqual(self.get(headers=header)[0], 403)
            self.assertEqual(self.post({}, headers=header)[0], 403)

    def test_user_only_inert_post_idempotent_and_incremental(self):
        payload = {"to": "coordinator", "key": "trial", "text": "<script>anything</script>"}
        first = self.post(payload)
        self.assertEqual(first[0], 200)
        self.assertEqual(self.post(payload)[2], first[2])
        self.assertEqual(self.post(dict(payload, name="coordinator"))[0], 400)
        self.assertEqual(self.post(dict(payload, op="approve"))[0], 400)
        self.assertEqual(self.post(dict(payload, text="different"))[0], 400)
        self.assertEqual(self.post(dict(payload, to="unknown", key="other"))[0], 400)
        status, headers, body = self.get("/api/state?after=1")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(len(data["events"]), 1)
        self.assertEqual(data["events"][0]["sender"], "user")
        self.assertEqual(data["events"][0]["body"], payload["text"])
        self.assertNotIn("session", data["run"])
        self.assertEqual(
            self.get("/api/state?after=2", headers={"If-None-Match": headers["ETag"]})[0], 304
        )

    def test_invalid_body_and_cursor(self):
        self.assertEqual(self.post([], headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.post({"text": "a" * 33000})[0], 413)
        for value in ("-1", "text", str(2**90)):
            self.assertEqual(self.get("/api/state?after=" + value)[0], 400)


if __name__ == "__main__":
    unittest.main()
