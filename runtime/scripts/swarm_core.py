"""Swarm Board. Project-local event log, task handoffs and independent review."""

from __future__ import annotations

import collections
import contextlib
import datetime as dt
import hashlib
import json
import math
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from pathlib import Path

FORMAT = 0x53574231  # SWB1
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}", re.ASCII)
RUN = re.compile(r"(?:sw|tw)-[0-9a-f]{16}")
MENTION = re.compile(r"(?<![\w.+@-])@([A-Za-z0-9][A-Za-z0-9_-]*)(?![\w-])")
SYSTEM = {"coordinator", "monitor", "user", "all"}
PAUSES = {"quota", "permission", "question", "blocked"}
CODEX_ORCHESTRATOR = "gpt-6.3-astra"
CODEX_LIGHT_WORKER = "gpt-6.1-terra"
LUNA_MODEL = re.compile(r"\bluna\b", re.IGNORECASE)
CODEX_ADVISOR = "gpt-6.2-sol"
OPINION_REASONS = ("disagreement", "critical-uncertainty")
CODEX_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra", "persistent")
SCHEMA = """
CREATE TABLE info (
 id TEXT PRIMARY KEY, title TEXT, client TEXT, phase TEXT, created REAL, last_progress REAL,
 idle REAL, alerted INTEGER DEFAULT 0, session TEXT, mode TEXT);
CREATE TABLE members (
 name TEXT PRIMARY KEY, role TEXT, grp TEXT, model TEXT, handle TEXT UNIQUE,
 state TEXT, reason TEXT DEFAULT '', joined INTEGER DEFAULT 0, seen INTEGER DEFAULT 0,
 last_post INTEGER DEFAULT 0, changed REAL, usage TEXT, host_session TEXT DEFAULT 'unknown');
CREATE TABLE tasks (
 id TEXT PRIMARY KEY, title TEXT, owner TEXT REFERENCES members, reviewer TEXT REFERENCES members,
 avoid TEXT, check_text TEXT, state TEXT, result TEXT DEFAULT '', evidence TEXT DEFAULT '',
 round INTEGER DEFAULT 0, milestone TEXT DEFAULT '', created INTEGER, last_post INTEGER);
CREATE TABLE deps (task TEXT REFERENCES tasks, dep TEXT REFERENCES tasks, PRIMARY KEY(task,dep));
CREATE TABLE resources (task TEXT REFERENCES tasks, tag TEXT, PRIMARY KEY(task,tag));
CREATE INDEX resource_tag ON resources(tag);
CREATE INDEX owner_state ON tasks(owner,state);
CREATE INDEX review_state ON tasks(reviewer,state);
CREATE TABLE posts (
 seq INTEGER PRIMARY KEY, stamp REAL, sender TEXT, targets TEXT, kind TEXT, task TEXT,
 body TEXT, data TEXT);
CREATE INDEX task_posts ON posts(task,kind,seq);
CREATE TABLE scope (revision INTEGER PRIMARY KEY, spec TEXT, digest TEXT, approval TEXT,
 stage TEXT, current TEXT DEFAULT '', cycle INTEGER DEFAULT 1, repair_after INTEGER DEFAULT 0);
CREATE TABLE milestones (ordinal INTEGER PRIMARY KEY, id TEXT UNIQUE, title TEXT,
 covers TEXT, state TEXT, manager TEXT, handoff TEXT);
CREATE TABLE gates (milestone TEXT, cycle INTEGER, kind TEXT, member TEXT, verdict TEXT,
 evidence TEXT, proofs TEXT, attest TEXT, seq INTEGER, PRIMARY KEY(milestone,cycle,kind));
CREATE TABLE receipts (key TEXT PRIMARY KEY, digest TEXT, reply TEXT);
"""


class Invalid(ValueError):
    """Explain a rejected operation without echoing the user's payload."""


def need(value, message):
    if not value:
        raise Invalid(message)


def codex_manager(model, effort):
    """Validate the host's reported orchestration settings, independently of worker routing."""
    need(model == CODEX_ORCHESTRATOR, "Codex orchestration requires " + CODEX_ORCHESTRATOR)
    need(effort in CODEX_EFFORTS, "Choose the orchestrator effort for this workload")
    return {"model": model, "reasoning_effort": effort}


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def label(s, what="value", multiline=False):
    need(isinstance(s, str) and s.strip(), "Expected non-empty " + what)
    # Keep board text inert in the terminal as well as in the browser.
    allowed = "\t\n\r" if multiline else ""
    need(
        not any(
            (unicodedata.category(ch) in ("Cc", "Cs") and ch not in allowed)
            or ch in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
            for ch in s
        ),
        "Control character in " + what,
    )
    return s.strip()


def ident(s):
    name = label(s, "identifier").removeprefix("@").lower()
    need(NAME.fullmatch(name), "Expected an ASCII identifier with letters, digits, - or _")
    return name


def array(seq, key):
    need(isinstance(seq, list), key + " must be a list")
    return seq


def fingerprint(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def resource(value):
    name = unicodedata.normalize("NFC", label(value, "resource").replace("\\", "/")).casefold()
    parts = [p for p in name.split("/") if p not in ("", ".")]
    need(
        parts and ".." not in parts and all(p == p.rstrip(". ") for p in parts),
        "Use a normalized workspace-relative lock or an application tag",
    )
    return "/".join(parts)


class Reservations:
    """Hierarchical paths conflict with their parents. Sibling files remain independent."""

    def __init__(self):
        self.exact = set()
        self.parents = set()

    @staticmethod
    def ancestry(tag):
        return [tag[:i] for i, c in enumerate(tag) if c == "/"]

    def busy(self, tags):
        return any(
            t in self.exact or t in self.parents or self.exact.intersection(self.ancestry(t))
            for t in tags
        )

    def reserve(self, tags):
        for t in tags:
            self.exact.add(t)
            self.parents.update(self.ancestry(t))


def session_hash(session):
    return fingerprint(session) if session else ""


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat(timespec="milliseconds")


def make_run_directory(path, *, exist_ok=True):
    """Keep the project ACL on Windows so the desktop and its sandbox can share the run."""
    if os.name == "nt":
        # Python 3.12.4+ treats 0700 specially on Windows, isolating the sandbox account
        # from the user who owns this workspace. Inherit existing project access instead.
        path.mkdir(exist_ok=exist_ok)
    else:
        path.mkdir(mode=0o700, exist_ok=exist_ok)


def place(project, create=False):
    """No board file outside the explicitly selected local project."""
    root = Path(project).resolve(strict=True)
    need(root.is_dir(), "Expected a project directory")
    folder = root / ".swarm"
    need(not folder.is_symlink() and folder.resolve() == folder, "Unsafe .swarm location")
    if create:
        make_run_directory(folder)
        guard = folder / ".gitignore"
        if not guard.exists():
            try:
                with guard.open("x", encoding="ascii") as out:
                    out.write("*\n")
            except FileExistsError:
                pass
        need(
            not guard.is_symlink() and guard.read_text(encoding="utf-8").strip() == "*",
            "Use a private .swarm directory with a .gitignore containing *",
        )
    return folder


def db_path(project, run):
    need(isinstance(run, str) and RUN.fullmatch(run), "Invalid run ID")
    p = place(project) / (run + ".sqlite")
    need(
        p.resolve() == p and not p.is_symlink() and p.is_file() and p.stat().st_nlink == 1,
        "Run not found or redirected outside this project",
    )
    return p


def _db(path, mode):
    con = sqlite3.connect(
        path.as_uri() + "?mode=" + mode, uri=True, timeout=15, isolation_level=None
    )
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA trusted_schema=OFF")
    con.execute("PRAGMA foreign_keys=ON")
    return con


@contextlib.contextmanager
def board(project, run, write=False, now=None):
    path = db_path(project, run)
    with contextlib.closing(_db(path, "rw" if write else "ro")) as db:
        need(db.execute("PRAGMA application_id").fetchone()[0] == FORMAT, "Wrong board format")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            hub = Hub(db, path, now)
            need(hub.info()["id"] == run, "Run identifier mismatch")
            yield hub
            db.commit()
        except BaseException:
            db.rollback()
            raise


def runs(project, session="", mode=None):
    """Only list the requested session's runs. Explicit --run permits intentional handoff."""
    tag = session_hash(session)
    for f in place(project).glob("*.sqlite"):
        if RUN.fullmatch(f.stem):
            try:
                with board(project, f.stem) as hub:
                    info = hub.info()
                    if info["session"] != tag or (mode and info["mode"] != mode):
                        continue
                    yield {
                        k: info[k] for k in ("id", "title", "client", "mode", "phase", "created")
                    }
            except (OSError, sqlite3.Error, Invalid):
                continue


def resolve_run(project, run, session, mode=None):
    if run:
        db_path(project, run)
        return run
    found = list(runs(project, session, mode))
    need(found, "No board in this session. Create one or specify its --run ID.")
    active = [r for r in found if r["phase"] == "open"]
    if len(active) == 1:
        return active[0]["id"]
    if not active and (session or len(found) == 1):
        return max(found, key=lambda r: r["created"])["id"]
    raise Invalid("Several runs match. Use list and specify --run ID.")


def create(project, title, client="local", session="", idle=180, plan=None, now=None, scope=None):
    need(client in {"claude", "codex", "local", "demo"}, "Unknown host")
    need(math.isfinite(idle) and idle > 0, "Idle interval must be positive")
    mode = "teamwork" if scope is not None else "swarm"
    name = ("tw-" if scope is not None else "sw-") + secrets.token_hex(8)
    folder = place(project, True)
    path = folder / (name + ".sqlite")
    fd = os.open(path, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with contextlib.closing(_db(path, "rw")) as db:
            db.execute("PRAGMA application_id=%d" % FORMAT)
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            hub = Hub(db, path, now)
            db.execute(
                "INSERT INTO info VALUES (?,?,?,'open',?,?,?,0,?,?)",
                (
                    name,
                    label(title, "title"),
                    client,
                    hub.now,
                    hub.now,
                    idle,
                    session_hash(session),
                    mode,
                ),
            )
            hub.add_member(
                "coordinator", "sentinel" if scope is not None else "lead", "", "", "working"
            )
            hub.add_member("monitor", "monitor", "", "local", "waiting")
            hub.post("coordinator", ["all"], "opened", title, data={"client": client})
            if scope is not None:
                hub.team.revise(scope)
            if plan is not None:
                hub.plan(plan)
            db.commit()
        return name
    except BaseException:
        # The file was created exclusively above. Failed initialization leaves no phantom run.
        path.unlink(missing_ok=True)
        raise


class Hub:
    """One short transaction per command. Agent execution stays with the host."""

    def __init__(self, db, path, now=None):
        self.db = db
        self.path = path
        self.project = path.parent.parent
        from teamwork import Team

        self.host_session = ""
        self.team = Team(self)
        self.now = time.time() if now is None else now

    def one(self, sql, *params):
        return self.db.execute(sql, params).fetchone()

    def info(self):
        row = self.one("SELECT * FROM info")
        need(row, "Incomplete board")
        return dict(row)

    def member(self, name, active=True):
        m = self.one("SELECT * FROM members WHERE name=?", name)
        need(m, "Unknown member @" + name)
        if active:
            need(m["state"] != "retired", "A retired member cannot be revived")
        row = dict(m)
        row["host_session"] = row.get("host_session") or "unknown"
        return row

    def task(self, task_id):
        t = self.one("SELECT * FROM tasks WHERE id=?", task_id)
        need(t, "Unknown task " + task_id)
        return dict(t)

    def check_member_model(self, role, model):
        if model and self.info()["client"] == "codex":
            need(
                not LUNA_MODEL.search(model),
                f"Luna is disabled. Use {CODEX_LIGHT_WORKER} for light work. "
                "Reconcile and retire any old Luna binding before replacement.",
            )
            need(
                model.casefold() != CODEX_ADVISOR or role == "advisor",
                "Reserve Sol for a third opinion",
            )

    def add_member(self, name, role, group="", model="", state="queued"):
        self.check_member_model(role, model)
        since = self.one("SELECT coalesce(max(seq),0) FROM posts")[0]
        self.db.execute(
            """INSERT INTO members(name,role,grp,model,state,joined,seen,changed)
                           VALUES (?,?,?,?,?,?,?,?)""",
            (name, role, group, model, state, since, since, self.now),
        )

    def mark(self, name, state, reason=""):
        self.db.execute(
            "UPDATE members SET state=?, reason=?, changed=? WHERE name=?",
            (state, reason, self.now, name),
        )
        if state == "retired":
            self._forget_routes(name)

    def _forget_routes(self, name=None):
        if not self.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='native_routes'"):
            return
        if name is None:
            self.db.execute("DELETE FROM native_routes")
        else:
            self.db.execute("DELETE FROM native_routes WHERE name=?", (name,))

    def post(self, sender, targets, kind, text, task=None, data=None, progress=True):
        text = label(text, "message", True)
        seq = self.db.execute(
            """INSERT INTO posts(stamp,sender,targets,kind,task,body,data)
                              VALUES (?,?,?,?,?,?,?)""",
            (self.now, sender, dump(targets), kind, task, text, dump(data or {})),
        ).lastrowid
        self.db.execute("UPDATE members SET last_post=? WHERE name=?", (seq, sender))
        if task:
            self.db.execute("UPDATE tasks SET last_post=? WHERE id=?", (seq, task))
        if progress:
            self.db.execute("UPDATE info SET last_progress=?, alerted=0", (self.now,))
        return seq

    def targets(self, raw, text=""):
        names = raw if isinstance(raw, list) else re.split(r"[\s,]+", raw or "")
        names = list(dict.fromkeys(ident(n) for n in names if n))
        if not names:
            names = list(dict.fromkeys(ident(m) for m in MENTION.findall(text)))
        need(names, "Mention @name, @group or @all")
        for n in names:
            if n not in ("all", "user"):
                need(
                    self.one(
                        "SELECT 1 FROM members WHERE (name=? OR grp=?) AND state!='retired'", n, n
                    ),
                    "Unknown or retired destination @" + n,
                )
        return names

    def plan(self, plan):
        milestone = self.team.can_plan()
        need(isinstance(plan, dict), "A plan is an object with tasks and optional members")
        need(not (set(plan) - {"tasks", "members"}), "Unrecognized plan keys")
        entries = array(plan.get("tasks", []), "tasks")
        members = array(plan.get("members", []), "members")
        need(entries or members, "Empty plan")
        roles = dict(self.db.execute("SELECT name,role FROM members"))
        retired = {r[0] for r in self.db.execute("SELECT name FROM members WHERE state='retired'")}
        groups = {r[0] for r in self.db.execute("SELECT DISTINCT grp FROM members WHERE grp!=''")}
        added = {}
        for m in members:
            need(
                isinstance(m, dict) and not (set(m) - {"name", "role", "group", "model"}),
                "Member fields: name, role, group, model",
            )
            name, role = ident(m.get("name")), m.get("role", "worker")
            group = ident(m["group"]) if m.get("group") else ""
            model = label(m["model"], "model") if m.get("model") else ""
            need(role in ("worker", "explorer", "verifier"), "Use worker, explorer or verifier")
            need(name not in roles and name not in SYSTEM, "Member already exists or is reserved")
            roles[name] = role
            added[name] = (role, group, model)
            if group:
                groups.add(group)

        tasks = {}
        for t in entries:
            fields = {"id", "title", "owner", "reviewer", "avoid", "check", "after", "locks"}
            need(isinstance(t, dict) and not (set(t) - fields), "Unrecognized task fields")
            key = ident(t.get("id"))
            need(
                key not in tasks and not self.one("SELECT 1 FROM tasks WHERE id=?", key),
                "Duplicate task",
            )
            owner, reviewer = ident(t.get("owner")), ident(t.get("reviewer"))
            need(owner != reviewer, "An independent verifier is required")
            for name, role in ((owner, "worker"), (reviewer, "verifier")):
                need(name not in SYSTEM and name not in retired, "Reserved or retired member")
                if name not in roles:
                    roles[name] = role
                    added[name] = (role, "", "")
                need(
                    roles[name] == role or (role == "worker" and roles[name] == "explorer"),
                    "Use a separate verifier identity",
                )
            after = list(dict.fromkeys(ident(x) for x in array(t.get("after", []), "after")))
            locks = list(dict.fromkeys(resource(x) for x in array(t.get("locks", []), "locks")))
            if milestone and roles[owner] != "explorer":
                need(locks, "Teamwork needs explicit ownership via locks for each writing task")
            tasks[key] = dict(
                title=label(t.get("title"), "brief", True),
                owner=owner,
                reviewer=reviewer,
                avoid=label(t.get("avoid"), "boundary", True),
                check=label(t.get("check"), "acceptance test", True),
                after=after,
                locks=locks,
            )
        need(not groups.intersection(set(roles) | SYSTEM), "Groups and names must be disjoint")
        # Existing dependencies cannot point into this new batch. Check the new DAG iteratively.
        degree = collections.Counter()
        children = collections.defaultdict(list)
        for key, t in tasks.items():
            for dep in t["after"]:
                if dep in tasks:
                    degree[key] += 1
                    children[dep].append(key)
                else:
                    need(
                        self.one("SELECT 1 FROM tasks WHERE id=?", dep), "Missing dependency " + dep
                    )
        ready = [key for key in tasks if not degree[key]]
        visited = 0
        while ready:
            here = ready.pop()
            visited += 1
            for child in children[here]:
                degree[child] -= 1
                if not degree[child]:
                    ready.append(child)
        need(visited == len(tasks), "Circular dependency")
        for name, args in added.items():
            self.add_member(name, *args)
        for key, t in tasks.items():
            seq = self.post(
                "coordinator",
                [t["owner"], t["reviewer"]],
                "brief",
                t["title"],
                key,
                {k: t[k] for k in ("avoid", "check", "after", "locks")},
            )
            self.db.execute(
                """INSERT INTO tasks(id,title,owner,reviewer,avoid,check_text,state,created,last_post,milestone)
                               VALUES(?,?,?,?,?,?,'pending',?,?,?)""",
                (
                    key,
                    t["title"],
                    t["owner"],
                    t["reviewer"],
                    t["avoid"],
                    t["check"],
                    seq,
                    seq,
                    milestone,
                ),
            )
        for key, t in tasks.items():
            self.db.executemany("INSERT INTO deps VALUES (?,?)", [(key, v) for v in t["after"]])
            self.db.executemany(
                "INSERT INTO resources VALUES (?,?)", [(key, v) for v in t["locks"]]
            )
        if added and not tasks:
            self.post("coordinator", list(added), "roster", " · ".join(added))
        return {"added": len(tasks), "members_added": len(added)}

    def record_session(self, name, session):
        # Old boards migrate on a binding or a confirmed reply, never during discovery.
        if not self.one("SELECT 1 FROM pragma_table_info('members') WHERE name='host_session'"):
            self.db.execute("ALTER TABLE members ADD COLUMN host_session TEXT DEFAULT 'unknown'")
        self.db.execute(
            "UPDATE members SET host_session=? WHERE name=?",
            (label(session, "host session"), name),
        )

    def _native(self, member, handle=None):
        """Track a real host identity, without publishing the handle in the feed."""
        if handle is None:
            need(member["handle"], "Supply the host's actual handle on first assignment")
            return
        handle = label(handle, "native handle")
        key = fingerprint(handle)
        if member["handle"]:
            need(member["handle"] == key, "Cannot change a bound identity")
        else:
            need(
                not self.one("SELECT 1 FROM members WHERE handle=?", key),
                "Native handle already bound. Use a distinct agent for independent checks.",
            )
            self.db.execute("UPDATE members SET handle=? WHERE name=?", (key, member["name"]))
        if self.host_session:
            self.record_session(member["name"], self.host_session)
        if self.info()["mode"] == "teamwork":
            from continuation import remember

            remember(self, member, handle)

    def bind(self, name, handle, model="", effort=None):
        name = ident(name)
        m = self.member(name)
        need(name not in SYSTEM and m["state"] == "queued", "Only bind queued agents")
        if m["role"] == "orchestrator":
            from recovery import bind_manager

            return bind_manager(self, m, handle, model, effort)
        need(effort is None, "Only recovered managers take --effort on bind")
        if model:
            model = label(model, "model")
        self.check_member_model(m["role"], model or m["model"])
        self._native(m, handle)
        if model:
            self.db.execute("UPDATE members SET model=? WHERE name=?", (model, name))
        self.mark(name, "waiting")
        return {"seq": self.post(name, ["coordinator"], "joined", m["role"])}

    def lead(self, model, effort, handle=None):
        """Record a confirmed Codex Swarm lead without counting the main chat as a worker."""
        meta = self.info()
        need(meta["client"] == "codex" and meta["mode"] == "swarm", "Use lead in Codex Swarm")
        data = codex_manager(model, effort)
        current = self.one("SELECT * FROM members WHERE role='orchestrator' AND state!='retired'")
        key = fingerprint(label(handle, "native handle")) if handle is not None else None
        if current and current["handle"] != key:
            self.mark(current["name"], "retired", "handoff")
            current = None
        if handle is not None:
            if not current:
                self.team.fresh("lead-" + str(self.last() + 1), "orchestrator", handle, model)
        self.db.execute(
            "UPDATE members SET model=? WHERE name='coordinator'", (model if not key else "",)
        )
        seq = self.post("coordinator", ["all"], "lead", model + " / " + effort, data=data)
        return {"seq": seq, **data}

    def check_orchestrator(self, *, gate=False):
        meta = self.info()
        if meta["client"] != "codex":
            return
        if meta["mode"] == "swarm":
            manager = self.one(
                "SELECT * FROM members WHERE role='orchestrator' AND state!='retired'"
            ) or self.member("coordinator")
        else:
            if gate:
                self.team.row("running", "checking")
            else:
                self.team.can_plan()
            manager = self.member(self.team.current()["manager"])
        need(
            manager["model"] == CODEX_ORCHESTRATOR and manager["state"] == "working",
            "Confirm an Astra orchestrator before dispatch using lead (Swarm) or begin/handoff (Teamwork)",
        )

    def reservations(self):
        locks = Reservations()
        locks.reserve(
            row[0]
            for row in self.db.execute(
                """SELECT tag FROM resources r JOIN tasks t ON t.id=r.task
               WHERE t.state IN ('working','review','reviewing')"""
            )
        )
        return locks

    def ready(self, limit=None, name=None, briefs=False):
        """One non-conflicting wave. No implicit limit on the size of a wave."""
        if name:
            name = ident(name)
            self.member(name)
        need(
            limit is None or (isinstance(limit, int) and limit > 0), "Use a positive host capacity"
        )
        blocked = self.reservations()
        busy, result = set(), []
        sql = """SELECT t.id, t.state, t.title, m.name, m.handle, m.role
                 FROM tasks t JOIN members m ON m.name =
                 CASE WHEN t.state='review' THEN t.reviewer ELSE t.owner END
                 WHERE t.state IN ('review','pending','rework')
                 AND m.state IN ('queued','waiting')
                 AND NOT EXISTS (SELECT 1 FROM deps d JOIN tasks b ON b.id=d.dep
                                 WHERE d.task=t.id AND b.state!='completed')
                 ORDER BY CASE t.state WHEN 'review' THEN 0 WHEN 'rework' THEN 1 ELSE 2 END, t.created"""
        for t in self.db.execute(sql):
            who = t["name"]
            if (name and who != name) or who in busy:
                continue
            if t["state"] != "review":
                tags = self.locks(t["id"])
                if blocked.busy(tags):
                    continue
                blocked.reserve(tags)
            busy.add(who)
            result.append(
                {
                    "task": t["id"],
                    "as": who,
                    "role": t["role"],
                    "bound": bool(t["handle"]),
                    "state": t["state"],
                    "title": t["title"],
                }
            )
            if briefs:
                detail = self.brief(t["id"])
                for key in ("avoid", "check", "locks", "after", "result", "evidence", "milestone"):
                    if detail[key]:
                        result[-1][key] = detail[key]
            if limit and len(result) >= limit:
                break
        return result

    def locks(self, task):
        return [r[0] for r in self.db.execute("SELECT tag FROM resources WHERE task=?", (task,))]

    def brief(self, task):
        t = self.task(ident(task))
        t["check"] = t.pop("check_text")
        t["after"] = [
            dict(r)
            for r in self.db.execute(
                "SELECT t.id,t.result FROM deps d JOIN tasks t ON d.dep=t.id WHERE d.task=?",
                (t["id"],),
            )
        ]
        t["locks"] = self.locks(t["id"])
        return t

    def start(self, task, name, handle=None, native_reason=None):
        self.check_orchestrator()
        who = ident(name)
        t, m = self.task(ident(task)), self.member(who)
        review = t["state"] == "review"
        need(t["state"] in ("pending", "rework", "review"), "Task not ready to start")
        need(who == t["reviewer" if review else "owner"], "Wrong assignee")
        need(m["state"] in ("waiting", "queued"), "Agent already active or paused")
        codex = self.info()["client"] == "codex"
        need(
            native_reason is None or (codex and review and native_reason in ("private", "opt-out")),
            "Native exceptions are for private or opted-out Codex reviews",
        )
        if codex:
            self.check_member_model(m["role"], m["model"])
            if review:
                scoped_out = self.info()["mode"] == "teamwork" and "neon" not in json.loads(
                    self.team.row()["spec"]
                ).get("providers", [])
                if native_reason or scoped_out or self.producer(t).startswith("neon/"):
                    need(m["model"] == CODEX_ORCHESTRATOR, "Bind a fresh native Astra verifier")
                else:
                    need(m["model"].startswith("neon/"), "Use the independent Neon review route")
        need(
            not self.one(
                """SELECT 1 FROM deps d JOIN tasks b ON b.id=d.dep
                             WHERE d.task=? AND b.state!='completed'""",
                t["id"],
            ),
            "Blocked by an unfinished dependency",
        )
        if not review:
            need(not self.reservations().busy(self.locks(t["id"])), "Resource busy")
        self._native(m, handle)
        self.mark(who, "working")
        state = "reviewing" if review else "working"
        self.db.execute(
            "UPDATE tasks SET state=?, round=round+? WHERE id=?", (state, int(not review), t["id"])
        )
        data = {"native_reason": native_reason} if native_reason else {}
        seq = self.post(who, ["coordinator"], "start", state, t["id"], data)
        return {"seq": seq, "task": t["id"], "state": state}

    def submit(self, task, name, result):
        t, who = self.task(ident(task)), ident(name)
        need(
            t["state"] == "working"
            and t["owner"] == who
            and self.member(who)["state"] == "working",
            "Only the working owner may submit",
        )
        self.db.execute(
            "UPDATE tasks SET state='review', result=?, evidence='' WHERE id=?",
            (label(result, "result", True), t["id"]),
        )
        self.mark(who, "waiting")
        data = {"producer": self.member(who)["model"]} if self.info()["client"] == "codex" else {}
        seq = self.post(who, [t["reviewer"], "coordinator"], "submit", result, t["id"], data)
        return {"seq": seq, "awaiting": t["reviewer"]}

    def producer(self, task):
        # Replacing an owner after submission must not change who produced this version.
        row = self.one(
            "SELECT data FROM posts WHERE task=? AND kind='submit' ORDER BY seq DESC", task["id"]
        )
        if row and "producer" in (data := json.loads(row[0])):
            return data["producer"]
        return self.member(task["owner"], active=False)["model"]

    def review_ready(self, t):
        reviewer = self.member(t["reviewer"])
        need(
            t["state"] == "reviewing" and reviewer["state"] == "working",
            "Start the assigned independent review first",
        )
        if self.info()["client"] == "codex" and reviewer["model"].startswith("neon/"):
            row = self.one(
                """SELECT kind FROM posts WHERE task=? AND sender=?
                           AND kind IN ('start','returned') ORDER BY seq DESC""",
                t["id"],
                t["reviewer"],
            )
            need(row and row[0] == "returned", "Wait for the current Neon review receipt")

    def opinion(self, subject, name, handle, reason, question, evidence, model, effort, gate=False):
        """Record Sol's advice without changing the verifier, verdict or gate."""
        need(
            self.info()["client"] == "codex" and model == CODEX_ADVISOR,
            "Third opinions require native Codex Sol",
        )
        need(
            reason in OPINION_REASONS and effort in CODEX_EFFORTS,
            "Require an unresolved disagreement or critical uncertainty and an effort",
        )
        self.check_orchestrator(gate=gate)
        subject = ident(subject)
        if gate:
            self.team.check_neon_gate(subject, self.member(subject)["role"])
            task = None
        else:
            self.review_ready(self.task(subject))
            task = subject
        who = self.team.fresh(name, "advisor", handle, model)
        data = {
            "model": model,
            "reasoning_effort": effort,
            "reason": reason,
            "question": label(question, "unresolved question", True),
            "subject": subject,
            "gate": gate,
        }
        seq = self.post(who, ["coordinator"], "opinion", evidence, task, data)
        self.mark(who, "retired", "advice recorded")
        return {"seq": seq, "model": model, "advisory": True}

    def review(self, task, name, verdict, evidence):
        t, who = self.task(ident(task)), ident(name)
        need(t["reviewer"] == who, "Start the assigned independent review first")
        self.review_ready(t)
        need(verdict in ("pass", "fix"), "Review with pass or fix")
        state = "completed" if verdict == "pass" else "rework"
        self.db.execute(
            "UPDATE tasks SET state=?, evidence=? WHERE id=?",
            (state, label(evidence, "observed evidence", True), t["id"]),
        )
        self.mark(who, "waiting")
        seq = self.post(who, [t["owner"], "coordinator"], verdict, evidence, t["id"])
        return {"seq": seq, "state": state}

    def say(self, text, name="coordinator", to=None, task=None):
        sender = ident(name)
        need(sender != "monitor", "Monitor is automatic")
        if sender != "user":
            m = self.member(sender)
            need(sender == "coordinator" or m["handle"], "Bind this member first")
        if task:
            task = self.task(ident(task))["id"]
        dest = self.targets(to, label(text, "message", True))
        return {"seq": self.post(sender, dest, "message", text, task), "to": dest}

    def inbox(self, name, after=None, limit=None):
        m = self.member(ident(name), False)
        start = m["seen"] if after is None else max(after, m["joined"])
        mails = self.events(start, limit, {m["name"], m["grp"], "all"}, m["name"])
        return {"seen": m["seen"], "messages": mails}

    def ack(self, name, seq):
        m = self.member(ident(name))
        need(isinstance(seq, int) and m["seen"] <= seq <= self.last(), "Invalid acknowledgement")
        self.db.execute("UPDATE members SET seen=? WHERE name=?", (seq, m["name"]))
        return {"seen": seq}

    def routes(self, after=0, limit=None):
        """Unacknowledged steering only. Return the body once, even for a group."""
        need(
            type(after) is int
            and after >= 0
            and (limit is None or type(limit) is int and limit > 0),
            "Invalid event cursor or limit",
        )
        members = [
            dict(m)
            for m in self.db.execute(
                "SELECT name,grp,joined,seen,state FROM members WHERE state!='retired' AND name!='monitor'"
            )
        ]
        result = []
        for event in self.db.execute(
            "SELECT * FROM posts WHERE kind='message' AND seq>? ORDER BY seq", (after,)
        ):
            targets = set(json.loads(event["targets"]))
            delivery = {"seq": event["seq"], "from": event["sender"], "text": event["body"]}
            if event["task"]:
                delivery["task"] = event["task"]
            for m in members:
                if m["name"] == event["sender"] or max(m["joined"], m["seen"]) >= event["seq"]:
                    continue
                if not targets.intersection(("all", m["name"], m["grp"])):
                    continue
                key = "defer" if m["state"] in ("queued", "paused") else "to"
                delivery.setdefault(key, []).append(m["name"])
            if "to" in delivery or "defer" in delivery:
                result.append(delivery)
            if limit and len(result) == limit:
                break
        return result

    def pause(self, name, reason, note=""):
        m = self.member(ident(name))
        need(reason in PAUSES, "Expected quota, permission, question or blocked")
        need(
            m["state"] in ("queued", "waiting", "working") and m["name"] not in SYSTEM,
            "This member cannot be paused",
        )
        self.mark(m["name"], "paused", reason)
        return {
            "seq": self.post(
                m["name"],
                ["coordinator", "user"],
                "pause",
                note or reason,
                data={"reason": reason, "prior": m["state"]},
            )
        }

    def resume(self, name, note):
        m = self.member(ident(name))
        need(m["state"] == "paused", "Agent is not paused")
        self.check_member_model(m["role"], m["model"])
        row = self.one(
            "SELECT data FROM posts WHERE kind='pause' AND sender=? ORDER BY seq DESC", m["name"]
        )
        state = json.loads(row[0])["prior"]
        self.mark(m["name"], state)
        return {"seq": self.post("coordinator", [m["name"]], "resume", note), "state": state}

    def retire(self, name, reason, replace=None):
        m = self.member(ident(name))
        who = m["name"]
        if (
            self.info()["client"] == "codex"
            and m["role"] in ("critic", "challenger")
            and m["model"].startswith("neon/")
        ):
            need(not replace, "Reconcile this inspection, then dispatch a fresh gate")
            self.mark(who, "retired", label(reason, "retirement reason"))
            return {
                "seq": self.post(
                    "coordinator", ["all"], "retire", reason, data={"member": who, "moved": 0}
                ),
                "moved": 0,
            }
        open_items = self._transfer_open(m, replace)
        self.mark(who, "retired", label(reason, "retirement reason"))
        seq = self.post(
            "coordinator",
            ["all"],
            "retire",
            reason,
            data={"member": who, "replacement": replace, "moved": len(open_items)},
        )
        return {"seq": seq, "moved": len(open_items)}

    def _transfer_open(self, m, replace=None, *, release=False):
        """Retain completed history. Release unfinished claims even before a successor is known."""
        who = m["name"]
        need(
            m["role"] in ("worker", "explorer", "verifier"), "Use checkpoint for a manager handoff"
        )
        role = "reviewer" if m["role"] == "verifier" else "owner"
        open_items = list(
            self.db.execute(
                f"SELECT id,state FROM tasks WHERE {role}=? AND state!='completed'", (who,)
            )
        )
        need(
            not open_items or replace or release, "Supply a replacement for unfinished assignments"
        )
        other = who
        if replace:
            other = ident(replace)
            need(other != who and other not in SYSTEM, "Invalid replacement")
            if self.one("SELECT 1 FROM members WHERE name=?", other):
                need(self.member(other)["role"] == m["role"], "Replacement must have the same role")
            else:
                need(
                    not self.one("SELECT 1 FROM members WHERE grp=?", other),
                    "Name conflicts with group",
                )
                model = m["model"]
                if self.info()["client"] == "codex" and LUNA_MODEL.search(model):
                    # Never relabel an old identity. Bind the replacement to its actual model.
                    model = ""
                self.add_member(other, m["role"], m["grp"], model)
        for task, state in open_items:
            if role == "owner" and state == "working":
                state = "rework"
            elif role == "reviewer" and state == "reviewing":
                state = "review"
            self.db.execute(f"UPDATE tasks SET {role}=?, state=? WHERE id=?", (other, state, task))
        return [task for task, _ in open_items]

    def usage(self, name, input_tokens, output_tokens):
        """Cumulative per native agent, never extrapolated from task counts."""
        m = self.member(ident(name), False)
        need(m["handle"] or m["name"] == "coordinator", "Use a bound member")
        before = json.loads(m["usage"]) if m["usage"] else [0, 0]
        total = [input_tokens, output_tokens]
        need(
            all(type(n) is int and n >= prev for n, prev in zip(total, before)),
            "Use cumulative, non-decreasing measured token counts",
        )
        self.db.execute("UPDATE members SET usage=? WHERE name=?", (dump(total), m["name"]))
        return {"recorded": total}

    def last(self):
        return self.one("SELECT coalesce(max(seq),0) FROM posts")[0]

    def events(self, after=0, limit=None, targets=None, skip=None):
        need(
            type(after) is int
            and after >= 0
            and (limit is None or type(limit) is int and limit > 0),
            "Invalid event cursor or limit",
        )
        result = []
        for row in self.db.execute("SELECT * FROM posts WHERE seq>? ORDER BY seq", (after,)):
            if skip and row["sender"] == skip:
                continue
            item = dict(row)
            item["targets"] = json.loads(item["targets"])
            # The coordinator also relays user steering directed at a specialist.
            relay = skip == "coordinator" and row["sender"] == "user"
            if targets and not relay and not targets.intersection(item["targets"]):
                continue
            item["data"] = json.loads(item["data"])
            result.append(item)
            if limit and len(result) == limit:
                break
        return result

    def scan(self):
        info = self.info()
        if (
            info["phase"] != "open"
            or info["alerted"]
            or self.now - info["last_progress"] < info["idle"]
        ):
            return {"alert": False}
        count = self.one("SELECT count(*) FROM tasks WHERE state!='completed'")[0]
        if not count:
            return {"alert": False}
        active = self.one("""SELECT 1 FROM members WHERE state='working'
                             AND role IN ('worker','explorer','verifier')""")
        body = "No recorded progress" if active else "All workers quiet"
        seq = self.post(
            "monitor",
            ["coordinator"],
            "idle",
            f"{body} · {count} unresolved",
            data={"seconds": int(self.now - info["last_progress"])},
            progress=False,
        )
        self.db.execute("UPDATE info SET alerted=1")
        return {"alert": True, "seq": seq}

    def finish(self, summary):
        need(
            not self.one("""SELECT 1 FROM posts WHERE sender='user' AND kind='message'
                             AND seq>(SELECT seen FROM members WHERE name='coordinator')"""),
            "Read, relay and acknowledge pending user steering before finishing",
        )
        need(self.one("SELECT 1 FROM tasks"), "No work has been recorded")
        need(
            not self.one("SELECT 1 FROM tasks WHERE state!='completed'"), "Unresolved work remains"
        )
        need(
            not self.one("SELECT 1 FROM members WHERE state='paused'"),
            "Resolve paused agents first",
        )
        self.team.can_finish()
        seq = self.post("coordinator", ["all"], "finished", summary)
        self.db.execute("UPDATE info SET phase='done'")
        self.db.execute(
            """UPDATE members SET state='retired', changed=? WHERE state!='retired'""", (self.now,)
        )
        self._forget_routes()
        return {"seq": seq, "phase": "done"}

    def status(self):
        info = self.info()
        info.pop("session")
        info["members"] = dict(self.db.execute("SELECT state,count(*) FROM members GROUP BY state"))
        info["tasks"] = dict(self.db.execute("SELECT state,count(*) FROM tasks GROUP BY state"))
        measured = [
            json.loads(row[0])
            for row in self.db.execute("SELECT usage FROM members WHERE usage IS NOT NULL")
        ]
        info["usage"] = {
            "reported": len(measured),
            "agents": self.one("SELECT count(*) FROM members WHERE handle IS NOT NULL")[0],
            "input": sum(x[0] for x in measured) if measured else None,
            "output": sum(x[1] for x in measured) if measured else None,
        }
        info["seq"] = self.last()
        tail = self.one("SELECT sender,substr(body,1,120) AS text FROM posts ORDER BY seq DESC")
        info["latest"] = dict(tail) if tail else {}
        info["pending_input"] = self.one(
            "SELECT count(*) FROM members WHERE state='paused' AND reason IN ('permission','question')"
        )[0]
        info.update(self.team.status())
        if info["client"] == "codex":
            info["required_orchestrator"] = CODEX_ORCHESTRATOR
            row = self.one(
                "SELECT data FROM posts WHERE kind IN ('lead','begin','handoff') ORDER BY seq DESC"
            )
            if row:
                data = json.loads(row["data"])
                if data.get("model"):
                    info["last_orchestrator"] = {k: data[k] for k in ("model", "reasoning_effort")}
        return info

    def snapshot(self, after=0):
        members = [
            dict(m)
            for m in self.db.execute(
                """SELECT name,role,grp,model,state,reason,joined,seen,last_post,changed,
               handle IS NOT NULL AS bound FROM members ORDER BY rowid"""
            )
        ]
        tasks = [
            dict(t)
            for t in self.db.execute(
                """SELECT id,title,owner,reviewer,avoid,check_text AS 'check',state,result,evidence,
               round,milestone,created,last_post FROM tasks ORDER BY created"""
            )
        ]
        return {
            "run": self.status(),
            "members": members,
            "tasks": tasks,
            "events": self.events(after),
            "team": self.team.details(),
        }

    def apply(self, actions, key=None):
        """Atomic command batch. Only explicit operations are callable from JSON."""
        import inspect

        self.team.check_workspace()
        array(actions, "actions")
        need(actions, "No actions supplied")
        if key is not None:
            key = label(key, "idempotency key")
            digest = fingerprint(json.dumps(actions, sort_keys=True, allow_nan=False))
            old = self.one("SELECT * FROM receipts WHERE key=?", key)
            if old:
                need(old["digest"] == digest, "This receipt key already has a different payload")
                return json.loads(old["reply"])
        allowed = {
            "plan": self.plan,
            "bind": self.bind,
            "lead": self.lead,
            "start": self.start,
            "submit": self.submit,
            "review": self.review,
            "opinion": self.opinion,
            "post": self.say,
            "ack": self.ack,
            "pause": self.pause,
            "resume": self.resume,
            "retire": self.retire,
            "usage": self.usage,
            "finish": self.finish,
            "revise": self.team.revise,
            "approve": self.team.approve,
            "roadmap": self.team.roadmap,
            "begin": self.team.begin,
            "gate": self.team.gate,
            "checkpoint": self.team.checkpoint,
            "handoff": self.team.handoff,
        }
        replies = []
        for a in actions:
            need(
                isinstance(a, dict) and isinstance(a.get("op"), str) and a["op"] in allowed,
                "Invalid operation",
            )
            need(a["op"] != "approve" or len(actions) == 1, "Record human approval separately")
            need(self.info()["phase"] == "open", "This run is closed")
            fn = allowed[a["op"]]
            kwargs = {k: v for k, v in a.items() if k != "op"}
            try:
                inspect.signature(fn).bind(**kwargs)
            except TypeError as exc:
                raise Invalid("Invalid arguments for " + a["op"]) from exc
            replies.append(fn(**kwargs))
        if key is not None:
            self.db.execute("INSERT INTO receipts VALUES (?,?,?)", (key, digest, dump(replies)))
        return replies
