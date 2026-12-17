#!/usr/bin/env python3
"""Local Swarm Board CLI. Run with python -I -B -X utf8."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

# Python -I intentionally removes the current directory from import search.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from swarm_core import (
    CODEX_EFFORTS,
    CODEX_ORCHESTRATOR,
    OPINION_REASONS,
    RUN,
    Invalid,
    board,
    create,
    dump,
    need,
    resolve_run,
    runs,
)


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--project", type=Path, help="project root, required for Teamwork setup")
    p.add_argument("--run", help="explicit run ID, also supports cross-session handoff")
    p.add_argument(
        "--session", help="host session ID for local member recovery. Run discovery uses a digest"
    )
    p.add_argument("--mode", choices=("swarm", "teamwork"))
    p.add_argument("--key", help="idempotency key for a write or batch")
    subs = p.add_subparsers(dest="operation", required=True)

    def cmd(key, *args, help=None):
        s = subs.add_parser(key, help=help, allow_abbrev=False)
        for arg in args:
            s.add_argument(arg)
        return s

    for action in ("init", "teamwork"):
        s = cmd(
            action, "title", help="start Swarm" if action == "init" else "draft a Teamwork request"
        )
        s.add_argument("--host", choices=("claude", "codex", "local", "demo"), default="local")
        s.add_argument("--idle", type=float, default=180, metavar="SECONDS")
        if action == "init":
            s.add_argument("--plan", metavar="FILE")
        else:
            s.add_argument("--scope", metavar="FILE", required=True)

    cmd("list", help="list this session's runs")
    cmd("status", help="one compact JSON summary")
    cmd("line", help="single-line status for a terminal")
    s = cmd("devam", help="Find an open Teamwork run and check each original native agent")
    s.add_argument("--host", choices=("claude", "codex"), help="defaults to the installed client")
    s.add_argument("--ticket", help="apply one complete set of host probe outcomes")
    s.add_argument("--alive", action="append", default=[], metavar="NAME=ECHO")
    s.add_argument("--lost", action="append", default=[], metavar="NAME=ERROR_CODE")
    s.add_argument("--unknown", action="append", default=[], metavar="NAME")
    s.add_argument("--report", help="large teams: JSON object with alive, lost and unknown lists")
    s = cmd("reconcile", help="Preview native agents from a different host session")
    s.add_argument("--session", dest="new_session", help="current host session ID")
    s.add_argument("--apply", action="store_true", help="retire the listed agents after checking")
    s = cmd("rehydrate", "name", help="transfer unfinished work to a fresh agent and write a brief")
    s.add_argument("--as", dest="replacement", required=True)
    cmd("plan", "file", help="add a task DAG from JSON, - reads stdin")
    cmd("apply", "file", help="atomic array of JSON operations, - reads stdin")
    s = cmd("next", help="list a conflict-free dispatch wave")
    s.add_argument("--limit", type=int, help="actual available slots")
    s.add_argument("--as", dest="name")
    s.add_argument(
        "--briefs", action="store_true", help="include only each assignment's relevant context"
    )
    cmd("brief", "task", help="one worker's brief and dependency results")
    s = cmd("bind", "name", "handle")
    s.add_argument("--model", default="")
    s.add_argument("--effort", choices=CODEX_EFFORTS, help="recovered Codex manager effort")
    s = cmd("start", "task")
    s.add_argument("--as", dest="name", required=True)
    s.add_argument("--handle")
    s.add_argument("--native-reason", choices=("private", "opt-out"))
    cmd("submit", "task", "result").add_argument("--as", dest="name", required=True)
    cmd("review", "task", "verdict", "evidence").add_argument("--as", dest="name", required=True)
    s = cmd(
        "opinion",
        "subject",
        "name",
        "handle",
        "reason",
        "question",
        "evidence",
        help="Record a fresh Codex Sol third opinion during review",
    )
    s.add_argument("--model", required=True)
    s.add_argument("--effort", required=True, choices=CODEX_EFFORTS)
    s.add_argument("--gate", action="store_true", help="Subject is the active Neon gate member")
    s.epilog = "Allowed reasons: " + ", ".join(OPINION_REASONS)
    s = cmd("post", "text", help="mention @name, @group, or @all")
    s.add_argument("--as", dest="name", default="coordinator")
    s.add_argument("--to")
    s.add_argument("--task")
    s = cmd("inbox", "name")
    s.add_argument("--after", type=int)
    s.add_argument("--limit", type=int)
    cmd("ack", "name").add_argument("seq", type=int)
    cmd("pause", "name", "reason").add_argument("--note", default="")
    cmd("resume", "name", "note")
    cmd("retire", "name", "reason").add_argument("--replace")
    s = cmd("usage", "name")
    s.add_argument("input_tokens", type=int)
    s.add_argument("output_tokens", type=int)
    cmd("scan", help="evaluate idle monitor once")
    for key in ("events", "snapshot", "listen", "routes"):
        s = cmd(key)
        s.add_argument("--after", type=int, default=0)
        if key in ("events", "routes"):
            s.add_argument("--limit", type=int)
        if key == "listen":
            s.add_argument("--as", dest="name")
            s.add_argument("--timeout", type=float, default=60)
    s = cmd("board", help="loopback web board or local terminal")
    s.add_argument("--terminal", action="store_true")
    s.add_argument("--open", action="store_true", help="open the local URL in a browser")
    s.add_argument(
        "--timeout", type=int, default=1800, help="exit after this many seconds without clients"
    )
    s.add_argument("--port", type=int, default=0)
    cmd("scratch", "name", help="create a private per-agent scratch directory")
    cmd("artifacts", help="refresh REQUEST, PLAN and PROGRESS in the run directory")
    cmd("revise", "file", help="replace the draft and invalidate the previous decision")
    cmd(
        "approve",
        "digest",
        "confirmation",
        help="record an explicit human decision for this digest",
    )
    cmd("roadmap", "file", help="JSON array of milestones")
    lead = cmd("lead", help="record the Codex Swarm orchestrator and its selected effort")
    lead.add_argument("--handle", help="only for a dedicated native manager")
    begin = cmd("begin", "milestone", "name", "handle", help="bind a fresh milestone orchestrator")
    handoff = cmd(
        "handoff", "name", "handle", "summary", help="hand off mid-milestone to a fresh manager"
    )
    for s in (lead, begin, handoff):
        s.add_argument("--model", required=s is lead, help="confirmed Codex orchestrator model")
        s.add_argument("--effort", required=s is lead, choices=CODEX_EFFORTS)
    s = cmd("gate", "kind", "name", "handle", "verdict", "evidence")
    s.add_argument("--native-reason", choices=("private", "opt-out"))
    s.add_argument("--proof", dest="proofs", action="append")
    s.add_argument("--attest", action="append")
    s.add_argument("--covers", action="append")
    cmd("checkpoint", "summary", help="seal a cleared milestone")
    cmd("finish", "summary", help="close a fully verified run")
    return p.parse_args(argv)


def read_json(path):
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
    return json.loads(text.lstrip("\ufeff"))


def live_line(s):
    tasks = s["tasks"]
    latest = s["latest"]
    text = " ".join(latest.get("text", "").split())[:90]
    return (
        f"{s['title']} · {s.get('stage', s['phase'])} · "
        f"{tasks.get('completed', 0)}/{sum(tasks.values())} · {s['seq']} posts · "
        f"{s['pending_input']} inputs · @{latest.get('sender', '')} {text}"
    )


def listen(project, run, after, name, timeout):
    import math

    need(math.isfinite(timeout) and timeout >= 0, "Invalid timeout")
    end = time.monotonic() + timeout
    while True:
        with board(project, run, True) as h:
            h.scan()
            if name:
                events = h.inbox(name, after if after else None)["messages"]
            else:
                events = h.events(after)
            if events or time.monotonic() >= end or h.info()["phase"] != "open":
                return {"events": events, "seq": h.last(), "phase": h.info()["phase"]}
        time.sleep(min(1, max(0, end - time.monotonic())))


def artifacts(project, run):
    # Serialize rendering against other writers to avoid stale views after concurrent commits.
    with board(project, run, True) as h:
        return str(h.team.export())


def host_session():
    """A Codex child launched from a Claude shell may inherit both session variables."""
    marker = Path(__file__).resolve().parents[1] / ".swarm-board.json"
    client = read_json(marker).get("client") if marker.is_file() else None
    if client == "codex":
        return os.environ.get("CODEX_THREAD_ID", "")
    if client == "claude":
        return os.environ.get("CLAUDE_SESSION_ID", "")
    return os.environ.get("CODEX_THREAD_ID") or os.environ.get("CLAUDE_SESSION_ID", "")


def workspaces(project, mode):
    """Look only in an explicit root and one level of its default Teamwork workspaces."""
    project = project.resolve(strict=True)
    yield project
    base = project / "teamwork_projects"
    if mode != "swarm" and base.is_dir() and not base.is_symlink() and base.resolve() == base:
        for child in base.iterdir():
            if child.is_dir() and not child.is_symlink() and child.resolve() == child:
                yield child


def project_runs(project, session, mode):
    for root in workspaces(project, mode):
        for item in runs(root, session, mode):
            if root != project.resolve():
                item["workspace"] = root.relative_to(project.resolve()).as_posix()
            yield item


def locate(project, run, session, mode):
    if mode == "teamwork" or (run and run.startswith("tw-")):
        if run:
            need(RUN.fullmatch(run), "Invalid run ID")
            paths = [
                root
                for root in workspaces(project, mode)
                if (root / ".swarm" / (run + ".sqlite")).is_file()
            ]
        else:
            found = list(project_runs(project, session, "teamwork"))
            active = [r for r in found if r["phase"] == "open"]
            paths = list({project / r.get("workspace", ".") for r in (active or found)})
        need(len(paths) <= 1, "Several workspaces match. Specify --project and --run.")
        if paths:
            project = paths[0]
    return project, resolve_run(project, run, session, mode)


def run_cli(argv):
    args = vars(parse(argv))
    op = args.pop("operation")
    root = args.pop("project")
    project = root or Path.cwd()
    run = args.pop("run")
    mode = args.pop("mode")
    session = args.pop("session")
    if session is None:
        session = host_session()
    key = args.pop("key")
    if op == "devam":
        from continuation import resume_project

        need(key is None and mode != "swarm", "Use devam for Teamwork without --key")
        marker = Path(__file__).resolve().parents[1] / ".swarm-board.json"
        if marker.is_file():
            installed = read_json(marker)["client"]
            need(args["host"] in (None, installed), "Wrong host for this installation")
            args["host"] = installed
        if args["report"] is not None:
            args["report"] = read_json(args["report"])
            need(isinstance(args["report"], dict), "Expected an outcome object")
        result = resume_project(project, workspaces(project, "teamwork"), run, session, **args)
        if result.get("seq"):
            refresh(project / result["workspace"], result["run"])
        return result
    if op in ("init", "teamwork"):
        team = op == "teamwork"
        need(
            not run and key is None, "New runs receive a fresh ID. Supply --key on later mutations."
        )
        need(not mode or mode == ("teamwork" if team else "swarm"), "Wrong mode for new run")
        plan = read_json(args["plan"]) if args.get("plan") else None
        spec = read_json(args["scope"]) if team else None
        if team:
            need(
                root is not None and isinstance(spec, dict),
                "Provide a dedicated --project directory and --scope JSON",
            )
            need(
                not project.is_symlink()
                and project.resolve() != Path.home().resolve()
                and project.resolve().parent != project.resolve(),
                "Choose a dedicated workspace",
            )
            project.mkdir(parents=True, exist_ok=True)
        run = create(project, args["title"], args["host"], session, args["idle"], plan, scope=spec)
        result = {"id": run, "mode": "teamwork" if team else "swarm"}
        if args["host"] == "codex":
            result["required_orchestrator"] = CODEX_ORCHESTRATOR
        if team:
            with board(project, run) as h:
                result.update(h.team.status())
            result["artifacts"] = artifacts(project, run)
        return result
    if op == "list":
        return sorted(
            project_runs(project, session, mode), key=lambda r: r["created"], reverse=True
        )
    # Keep the original session for lookup if a new one follows the subcommand.
    lookup = session
    if op == "reconcile" and args.get("new_session") and not run and not lookup:
        lookup = args["new_session"]
    project, run = locate(project, run, lookup, mode)
    if mode:
        with board(project, run) as h:
            need(h.info()["mode"] == mode, "Wrong run mode")
    if op in ("reconcile", "rehydrate"):
        from recovery import recover

        need(key is None, "Use recovery commands individually without --key")
        result = recover(project, run, op, session, **args)
        if result.get("seq") and run.startswith("tw-"):
            refresh(project, run)
        return result
    if op == "board":
        from dashboard import launch

        return launch(project, run, **args)
    if op == "listen":
        return listen(project, run, **args)
    if op == "artifacts":
        return {"artifacts": artifacts(project, run)}
    if op == "scan":
        with board(project, run, True) as h:
            return h.scan()
    if op in (
        "status",
        "line",
        "next",
        "brief",
        "events",
        "inbox",
        "snapshot",
        "scratch",
        "routes",
    ):
        with board(project, run) as h:
            if op == "line":
                return live_line(h.status())
            if op == "scratch":
                return {"scratch": str(h.team.scratch(args["name"]))}
            return {
                "status": h.status,
                "next": h.ready,
                "brief": h.brief,
                "routes": h.routes,
                "events": h.events,
                "inbox": h.inbox,
                "snapshot": h.snapshot,
            }[op](**args)
    if op == "apply":
        actions = read_json(args["file"])
        need(
            isinstance(actions, list)
            and all(isinstance(a, dict) and a.get("op") != "approve" for a in actions),
            "Use a JSON array. Human approval is a separate command.",
        )
    else:
        if "file" in args:
            field = {"revise": "spec", "plan": "plan", "roadmap": "milestones"}[op]
            args = {field: read_json(args["file"])}
        actions = [{"op": op, **args}]
    with board(project, run, True) as h:
        h.host_session = session
        result = h.apply(actions, key)
        team = h.info()["mode"] == "teamwork"
    if team:
        refresh(project, run)
    return result if op == "apply" else result[0]


def refresh(project, run):
    try:
        artifacts(project, run)
    except (Invalid, OSError, sqlite3.Error) as exc:
        print("Committed. Run artifacts to regenerate views. " + str(exc), file=sys.stderr)


def main():
    try:
        result = run_cli(sys.argv[1:])
        if result is not None:
            print(result if isinstance(result, str) else dump(result))
        return 0
    except (
        Invalid,
        OSError,
        sqlite3.Error,
        ValueError,
        TypeError,
        RecursionError,
        OverflowError,
    ) as exc:
        print(dump({"error": str(exc)}), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
