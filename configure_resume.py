#!/usr/bin/env python3
"""Opt in to an exact 'devam' rule in the two user instruction files."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install import MARKER, roots, safe, sha  # noqa: E402

BEGIN = "<!-- swarm-board:devam:start -->"
END = "<!-- swarm-board:devam:end -->"


def rule(host, folder):
    script = (folder / "scripts/swarm.py").as_posix()
    guide = (folder / "references/continue.md").as_posix()
    if any(ch in script for ch in '`"$\r\n'):
        raise ValueError("Use a plain installation path for the continuation command")
    contact = "SendMessage" if host == "claude" else "followup_task"
    python = "python"
    if host == "codex" and os.name == "nt":
        python = '& "$PSHOME/../../python/python.exe"'
    fallback = " If the bundled Python is absent, use python." if python.startswith("&") else ""
    return (
        f"{BEGIN}\n"
        "Only when the entire user message is `devam` (trim and ignore case), "
        "first check for an existing Teamwork run in this project. Run "
        f'`{python} -I -B -X utf8 "{script}" --project . devam`.{fallback} '
        "On `none` continue normally. Otherwise read "
        f"`{guide}` and follow it before changes. "
        f"Use {contact} individually on every returned agent, wait for replies, "
        "and use the ticket to transfer only confirmed losses. "
        "Never treat a missing list entry as a failed contact. Preserve approvals. "
        "Continue through required gates and finish unless blocked.\n"
        f"{END}\n"
    )


def merged(previous, block):
    before = previous.decode("utf-8")
    bom = "\ufeff" if before.startswith("\ufeff") else ""
    before = before.removeprefix(bom)
    if not block and BEGIN not in before and END not in before:
        return previous
    if BEGIN not in before and END not in before:
        # Prepending when the file has no final newline keeps removal byte-exact.
        if before and not before.endswith("\n"):
            return (bom + block + before).encode()
        return (bom + before + block).encode()
    if (
        before.count(BEGIN) != 1
        or before.count(END) != 1
        or before.index(BEGIN) > before.index(END)
    ):
        raise ValueError("Ambiguous or incomplete managed block. No edit made")
    start = before.index(BEGIN)
    end = before.index(END) + len(END)
    if (start and before[start - 1] != "\n") or (
        end < len(before) and not before[end:].startswith(("\n", "\r\n"))
    ):
        raise ValueError("Managed markers must be on their own lines")
    suffix = (
        before[end:].removeprefix("\r\n")
        if before[end:].startswith("\r\n")
        else before[end:].removeprefix("\n")
    )
    return (bom + before[:start] + block + suffix).encode()


def read(path):
    safe(path)
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe instruction file")
    return path.read_bytes()


def save(path, old, new):
    safe(path.parent).mkdir(parents=True, exist_ok=True)
    if read(path) != old:
        raise ValueError("Instructions changed concurrently")
    if new is None:
        path.unlink()
        return
    temp = path.with_name(".devam-" + secrets.token_hex(10))
    try:
        with temp.open("xb") as stream:
            stream.write(new)
        if read(path) != old:
            raise ValueError("Instructions changed concurrently")
        if old is None:
            temp.rename(path)
        else:
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def configure(target="both", home=None, check=False, dry_run=False, remove=False):
    locations = roots(home)
    codex = (
        Path(home).resolve() / ".codex"
        if home is not None
        else Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
    )
    changes = []
    for host in ("claude", "codex") if target == "both" else (target,):
        folder = safe(locations[host] / "skills/teamwork")
        if host == "claude":
            path = safe(locations[host] / "CLAUDE.md")
        else:
            override = codex / "AGENTS.override.md"
            path = override if (read(override) or b"").strip() else codex / "AGENTS.md"
        old = read(path)
        if not remove:
            marker = json.loads(read(folder / MARKER) or b"{}")
            if marker.get("client") != host or marker.get("skill") != "teamwork":
                raise ValueError("Install Teamwork for " + host + " first")
            for k in (
                "scripts/swarm.py",
                "scripts/continuation.py",
                "scripts/swarm_core.py",
                "references/continue.md",
                "SKILL.md",
            ):
                v = read(folder / k)
                if v is None or sha(v) != marker.get("sha256", {}).get(k):
                    raise ValueError("Install or verify the current Teamwork skill before enabling")
        new = merged(old or b"", "" if remove else rule(host, folder))
        if new == (old or b""):
            print("verified", host, path.name)
        else:
            changes.append((path, old, new))
            print("remove" if remove else "configure", host, path)
    if check or dry_run:
        return int(check and bool(changes))
    applied = []
    for path, old, _ in changes:
        if old is not None:
            dest = safe(path.parent / "swarm-board-backups") / ("devam-" + secrets.token_hex(8))
            dest.mkdir(parents=True, exist_ok=False)
            with (dest / path.name).open("xb") as f:
                f.write(old)
    try:
        for path, old, new in changes:
            save(path, old, new)
            applied.append((path, old, new))
            if read(path) != new:
                raise OSError("Failed to verify instructions")
    except BaseException:
        for path, old, new in reversed(applied):
            save(path, new, old)
        raise
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, help="separate home for a test installation")
    parser.add_argument("--target", choices=["both", "claude", "codex"], default="both")
    parser.add_argument(
        "--remove", action="store_true", help="remove only the managed instructions"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    try:
        raise SystemExit(configure(**vars(parser.parse_args())))
    except (ValueError, OSError) as e:
        print("Configuration stopped:", e, file=sys.stderr)
        raise SystemExit(2) from e
