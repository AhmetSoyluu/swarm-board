#!/usr/bin/env python3
"""Install explicit user skills without changing host configuration or agent limits."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
FILES = (
    "scripts/swarm.py",
    "scripts/hybrid.py",
    "scripts/swarm_core.py",
    "scripts/recovery.py",
    "scripts/continuation.py",
    "scripts/teamwork.py",
    "scripts/dashboard.py",
    "scripts/terminal.py",
    "scripts/queue_items.py",
    "references/scale.md",
    "references/dispatch.md",
    "references/hybrid.md",
    "references/alanlar.md",
    "web/app.js",
    "web/style.css",
    "web/index.html",
    "web/mark.svg",
)
MARKER = ".swarm-board.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bundle(host, skill):
    adapter = SOURCE / "adapters" / host / skill
    payload = {"SKILL.md": (adapter / "SKILL.md").read_bytes()}
    if host == "codex":
        payload["agents/openai.yaml"] = (adapter / "agents/openai.yaml").read_bytes()
    selected = list(FILES)
    if skill == "teamwork":
        selected.append("references/teamwork.md")
        selected.append("references/continue.md")
    if host == "claude" and skill == "swarm":
        selected.append("scripts/board.py")
    for path in selected:
        f = SOURCE / "runtime" / path
        if f.is_symlink() or not f.resolve().is_relative_to(SOURCE):
            raise ValueError("Unexpected runtime path")
        payload[path] = f.read_bytes()
    marker = {
        "format": 1,
        "client": host,
        "skill": skill,
        "sha256": {k: sha(v) for k, v in payload.items()},
    }
    payload[MARKER] = (json.dumps(marker, sort_keys=True, indent=2) + "\n").encode("ascii")
    return payload


def safe(path):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Refusing a redirected skill or backup path: " + str(path))
    return path


def identical(path, payload):
    if not path.is_dir():
        return False
    found = set()
    for item in path.rglob("*"):
        safe(item)
        if item.is_file():
            name = item.relative_to(path).as_posix()
            if name not in payload or item.read_bytes() != payload[name]:
                return False
            found.add(name)
        elif not item.is_dir():
            raise ValueError("Unexpected entry in " + str(path))
    return found == set(payload)


def write_stage(folder, payload):
    folder.mkdir(mode=0o700)
    for name, data in payload.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    if not identical(folder, payload):
        raise OSError("Staged files failed verification")


def roots(home=None):
    base = (Path.home() if home is None else Path(home)).expanduser().resolve()
    claude = base / ".claude"
    if home is None and os.environ.get("CLAUDE_CONFIG_DIR"):
        claude = Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser().resolve()
    return {"claude": claude, "codex": base / ".agents"}


def install(target="both", home=None, check=False, dry_run=False, upgrade=False):
    dest = roots(home)
    changes = []
    hosts = ["claude", "codex"] if target == "both" else [target]
    for host in hosts:
        base = safe(dest[host])
        skills = safe(base / "skills")
        for name in ("swarm", "teamwork"):
            path = safe(skills / name)
            if path.exists() and not path.is_dir():
                raise ValueError("Expected skill directory: " + str(path))
            payload = bundle(host, name)
            if identical(path, payload):
                print("verified", host, name)
                continue
            print("update" if path.exists() else "install", host, name, path)
            if path.exists() and not (upgrade or check or dry_run):
                raise ValueError(
                    "Existing skill differs. Inspect first and use --upgrade to back it up."
                )
            changes.append((base, path, payload))
    if check:
        return 1 if changes else 0
    if dry_run or not changes:
        return 0

    tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(5)
    staged = []
    applied = []
    try:
        # Stage outside skills/ so a backup or partial install is never discovered as a command.
        for base, path, payload in changes:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            backup = safe(base / "swarm-board-backups") / tag
            backup.mkdir(mode=0o700, parents=True, exist_ok=True)
            stage = safe(backup / ("new-" + path.name))
            write_stage(stage, payload)
            staged.append((stage, path, backup / path.name, payload))
        for stage, path, old, payload in staged:
            safe(path)
            had_old = path.exists()
            if had_old:
                if not upgrade:
                    raise ValueError(
                        "Destination appeared during install. Retry after inspecting it."
                    )
                path.rename(old)
                print("backup", old)
            applied.append((stage, path, old, had_old))
            stage.rename(path)
            if not identical(path, payload):
                raise OSError("Installed files failed verification")
            print("installed", path)
    except BaseException:
        for stage, path, old, had_old in reversed(applied):
            if not stage.exists() and path.exists():
                path.rename(stage)
            if had_old and not path.exists():
                old.rename(path)
        raise
    for parent in {stage.parent for stage, _, _, _ in staged}:
        if not any(parent.iterdir()):
            parent.rmdir()
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", choices=("claude", "codex", "both"), default="both")
    p.add_argument("--home", type=Path, help="test in a separate home directory")
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--check", action="store_true", help="read back all installed bytes, exit 1 if different"
    )
    group.add_argument("--dry-run", action="store_true")
    group.add_argument(
        "--upgrade", action="store_true", help="back up existing skill folders before replacement"
    )
    if sys.version_info < (3, 10):
        print("Python 3.10 or newer is required.", file=sys.stderr)
        return 2
    try:
        return install(**vars(p.parse_args()))
    except (OSError, ValueError) as exc:
        print("Installation stopped:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
