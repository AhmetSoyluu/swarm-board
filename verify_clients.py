"""Ask installed CLIs for their skill registries. Sends no user prompt or model turn."""

from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

WANTED = {"swarm", "teamwork"}
OPTIONAL = {"neon-agy", "codex-astra"}


def executable(name):
    program = shutil.which(name)
    if not program:
        raise RuntimeError("CLI not found on PATH")
    return program


def claude(wanted=WANTED):
    request = {
        "type": "control_request",
        "request_id": "registry",
        "request": {"subtype": "initialize"},
    }
    p = subprocess.run(
        [
            executable("claude"),
            "-p",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--verbose",
            "--strict-mcp-config",
            "--no-session-persistence",
        ],
        input=json.dumps(request) + "\n",
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=40,
    )
    for line in p.stdout.splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if data.get("type") == "control_response":
            commands = data.get("response", {}).get("response", {}).get("commands", [])
            return {
                c["name"]
                for c in commands
                if c.get("name") in wanted
                and (c["name"] in OPTIONAL or ("/" + c["name"]) in c.get("description", ""))
            }
    raise RuntimeError("No Claude command registry returned")


def codex(wanted=WANTED):
    proc = subprocess.Popen(
        [executable("codex"), "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    lines = queue.Queue()

    def reader():
        try:
            for line in proc.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    def send(method, params, req=None):
        d = {"method": method, "params": params}
        if req is not None:
            d["id"] = req
        proc.stdin.write(json.dumps(d) + "\n")
        proc.stdin.flush()

    def receive(req):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            line = lines.get(timeout=max(0.01, end - time.monotonic()))
            if line is None:
                break
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("id") == req:
                if "error" in msg:
                    raise RuntimeError("Codex registry request was rejected")
                return msg.get("result", {})
        raise RuntimeError("No Codex skill registry returned")

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    try:
        send("initialize", {"clientInfo": {"name": "swarm_board_check", "version": "1.0.0"}}, 1)
        receive(1)
        send("initialized", {})
        send("skills/list", {"cwds": [str(Path.cwd())], "forceReload": True}, 2)
        batches = receive(2).get("data", [])
        names = set()
        for batch in batches:
            for skill in batch.get("skills", []):
                key = skill.get("name")
                if key not in wanted or not skill.get("enabled"):
                    continue
                path = Path(skill["path"]).resolve()
                expected = (Path.home() / ".agents" / "skills" / key / "SKILL.md").resolve()
                if path == expected and (
                    key in OPTIONAL or "$" + key in skill.get("description", "")
                ):
                    names.add(key)
        return names
    finally:
        proc.stdin.close()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
        th.join(2)
        proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("both", "codex", "claude"), default="both")
    parser.add_argument(
        "--hybrid", action="store_true", help="Also require the optional standalone skills"
    )
    opts = parser.parse_args()
    wanted = WANTED | OPTIONAL if opts.hybrid else WANTED
    failed = False
    for name, check in [("claude", claude), ("codex", codex)]:
        if opts.target not in ("both", name):
            continue
        try:
            found = check(wanted)
            print(name, "registered", ", ".join(sorted(found)) or "none")
            failed |= found != wanted
        except (OSError, RuntimeError, queue.Empty, subprocess.TimeoutExpired) as exc:
            print(name, "registration check failed", type(exc).__name__, file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
