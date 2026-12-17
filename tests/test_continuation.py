"""The host owns actual transport. Exercise the board's contact and transfer contracts."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_board import ROOT, task

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "runtime/scripts"))
import continuation
from swarm import run_cli
from swarm_core import Invalid, board, create, db_path
from test_teamwork import spec

import configure_resume
import install


class Continuation(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.host = "claude"
        self.run = None

    def cli(self, *args, session="host-a", run=None, root=None):
        flags = ["--project", str(root or self.root), "--session", session]
        if run:
            flags.extend(["--run", run])
        return run_cli([*flags, *args])

    def probe(self, *args, run=None, session="host-b"):
        return self.cli("devam", "--host", self.host, *args, run=run, session=session)

    def setup_run(self, host="claude", folder=None):
        self.host = host
        project = folder or self.root
        self.run = create(project, "Approved", host, "host-a", scope=spec())
        self.manager = "a1111111111111111" if host == "claude" else "/root/manager4"
        self.worker = (
            "a2222222222222222" if host == "claude" else "00000000-1111-2222-3333-444444444444"
        )
        self.reviewer = "a3333333333333333" if host == "claude" else "/root/reed4"
        model = ["--model", "gpt-6.3-astra", "--effort", "low"] if host == "codex" else []

        def r(*cmd):
            return self.cli(*cmd, run=self.run, root=project)

        r("approve", r("status")["digest"], "Approved by test owner")
        path = self.root / "data.json"
        path.write_text(json.dumps([dict(id="first", title="Review", covers=["sources", "brief"])]))
        r("roadmap", str(path))
        r("begin", "first", "manager4", self.manager, *model)
        path.write_text(
            json.dumps(
                {
                    "members": [
                        {"name": "neon", "model": "neon/high"},
                        {"name": "external", "model": "astra/high"},
                    ],
                    "tasks": [task(owner="keel4", reviewer="reed4", locks=["file.txt"])],
                }
            )
        )
        r("plan", str(path))
        r("start", "one", "--as", "keel4", "--handle", self.worker)
        r("bind", "reed4", self.reviewer, *model[:2])
        r("bind", "neon", "remote-neon")
        r("bind", "external", "remote-astra")

    def test_find_unique_nested_active_without_relaxing_list(self):
        self.assertEqual(self.probe()["state"], "none")
        self.assertFalse((self.root / ".swarm").exists())
        project = self.root / "teamwork_projects/sample"
        project.mkdir(parents=True)
        self.setup_run(folder=project)
        draft = create(self.root, "Draft", "codex", "host-a", scope=spec())
        self.assertEqual(self.cli("--mode", "teamwork", "list", session="host-b"), [])
        self.assertEqual(self.cli("devam", "--host", "codex")["state"], "approval_required")
        with self.assertRaises(Invalid):
            self.probe(run=draft)
        db = db_path(project, self.run)
        before = db.read_bytes()
        self.assertEqual(self.probe()["workspace"], "teamwork_projects/sample")
        second = create(self.root, "Other", self.host, "host-a", scope=spec())
        self.assertEqual(self.probe()["state"], "choose")
        self.assertEqual(self.probe(run=self.run)["state"], "probe")
        self.assertEqual(db.read_bytes(), before)
        with board(self.root, second, True) as h:
            h.db.execute("UPDATE info SET phase='done'")
        self.assertEqual(self.probe()["run"], self.run)

    def test_individual_results_both_hosts_keep_reachable_replace_only_confirmed(self):
        for host in ["claude", "codex"]:
            with self.subTest(host=host):
                self.setup_run(host)
                p = self.probe()
                self.assertIn(
                    "SendMessage" if host == "claude" else "followup_task", p["contact_rule"]
                )
                targets = {m["name"]: m for m in p["agents"]}
                self.assertEqual(set(targets), {"keel4", "reed4", "manager4"})
                self.assertEqual(targets["keel4"]["target"], self.worker)
                self.assertEqual(targets["manager4"]["target"], self.manager)
                self.assertEqual(len(self.probe(session="host-a")["agents"]), 3)
                self.assertNotIn(self.worker, json.dumps(self.cli("snapshot", run=self.run)))
                args = [
                    "--ticket",
                    p["ticket"],
                    "--alive",
                    "manager4=" + targets["manager4"]["echo"],
                    "--unknown",
                    "reed4",
                    "--lost",
                    "keel4=not_found",
                ]
                out = self.probe(*args, run=self.run)
                self.assertEqual(out["state"], "uncertain")
                self.assertEqual(out["unknown"], ["reed4"])
                self.assertEqual([m["new"] for m in out["queued"]], ["keel5"])
                with board(self.root, self.run) as h:
                    self.assertEqual(h.member("manager4")["host_session"], "host-b")
                    self.assertEqual(h.member("reed4")["host_session"], "host-a")
                    self.assertEqual(h.member("keel4", False)["state"], "retired")
                    self.assertEqual(h.task("one")["owner"], "keel5")
                    self.assertEqual(h.task("one")["state"], "rework")
                    self.assertEqual(h.member("external")["state"], "waiting")
                    self.assertFalse(h.one("SELECT name FROM native_routes WHERE name='keel4'"))
                brief = (self.root / out["queued"][0]["brief"]).read_text(encoding="utf8")
                self.assertIn("file.txt", brief)
                self.assertNotIn(self.worker, brief)
                with self.assertRaises(Invalid):
                    self.probe(*args, run=self.run)
                self.assertEqual(self.probe()["queued"], out["queued"])

    def test_unknown_contacts_are_checked_again_and_only_explicit_errors_transfer(self):
        self.setup_run()
        first = self.probe()
        args = ["--ticket", first["ticket"]]
        for m in first["agents"]:
            args.extend(["--unknown", m["name"]])
        out = self.probe(*args, run=self.run)
        self.assertEqual(out["state"], "uncertain")
        self.assertEqual(out["queued"], [])
        again = self.probe()
        self.assertEqual(len(again["agents"]), 3)
        self.assertNotEqual(first["ticket"], again["ticket"])
        args = ["--ticket", again["ticket"]]
        for m in again["agents"]:
            if m["name"] == "reed4":
                args.extend(["--lost", "reed4=no_transcript"])
            else:
                args.extend(["--alive", m["name"] + "=" + m["echo"]])
        out = self.probe(*args, run=self.run)
        self.assertEqual(out["state"], "ready")
        self.assertEqual(set(out["kept"]), {"manager4", "keel4"})
        self.assertEqual([w["new"] for w in out["queued"]], ["reed5"])
        with board(self.root, self.run) as h:
            self.assertEqual(h.task("one")["owner"], "keel4")
            self.assertEqual(h.task("one")["reviewer"], "reed5")
            self.assertEqual(h.member("keel4")["state"], "working")

    def test_invalid_board_and_empty_selection_do_not_choose_another_run(self):
        self.setup_run()
        with self.assertRaises(Invalid):
            self.cli("--run", "", "devam", "--host", self.host)
        (self.root / ".swarm/tw-1111111111111111.sqlite").write_bytes(b"not a board")
        with self.assertRaises(Invalid):
            self.probe()
        self.assertEqual(self.probe(run=self.run)["run"], self.run)

    def test_missing_partial_duplicate_stale_or_timeout_reports_never_transfer(self):
        self.setup_run()
        p = self.probe()
        t = ["--ticket", p["ticket"]]
        base = ["--lost", "keel4=unreachable", "--lost", "reed4=no_transcript"]
        db = db_path(self.root, self.run)
        before = db.read_bytes()
        for extra in [
            [],
            ["--lost", "keel4=not_found"],
            ["--lost", "manager4=timeout"],
            ["--alive", "manager4=fake"],
            ["--unknown", "external"],
            ["--lost", "manager4=permission"],
        ]:
            with self.assertRaises(Invalid):
                self.probe(*t, *base, *extra, run=self.run)
        with self.assertRaises(Invalid):
            self.probe(*t, *base, "--unknown", "manager4", run=self.run, session="other")
        self.assertEqual(db.read_bytes(), before)
        self.cli("post", "Concurrent contact", "--to", "all", run=self.run)
        with self.assertRaises(Invalid):
            self.probe(*t, *base, "--unknown", "manager4", run=self.run)

    def test_failed_batch_rolls_back_transfers_routes_and_new_files(self):
        self.setup_run()
        p = self.probe()
        args = ["--ticket", p["ticket"]]
        for m in p["agents"]:
            args.extend(["--lost", m["name"] + "=closed"])
        original = continuation.rehydrate

        def fail(h, old, *rest):
            if old == "reed4":
                raise OSError("simulated interruption")
            return original(h, old, *rest)

        with patch.object(continuation, "rehydrate", fail):
            with self.assertRaises(OSError):
                self.probe(*args, run=self.run)
        self.assertEqual(self.probe()["agents"][0]["target"], self.manager)
        self.assertFalse(list((self.root / ".swarm" / self.run / "handoff").glob("*.md")))
        out = self.probe(*args, run=self.run)
        self.assertEqual([w["new"] for w in out["queued"]], ["manager5", "keel5", "reed5"])
        self.assertEqual(self.probe()["state"], "ready")
        self.assertEqual(self.probe()["queued"], out["queued"])

    def test_unclaimed_legacy_retirement_and_name_fallback(self):
        self.setup_run()
        with board(self.root, self.run, True) as h:
            h.db.execute("DROP TABLE native_routes")
        self.assertEqual(self.probe()["agents"][0]["target"], "manager4")
        self.cli("reconcile", "--session", "host-b", "--apply", run=self.run)
        p = self.probe()
        self.assertEqual(len(p["pending"]), 3)
        self.assertEqual(p["agents"], [])
        result = self.probe("--ticket", p["ticket"], run=self.run)
        self.assertEqual(len(result["queued"]), 3)

    def test_report_file_fallback_session_and_paused_member(self):
        self.setup_run()
        self.cli("pause", "reed4", "permission", run=self.run)
        p = self.probe(session="")
        self.assertEqual(len(p["agents"]), 2)
        outcomes = {"alive": [m["name"] + "=" + m["echo"] for m in p["agents"]]}
        report = self.root / "report.json"
        report.write_text(json.dumps(outcomes))
        result = self.probe(
            "--ticket",
            p["ticket"],
            "--report",
            str(report),
            session=p["session_label"],
            run=self.run,
        )
        self.assertEqual(set(result["kept"]), {"keel4", "manager4"})
        with board(self.root, self.run) as h:
            self.assertEqual(h.member("reed4")["state"], "paused")
            self.assertEqual(h.member("keel4")["host_session"], p["session_label"])


class UserInstructionTests(unittest.TestCase):
    def test_removal_preserves_utf8_bom_newlines_and_unrelated_instructions(self):
        block = configure_resume.rule("claude", ROOT)
        for old in ("", "Özel", "Özel\r\n", "\ufeffÖzel", "\ufeffÖzel\n"):
            original = old.encode()
            changed = configure_resume.merged(original, block)
            self.assertEqual(configure_resume.merged(changed, block), changed)
            self.assertEqual(configure_resume.merged(changed, ""), original)
        with self.assertRaises(ValueError):
            configure_resume.merged(("Content " + block).encode(), "")
        with self.assertRaises(ValueError):
            configure_resume.merged((block + block).encode(), "")

    def test_managed_block_does_not_trust_changed_installation(self):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            home = Path(t).resolve()
            install.install(home=home)
            (home / ".agents/skills/teamwork/scripts/continuation.py").write_text("changed")
            with self.assertRaises(ValueError):
                configure_resume.configure(home=home)
            self.assertFalse((home / ".codex/AGENTS.md").exists())
            self.assertFalse((home / ".claude/CLAUDE.md").exists())

    def test_managed_block_opt_in_idempotence_custom_instructions_and_removal(self):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            home = Path(t).resolve()
            install.install(home=home)
            codex = home / ".codex/AGENTS.override.md"
            claude = home / ".claude/CLAUDE.md"
            codex.parent.mkdir()
            old = "Özel içerik\r\n".encode()
            codex.write_bytes(old)
            self.assertEqual(configure_resume.configure(home=home, dry_run=True), 0)
            self.assertFalse(claude.exists())
            self.assertEqual(configure_resume.configure(home=home, check=True), 1)
            configure_resume.configure(home=home)
            configure_resume.configure(home=home)
            for f, tool in [(codex, "followup_task"), (claude, "SendMessage")]:
                data = f.read_text(encoding="utf8")
                self.assertEqual(data.count(configure_resume.BEGIN), 1)
                self.assertIn(tool, data)
                self.assertIn("--project . devam", data)
            self.assertTrue(codex.read_bytes().startswith(old))
            self.assertEqual(configure_resume.configure(home=home, check=True), 0)
            self.assertFalse((home / ".codex/config.toml").exists())
            self.assertFalse((home / ".claude/settings.json").exists())
            configure_resume.configure(home=home, remove=True)
            self.assertEqual(codex.read_bytes(), old)
            self.assertEqual(claude.read_bytes(), b"")
