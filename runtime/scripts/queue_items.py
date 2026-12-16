"""Disk-backed work ledger for a single Swarm job. No network or model calls."""

import argparse
import contextlib
import json
import sqlite3
import sys
from pathlib import Path


def records(path):
    with path.open(encoding="utf-8-sig") as src:
        for n, line in enumerate(src, 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            if (
                not isinstance(obj, dict)
                or not isinstance(obj.get("id"), str)
                or not obj["id"].strip()
            ):
                raise ValueError(f"Missing string id at line {n}")
            yield obj


def compact(record):
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"))


def update(db, args):
    action = args.action
    if action == "add":
        db.execute("""CREATE TABLE IF NOT EXISTS units (
          id TEXT PRIMARY KEY NOT NULL, data TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
          batch TEXT, evidence TEXT, agent TEXT)""")
        db.execute("CREATE INDEX IF NOT EXISTS by_state ON units(state)")
        for obj in records(args.file):
            db.execute("INSERT INTO units(id,data) VALUES (?,?)", (obj["id"], compact(obj)))
    elif action == "take":
        if args.count <= 0:
            raise ValueError("Count must be positive")
        if (
            not args.batch.strip()
            or db.execute("SELECT 1 FROM units WHERE batch=?", (args.batch,)).fetchone()
        ):
            raise ValueError("Supply a fresh batch ID")
        rows = list(
            db.execute(
                "SELECT id,data FROM units WHERE state='pending' ORDER BY rowid LIMIT ?",
                (args.count,),
            )
        )
        if not rows:
            raise ValueError("No pending work")
        # Save the exact assignments. An existing file is never overwritten.
        with args.file.open("x", encoding="utf-8") as dst:
            for key, data in rows:
                dst.write(data + "\n")
                db.execute(
                    "UPDATE units SET state='assigned', batch=? WHERE id=?", (args.batch, key)
                )
    elif action == "record":
        for obj in records(args.file):
            state = obj.get("state")
            if state not in ("done", "blocked"):
                raise ValueError("Use done or blocked")
            proof = obj.get("evidence")
            if not isinstance(proof, str) or not proof.strip():
                raise ValueError("Evidence or a specific blocker is required")
            agent = obj.get("agent") or None
            cursor = db.execute(
                """UPDATE units SET state=?, evidence=?, agent=?
                         WHERE id=? AND batch=? AND state='assigned'""",
                (state, proof, agent, obj["id"], args.batch),
            )
            if cursor.rowcount != 1:
                raise ValueError("Unknown, repeated or unassigned item. Inspect batch.")
    elif action == "retry":
        for obj in records(args.file):
            cursor = db.execute(
                """UPDATE units SET state='pending',batch=NULL,evidence=NULL,agent=NULL
                            WHERE id=? AND batch=? AND state='blocked'""",
                (obj["id"], args.batch),
            )
            if cursor.rowcount != 1:
                raise ValueError(
                    "Only reconciled blocked items from this batch can return to pending"
                )


def report(db, args):
    counts = dict.fromkeys(("pending", "assigned", "done", "blocked"), 0)
    counts.update(db.execute("SELECT state, COUNT(*) FROM units GROUP BY state"))
    counts["total"] = sum(counts.values())
    counts["distinct_reported_agents"] = db.execute(
        "SELECT COUNT(DISTINCT agent) FROM units"
    ).fetchone()[0]
    if args.action == "status" and args.export:
        with args.export.open("x", encoding="utf-8") as dst:
            for key, state, batch, proof, agent in db.execute(
                "SELECT id,state,batch,evidence,agent FROM units ORDER BY rowid"
            ):
                dst.write(
                    compact(dict(id=key, state=state, batch=batch, evidence=proof, agent=agent))
                    + "\n"
                )
    print(compact(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("add").add_argument("file", type=Path)
    for action in ("take", "record", "retry"):
        cmd = sub.add_parser(action)
        cmd.add_argument("batch")
        if action == "take":
            cmd.add_argument("count", type=int)
        cmd.add_argument("file", type=Path)
    sub.add_parser("status").add_argument("--export", type=Path)
    args = parser.parse_args()
    fresh = not args.db.exists()
    if fresh and args.action != "add":
        raise ValueError("No such work ledger")
    if args.db.is_symlink() or not args.db.name.endswith(".swarm.sqlite"):
        raise ValueError("Use a dedicated <job>.swarm.sqlite file")
    mode = "ro" if args.action == "status" else ("rwc" if fresh else "rw")
    url = args.db.resolve().as_uri() + "?mode=" + mode
    with contextlib.closing(sqlite3.connect(url, uri=True)) as db:
        with db:
            db.execute("BEGIN" if mode == "ro" else "BEGIN IMMEDIATE")
            if not fresh and db.execute("PRAGMA application_id").fetchone()[0] != 0x5357524D:
                raise ValueError("Not a Swarm ledger")
            if fresh:
                db.execute("PRAGMA application_id = 0x5357524D")
            update(db, args)
        report(db, args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, sqlite3.Error) as exc:
        print(f"Swarm ledger: {exc}", file=sys.stderr)
        sys.exit(2)
