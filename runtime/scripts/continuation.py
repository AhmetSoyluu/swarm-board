"""Teamwork's exact-word continuation protocol. Only the host can message a native agent."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from contextlib import ExitStack

from recovery import EXTERNAL, ROLES, external_members, native, pending, rehydrate
from swarm_core import RUN, SYSTEM, Invalid, board, dump, fingerprint, ident, label, need, place

# Keep only narrow, local native contact addresses, never arbitrary handle/credential strings.
ADDRESS = {
    "claude": re.compile(r"a[0-9a-f]{12,63}"),
    "codex": re.compile(
        r"(?:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|/root(?:/[a-z0-9_-]{1,63})+)"
    ),
}
LOSSES = ("unreachable", "not_found", "no_transcript", "closed")
CONTACT_RULE = {
    "claude": (
        "SendMessage each target with its echo. If an ID has no transcript, try the fallback name. "
        "No transcript + no agent named ... is reachable = --lost NAME=no_transcript, "
        "including agents from another chat. If the only known route is a legacy name, "
        "an explicit no agent named ... is reachable = --lost NAME=unreachable. "
        "A timeout or actual conflicting activity is --unknown."
    ),
    "codex": (
        "Call followup_task with each target's own echo, even if absent from list_agents. "
        "Explicit not found on every available route = --lost NAME=not_found. "
        "A timeout or actual conflicting activity is --unknown."
    ),
}


def remember(h, member, handle):
    """Private lookup table. Deleted on retirement and never copied into a view or handoff."""
    host = h.info()["client"]
    if (
        host not in ADDRESS
        or not ADDRESS[host].fullmatch(handle)
        or member["role"] not in ROLES
        or member["name"] in SYSTEM
        or (member["model"] or "").casefold().partition("/")[0] in EXTERNAL
    ):
        return
    h.db.execute("CREATE TABLE IF NOT EXISTS native_routes(name TEXT PRIMARY KEY, address TEXT)")
    h.db.execute("INSERT OR REPLACE INTO native_routes VALUES (?,?)", (member["name"], handle))


def discover(project, roots, host, run):
    """Only this root and its immediate managed workspaces. Do not weaken normal list isolation."""
    matches = []
    for root in roots:
        try:
            folder = place(root)
        except (OSError, Invalid):
            if root == project:
                raise
            continue
        for path in sorted(folder.glob("tw-*.sqlite")):
            if not RUN.fullmatch(path.stem) or (run and path.stem != run):
                continue
            try:
                with board(root, path.stem) as h:
                    info = h.info()
                    if (
                        info["mode"] != "teamwork"
                        or info["client"] != host
                        or info["phase"] != "open"
                    ):
                        continue
                    matches.append(
                        {
                            "run": path.stem,
                            "workspace": root.relative_to(project).as_posix(),
                            "stage": h.team.row()["stage"],
                        }
                    )
            except (Invalid, sqlite3.Error, OSError):
                # Never auto-select another run in the face of ambiguous or unreadable state.
                raise Invalid(
                    "Cannot inspect a Teamwork board. Check it or specify --run ID."
                ) from None
    return matches


def roster(h, host):
    external = external_members(h)
    addresses = {}
    if h.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='native_routes'"):
        addresses.update(h.db.execute("SELECT name,address FROM native_routes"))
    result = []
    for row in h.db.execute(
        "SELECT * FROM members WHERE state IN ('working','waiting') AND handle IS NOT NULL "
        "ORDER BY role!='orchestrator', name"
    ):
        m = dict(row)
        if not native(m, external):
            continue
        name = ident(m["name"])
        alias = name if host == "claude" else "/root/" + name
        addr = addresses.get(name, "")
        if not (ADDRESS[host].fullmatch(addr) and fingerprint(addr) == m["handle"]):
            addr = alias
        contact = {"name": name, "role": m["role"], "target": addr}
        if addr != alias:
            contact["fallback"] = alias
        result.append(contact)
    return result


def next_name(h, old):
    base = old.rstrip("0123456789") or "agent"
    n = int(old[len(base) :] or "1") if old.startswith(base) else 1
    folder = h.path.parent / h.info()["id"] / "handoff"
    while True:
        n += 1
        digits = str(n)
        name = base[: max(1, 63 - len(digits))] + digits
        if len(name) > 63:
            base, n = "agent", 1
            continue
        if re.fullmatch(r"(?:com|lpt)[0-9]", name):
            continue
        if h.one("SELECT 1 FROM members WHERE name=? OR grp=?", name, name):
            continue
        dest = folder / (name + ".md")
        if not dest.exists() and not dest.is_symlink():
            return name


def queued(h):
    """An interruption after transfer but before bind must reuse the existing brief."""
    waiting = []
    for row in h.db.execute("SELECT data FROM posts WHERE kind='rehydrate' ORDER BY seq"):
        swap = json.loads(row["data"])
        m = h.member(swap["new"], active=False)
        if m["state"] == "queued" and not m["handle"]:
            waiting.append(
                {
                    "new": m["name"],
                    "role": m["role"],
                    "brief": swap["brief"],
                    "tasks": swap["tasks"],
                }
            )
    return sorted(waiting, key=lambda w: w["role"] != "orchestrator")


def checks(agents, alive, lost, unknown):
    expected = {m["name"]: m["echo"] for m in agents}
    seen = {}
    for kind, values in (("alive", alive), ("lost", lost), ("unknown", unknown)):
        need(isinstance(values, list), "Expected lists of individual outcomes")
        for arg in values:
            name, sep, value = label(arg, "individual outcome").partition("=")
            name = ident(name)
            need(name in expected and name not in seen, "Unknown or duplicate probe result")
            if kind == "alive":
                need(value == expected[name], "Missing or incorrect reply echo")
            elif kind == "lost":
                need(value in LOSSES, "Only a definitive host error can confirm a loss")
            else:
                need(not sep, "Use --unknown NAME for an inconclusive attempt")
            seen[name] = kind if kind != "lost" else value
    need(seen.keys() == expected.keys(), "Contact every native agent and report each exactly once")
    return seen


def resume_project(project, roots, run, session, *, host, ticket, alive, lost, unknown, report):
    need(host in ADDRESS, "Use the installed adapter or specify --host claude|codex")
    need(run is None or RUN.fullmatch(run) and run.startswith("tw-"), "Invalid Teamwork ID")
    applying = ticket is not None
    if report is not None:
        need(
            report.keys() <= {"alive", "lost", "unknown"} and not (alive or lost or unknown),
            "Use one report or individual outcomes, not both",
        )
        alive, lost, unknown = (report.get(k, []) for k in ("alive", "lost", "unknown"))
    if applying:
        need(run and re.fullmatch(r"[0-9a-f]{32}", ticket), "Use --run ID and the preview ticket")
    else:
        need(
            not (alive or lost or unknown or report is not None),
            "Preview before reporting outcomes",
        )
    root = project.resolve(strict=True)
    matches = discover(root, roots, host, run)
    if len(matches) != 1:
        need(not (applying or run), "Specify an open Teamwork run for this host and project")
        return {"state": "choose" if matches else "none", "matches": matches}
    result = matches[0]
    run = result["run"]
    with ExitStack() as files:
        with board(root / result["workspace"], run, write=applying) as h:
            info = h.info()
            need(
                info["phase"] == "open" and info["mode"] == "teamwork" and info["client"] == host,
                "Run changed",
            )
            h.team.check_workspace()
            scope = h.team.row()
            result["stage"] = scope["stage"]
            if not scope["approval"] or scope["stage"] == "draft":
                need(not applying, "Human approval required")
                return dict(result, state="approval_required")
            result["after_checks"] = (
                "Read references/teamwork.md before work. Bind first. Continue this turn through "
                "review, remaining gates, checkpoint, success and finish unless genuinely blocked."
            )
            nonce = ticket[:12] if applying else secrets.token_hex(6)
            if not session:
                session = "resume-" + nonce
                result["session_label"] = session
            session = label(session, "current session")
            need(session != "unknown", "Supply the actual current --session")
            agents = roster(h, host)
            waiting = sorted(
                pending(h), key=lambda n: (h.member(n, False)["role"] != "orchestrator", n)
            )
            # A report is bound to this run, host session, event revision and exact target set.
            stamp = dump([run, host, session, h.last(), scope["digest"], agents, waiting, nonce])
            expected = nonce + fingerprint(stamp)[:20]
            for agent in agents:
                agent["echo"] = fingerprint(expected + "|" + agent["name"])[:10]
            if not applying:
                result["queued"] = queued(h)
                result["pending"] = waiting
                result["state"] = "probe" if agents or waiting else "ready"
                if agents or waiting:
                    result.update(ticket=expected, agents=agents)
                if agents:
                    result["contact_rule"] = CONTACT_RULE[host]
                return result
            need(
                ticket == expected and (agents or waiting),
                "Board or session changed. Preview again.",
            )
            seen = checks(agents, alive, lost, unknown)
            kept = [name for name, code in seen.items() if code == "alive"]
            uncertain = [name for name, code in seen.items() if code == "unknown"]
            losses = [name for name, code in seen.items() if code in LOSSES] + waiting
            losses.sort(key=lambda n: h.member(n, False)["role"] != "orchestrator")
            for name in kept:
                h.record_session(name, session)
            h.post(
                "coordinator",
                ["coordinator"],
                "probe",
                "Individual host checks",
                data={"checks": seen},
                progress=False,
            )
            for old in losses:
                rehydrate(h, old, next_name(h, old), files)
            result.update(
                state="uncertain" if uncertain else "ready",
                kept=kept,
                unknown=uncertain,
                queued=queued(h),
                seq=h.last(),
            )
        files.pop_all()
    return result
