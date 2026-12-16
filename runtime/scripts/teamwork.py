"""Teamwork mode. Approval is a recorded human decision, never an automatic vote."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
from pathlib import Path

from swarm_core import (
    CODEX_ORCHESTRATOR,
    SYSTEM,
    array,
    codex_manager,
    dump,
    fingerprint,
    ident,
    iso,
    label,
    make_run_directory,
    need,
)

PATHS = ("general", "iterative", "document", "math", "math-large")
RULES = {
    "development": ("real",),
    "demo": ("real", "original-core", "no-outsourcing", "blind-tests"),
    "benchmark": ("real", "original-core", "no-outsourcing", "blind-tests", "stdlib-only"),
}
GATES = ("critic", "challenger", "auditor")


def validate_spec(spec):
    required = {"objective", "purpose", "audience", "requirements", "constraints", "acceptance"}
    need(
        isinstance(spec, dict)
        and required <= spec.keys() <= required | {"path", "integrity", "providers"},
        "Specify objective, purpose, audience, constraints, requirements and acceptance",
    )
    result = {k: label(spec[k], k, True) for k in sorted(required - {"requirements"})}
    result.update(path=spec.get("path", "general"), integrity=spec.get("integrity", "development"))
    need(result["path"] in PATHS, "Unsupported execution path")
    need(result["integrity"] in tuple(RULES), "Unsupported integrity mode")
    providers = array(spec.get("providers", []), "providers")
    need(all(p in ("astra", "neon") for p in providers), "Unknown external provider")
    need(not providers or result["integrity"] == "development", "This mode requires native work")
    result["providers"] = sorted(set(providers))
    items = {}
    for r in array(spec["requirements"], "requirements"):
        need(
            isinstance(r, dict) and set(r) == {"id", "text", "check"},
            "Every requirement needs id, text and check",
        )
        key = ident(r["id"])
        need(key not in items, "Duplicate requirement")
        items[key] = {
            "id": key,
            "text": label(r["text"], "requirement", True),
            "check": label(r["check"], "objective check", True),
        }
    need(items, "At least one testable requirement is needed")
    result["requirements"] = list(items.values())
    return result


def private_path(base, *segments):
    for s in segments:
        base = base / s
        need(not base.is_symlink() and base.resolve() == base, "Unsafe artifact directory")
        make_run_directory(base)
    return base


def write_derived(folder, name, text):
    """Replace a generated view. Never follow a link or truncate a hard-linked file."""
    dest = folder / name
    need(not dest.is_symlink() and dest.resolve() == dest, "Unsafe generated file")
    if dest.exists() and dest.read_text(encoding="utf-8") == text:
        return
    temp = folder / ("view-" + secrets.token_hex(10) + ".tmp")
    try:
        with temp.open("x", encoding="utf-8", newline="\n") as out:
            out.write(text)
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)


def proof(root, filename):
    value = Path(label(filename, "relative proof path"))
    need(
        not value.is_absolute()
        and not value.drive
        and not value.root
        and ".." not in value.parts
        and value.parts
        and not any(":" in p for p in value.parts),
        "Proof must stay in the workspace",
    )
    p = root / value
    need(p.resolve() == p and not p.is_symlink() and p.is_file(), "Missing or unsafe evidence file")
    need(
        not any(
            part.casefold() in {".git", ".ssh", ".aws", ".codex", ".claude"}
            or part.casefold().startswith(".env")
            for part in value.parts
        )
        and p.suffix.lower() not in {".sqlite", ".pem", ".key"},
        "Use a dedicated evidence file",
    )
    h = hashlib.sha256()
    with p.open("rb") as f:
        st = os.fstat(f.fileno())
        need(
            stat.S_ISREG(st.st_mode) and st.st_size and st.st_nlink == 1,
            "Use a nonempty regular evidence file",
        )
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return {"file": value.as_posix(), "bytes": st.st_size, "sha256": h.hexdigest()}


class Team:
    def __init__(self, hub):
        self.h = hub
        self.db = hub.db
        self.one = hub.one

    def row(self, *stages):
        row = self.one("SELECT * FROM scope ORDER BY revision DESC")
        need(row, "A Teamwork run is required")
        need(
            not stages or row["stage"] in stages,
            "Current stage is " + row["stage"] + ". Expected " + " or ".join(stages),
        )
        return dict(row)

    def change(self, **fields):
        update = ",".join(k + "=?" for k in fields)
        self.db.execute(
            f"UPDATE scope SET {update} WHERE revision=(SELECT max(revision) FROM scope)",
            tuple(fields.values()),
        )

    def digest(self, spec, revision):
        return fingerprint(dump([self.h.info()["id"], revision, str(self.h.project), spec]))

    def check_workspace(self):
        if self.h.info()["mode"] == "teamwork":
            row = self.row()
            if row["approval"]:
                need(
                    row["digest"] == self.digest(json.loads(row["spec"]), row["revision"]),
                    "The approved workspace or scope changed. Return to the agreed project.",
                )

    def revise(self, spec):
        need(self.h.info()["mode"] == "teamwork", "Use teamwork to create a scoped project")
        spec = validate_spec(spec)
        old = self.one("SELECT max(revision) FROM scope")[0]
        if old:
            self.row("draft", "approved", "planned")
            self.db.execute("DELETE FROM milestones")
        revision = (old or 0) + 1
        digest = self.digest(spec, revision)
        self.db.execute(
            """INSERT INTO scope(revision,spec,digest,stage)
                           VALUES (?,?,?,'draft')""",
            (revision, dump(spec), digest),
        )
        seq = self.h.post(
            "coordinator",
            ["user"],
            "scope",
            spec["objective"],
            data={"revision": revision, "digest": digest, "integrity": spec["integrity"]},
        )
        return {"seq": seq, "revision": revision, "digest": digest, "stage": "draft"}

    def approve(self, digest, confirmation):
        row = self.row("draft")
        need(
            digest == row["digest"] == self.digest(json.loads(row["spec"]), row["revision"]),
            "Review the current revision in this workspace before approval",
        )
        note = label(confirmation, "explicit human confirmation", True)
        self.change(approval=note, stage="approved")
        seq = self.h.post(
            "user",
            ["coordinator"],
            "approved",
            note,
            data={"revision": row["revision"], "digest": digest},
        )
        reply = {"seq": seq, "stage": "approved"}
        if self.h.info()["client"] == "codex":
            reply["required_orchestrator"] = CODEX_ORCHESTRATOR
        return reply

    def roadmap(self, milestones):
        row = self.row("approved")
        spec = json.loads(row["spec"])
        array(milestones, "milestones")
        required = {r["id"] for r in spec["requirements"]}
        covered, ids = set(), set()
        need(
            spec["path"] != "iterative" or len(milestones) == 1,
            "The explicitly selected iterative path is a single change",
        )
        for index, m in enumerate(milestones, 1):
            need(
                isinstance(m, dict) and set(m) == {"id", "title", "covers"},
                "Milestones need id, title and covers",
            )
            key = ident(m["id"])
            need(key not in ids, "Duplicate milestone")
            ids.add(key)
            covers = set(ident(k) for k in array(m["covers"], "covers"))
            need(covers and covers <= required, "Unknown or missing requirement in roadmap")
            covered |= covers
            self.db.execute(
                """INSERT INTO milestones(ordinal,id,title,covers,state)
                               VALUES(?,?,?,?,'pending')""",
                (index, key, label(m["title"], "milestone", True), dump(sorted(covers))),
            )
        need(covered == required, "The roadmap must cover every approved requirement")
        self.change(stage="planned")
        seq = self.h.post(
            "coordinator",
            ["all"],
            "roadmap",
            " → ".join(r[0] for r in self.db.execute("SELECT id FROM milestones ORDER BY ordinal")),
        )
        return {"seq": seq, "milestones": len(milestones)}

    def fresh(self, name, role, handle, model=""):
        who = ident(name)
        need(
            who not in SYSTEM
            and not self.one("SELECT 1 FROM members WHERE name=? OR grp=?", who, who),
            "Use a fresh name and independent agent",
        )
        self.h.add_member(who, role, model=model, state="working")
        self.h._native(self.h.member(who), handle)
        return who

    def manager_settings(self, model, effort):
        if self.h.info()["client"] == "codex":
            return codex_manager(model, effort)
        need(model is None and effort is None, "These manager flags are for Codex only")
        return {}

    def begin(self, milestone, name, handle, model=None, effort=None):
        row = self.row("planned", "handoff")
        target = self.one("SELECT * FROM milestones WHERE state!='done' ORDER BY ordinal")
        need(target and target["id"] == ident(milestone), "Begin the next unfinished milestone")
        settings = self.manager_settings(model, effort)
        who = self.fresh(name, "orchestrator", handle, settings.get("model", ""))
        self.db.execute(
            "UPDATE milestones SET state='active', manager=? WHERE id=?", (who, target["id"])
        )
        self.change(stage="running", current=target["id"])
        seq = self.h.post(
            "coordinator",
            [who],
            "begin",
            target["title"],
            data={"milestone": target["id"], "cycle": row["cycle"], **settings},
        )
        return {"seq": seq, "stage": "running", "manager": who, **settings}

    def current(self):
        return self.one("SELECT * FROM milestones WHERE id=?", self.row()["current"])

    def handoff(self, name, handle, summary, model=None, effort=None):
        """Replace a lost or saturated manager without duplicating the work."""
        self.row("running", "checking", "cleared")
        current = self.current()
        settings = self.manager_settings(model, effort)
        who = self.fresh(name, "orchestrator", handle, settings.get("model", ""))
        self.h.mark(current["manager"], "retired", "handoff")
        self.db.execute("UPDATE milestones SET manager=? WHERE id=?", (who, current["id"]))
        seq = self.h.post(
            current["manager"],
            [who, "coordinator"],
            "handoff",
            summary,
            data={"milestone": current["id"], **settings},
        )
        return {"seq": seq, "manager": who, **settings}

    def can_plan(self):
        if self.h.info()["mode"] == "swarm":
            return ""
        row = self.row("running")
        need(
            self.h.member(self.current()["manager"])["state"] == "working",
            "A live orchestrator is required",
        )
        return row["current"]

    def gate_rows(self, row):
        return list(
            self.db.execute(
                "SELECT * FROM gates WHERE milestone=? AND cycle=? ORDER BY seq",
                (row["current"], row["cycle"]),
            )
        )

    def intact(self):
        """Only the latest accepted cycle of each milestone contributes to sign-off."""
        for g in self.db.execute("""SELECT * FROM gates g WHERE g.verdict='pass' AND g.cycle=(
                                   SELECT max(k.cycle) FROM gates k WHERE k.milestone=g.milestone)"""):
            for expected in json.loads(g["proofs"]):
                need(proof(self.h.project, expected["file"]) == expected, "Recorded proof changed")

    def gate_ready(self, kind):
        row = self.row("running", "checking", "final")
        final = row["stage"] == "final"
        need(kind in (("success",) if final else GATES), "Wrong gate for this stage")
        need(not self.one("SELECT 1 FROM tasks WHERE state!='completed'"), "Tasks remain open")
        need(
            not self.one("SELECT 1 FROM members WHERE state='paused'"),
            "Resolve pauses before review",
        )
        need(
            self.one(
                "SELECT 1 FROM tasks WHERE milestone=? AND created>?",
                row["current"],
                row["repair_after"],
            ),
            "Record completed work or a repair first",
        )
        passed = {g["kind"] for g in self.gate_rows(row) if g["verdict"] == "pass"}
        need(kind not in passed, "Gate already passed")
        need(
            kind != "auditor" or {"critic", "challenger"} <= passed,
            "Run critic and challenger first",
        )
        if final:
            need(set(GATES) <= passed, "Incomplete gates")
        return row

    def gate_route(self, kind, row):
        """Neon reviews shareable integrated work. Astra checks Neon-only milestones."""
        spec = json.loads(row["spec"])
        if (
            self.h.info()["client"] != "codex"
            or kind not in ("critic", "challenger")
            or spec["integrity"] != "development"
            or "neon" not in spec.get("providers", [])
        ):
            return None
        tasks = self.db.execute("SELECT * FROM tasks WHERE milestone=?", (row["current"],))
        if all(self.h.producer(t).startswith("neon/") for t in tasks):
            return None
        return {
            "milestone": row["current"],
            "cycle": row["cycle"],
            "gate": kind,
            "revision": self.one("SELECT max(created) FROM tasks")[0],
        }

    def check_neon_gate(self, name, kind):
        row = self.gate_ready(kind)
        stamp = self.gate_route(kind, row)
        m = self.h.member(name)
        receipt = self.one("SELECT data FROM posts WHERE sender=? AND kind='gate-return'", name)
        need(
            stamp
            and m["role"] == kind
            and m["state"] == "waiting"
            and m["model"].startswith("neon/")
            and receipt
            and json.loads(receipt[0])["scope"] == stamp,
            "A fresh matching Neon gate receipt is required",
        )
        return m

    def gate(
        self,
        kind,
        name,
        handle,
        verdict,
        evidence,
        proofs=None,
        attest=None,
        covers=None,
        native_reason=None,
    ):
        row = self.gate_ready(kind)
        spec = json.loads(row["spec"])
        current = self.current()
        final = row["stage"] == "final"
        need(verdict in ("pass", "fix"), "Use pass or fix")
        proof_list = [
            proof(self.h.project, p) for p in array([] if proofs is None else proofs, "proofs")
        ]
        rules = sorted(set(label(s) for s in array([] if attest is None else attest, "attest")))
        checked = sorted(set(ident(k) for k in array([] if covers is None else covers, "covers")))
        if verdict == "pass" and kind in ("auditor", "success"):
            need(proof_list, "Anchor an actual evidence log with --proof")
            used = {
                entry["sha256"]
                for g in self.db.execute(
                    "SELECT proofs FROM gates WHERE verdict='pass' AND kind IN ('auditor','success')"
                )
                for entry in json.loads(g["proofs"])
            }
            hashes = {p["sha256"] for p in proof_list}
            need(
                len(hashes) == len(proof_list) and hashes.isdisjoint(used),
                "Each audit requires fresh proof content. Do not reuse an earlier log.",
            )
            need(
                set(rules) == set(RULES[spec["integrity"]]),
                "Attest exactly the approved integrity rules",
            )
            required = (
                {r["id"] for r in spec["requirements"]}
                if final
                else set(json.loads(current["covers"]))
            )
            need(set(checked) == required, "Supply the exact verified requirement IDs")
            self.intact()
        external = self.gate_route(kind, row)
        need(
            native_reason is None or (external and native_reason in ("private", "opt-out")),
            "Use a native exception only for private work or an explicit opt-out",
        )
        if external and not native_reason:
            who = ident(name)
            m = self.check_neon_gate(who, kind)
            self.h._native(m, handle)
        else:
            who = self.fresh(name, kind, handle)
        data = {
            "gate": kind,
            "verdict": verdict,
            "milestone": row["current"],
            "cycle": row["cycle"],
            "covers": checked,
            "attest": rules,
            "proofs": proof_list,
        }
        if external:
            if native_reason:
                data["native_reason"] = native_reason
            else:
                data["model"] = m["model"]
        seq = self.h.post(
            who,
            ["coordinator"] if final else [current["manager"], "coordinator"],
            "gate",
            evidence,
            data=data,
        )
        self.db.execute(
            "INSERT INTO gates VALUES(?,?,?,?,?,?,?,?,?)",
            (
                row["current"],
                row["cycle"],
                kind,
                who,
                verdict,
                evidence,
                dump(proof_list),
                dump(rules),
                seq,
            ),
        )
        self.h.mark(who, "retired", "review recorded")
        if verdict == "fix":
            if final:
                self.db.execute(
                    "UPDATE milestones SET state='pending' WHERE id=?", (row["current"],)
                )
            self.change(
                stage="handoff" if final else "running", cycle=row["cycle"] + 1, repair_after=seq
            )
        else:
            self.change(
                stage="verified" if final else "cleared" if kind == "auditor" else "checking"
            )
        return {"seq": seq, "stage": self.row()["stage"]}

    def checkpoint(self, summary):
        row = self.row("cleared")
        self.intact()
        current = self.current()
        need(self.h.member(current["manager"])["state"] == "working", "Resolve the manager pause")
        self.db.execute(
            "UPDATE milestones SET state='done',handoff=? WHERE id=?", (summary, row["current"])
        )
        self.h.mark(current["manager"], "retired", "checkpoint")
        seq = self.h.post(
            current["manager"],
            ["coordinator"],
            "checkpoint",
            summary,
            data={"milestone": row["current"]},
        )
        more = self.one("SELECT 1 FROM milestones WHERE state!='done'")
        self.change(stage="handoff" if more else "final")
        return {"seq": seq, "stage": self.row()["stage"]}

    def can_finish(self):
        if self.h.info()["mode"] == "teamwork":
            self.row("verified")
            self.intact()
            self.change(stage="done")

    def status(self):
        if self.h.info()["mode"] != "teamwork":
            return {}
        row = self.row()
        spec = json.loads(row["spec"])
        return {
            "stage": row["stage"],
            "milestone": row["current"],
            "cycle": row["cycle"],
            "revision": row["revision"],
            "digest": row["digest"],
            "path": spec["path"],
            "integrity": spec["integrity"],
            "providers": spec.get("providers", []),
            "rules": RULES[spec["integrity"]],
            "gates": [g["kind"] for g in self.gate_rows(row) if g["verdict"] == "pass"],
        }

    def details(self):
        if self.h.info()["mode"] != "teamwork":
            return None
        row = self.row()
        milestones = [dict(r) for r in self.db.execute("SELECT * FROM milestones ORDER BY ordinal")]
        for m in milestones:
            m["covers"] = json.loads(m["covers"])
        return {
            "spec": json.loads(row["spec"]),
            "approval": row["approval"],
            "milestones": milestones,
        }

    def folder(self):
        return private_path(self.h.path.parent, self.h.info()["id"])

    def scratch(self, name):
        m = self.h.member(ident(name))
        # A prefix also avoids reserved Windows device names such as "con".
        return private_path(self.folder(), "scratch", "agent-" + m["name"])

    def export(self):
        """Render reproducible views from the committed state, never the reverse."""
        folder = self.folder()
        info = self.h.status()
        detail = self.details()
        header = ["# " + info["title"], "", "Run " + info["id"] + " · " + info["mode"], ""]
        request = header.copy()
        plan = header.copy()
        if detail:
            s = detail["spec"]
            request.extend(
                [
                    "## Request · revision " + str(info["revision"]),
                    "",
                    s["objective"],
                    "",
                    "- Purpose — " + s["purpose"],
                    "- Audience — " + s["audience"],
                    "- Constraints — " + s["constraints"],
                    "- Path — " + s["path"],
                    "- Integrity — " + s["integrity"] + " (" + ", ".join(info["rules"]) + ")",
                    "- External providers — " + (", ".join(info["providers"]) or "none"),
                    "- Workspace — " + str(self.h.project),
                    "",
                    "## Requirements",
                    "",
                ]
            )
            for r in s["requirements"]:
                request.extend(["### " + r["id"] + " · " + r["text"], "", r["check"], ""])
            request.extend(
                [
                    "## Acceptance",
                    "",
                    s["acceptance"],
                    "",
                    "Digest — " + info["digest"],
                    "",
                    "Confirmation — " + (detail["approval"] or "Awaiting explicit approval"),
                    "",
                ]
            )
            plan.extend(["## Roadmap", ""])
            for m in detail["milestones"]:
                plan.extend(
                    [
                        "### " + m["id"] + " · " + m["title"],
                        "",
                        f"- {m['state']} · " + ", ".join(m["covers"]),
                        "- Orchestrator — " + (m["manager"] or "pending"),
                        "- Handoff — " + (m["handoff"] or "pending"),
                        "",
                    ]
                )
        plan.extend(["## Tasks", ""])
        for row in self.db.execute("SELECT id FROM tasks ORDER BY created"):
            t = self.h.brief(row["id"])
            plan.extend(
                [
                    f"### {t['id']} · {t['title']}",
                    "",
                    f"- {t['state']} · @{t['owner']} → @{t['reviewer']}",
                    "- Milestone — " + (t["milestone"] or "shared"),
                    "- Depends on — " + (", ".join(d["id"] for d in t["after"]) or "none"),
                    "- Locks — " + (", ".join(t["locks"]) or "none"),
                    "- Avoid — " + t["avoid"],
                    "- Check — " + t["check"],
                    "- Result — " + (t["result"] or "pending"),
                    "- Evidence — " + (t["evidence"] or "pending"),
                    "",
                ]
            )
        history = header + ["## Progress · " + info.get("stage", info["phase"]), ""]
        for e in self.h.events():
            history.extend(
                [
                    f"### {e['seq']} · {e['kind']} · @{e['sender']} → "
                    + ", ".join("@" + n for n in e["targets"]),
                    "",
                    iso(e["stamp"]) + " · " + (e["task"] or "project"),
                    "",
                    e["body"],
                    "",
                ]
            )
            if e["data"]:
                history.extend(["    " + dump(e["data"]), ""])
        for filename, lines in (
            ("REQUEST.md", request),
            ("PLAN.md", plan),
            ("PROGRESS.md", history),
        ):
            write_derived(folder, filename, "\n".join(lines))
        return folder
