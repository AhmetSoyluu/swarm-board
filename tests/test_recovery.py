"""Recovery through the CLI with temporary boards and synthetic host identities."""

import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_board import ROOT, task

sys.path.insert(0, str(ROOT / "runtime" / "scripts"))
import swarm_core
from swarm import run_cli
from swarm_core import Invalid, board, create, db_path


class Recovery(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()

    def cli(self, *args, session="session-a"):
        return run_cli(
            ["--project", str(self.root), "--run", self.run_id, "--session", session, *args]
        )

    def start_run(self):
        self.run_id = create(
            self.root,
            "Output checks",
            "claude",
            "session-a",
            plan={
                "members": [
                    {"name": "external", "model": "astra/high"},
                    {"name": "other", "model": "neon/medium", "role": "verifier"},
                    {"name": "live"},
                ],
                "tasks": [
                    task(locks=["out/one.txt"]),
                    task("two", locks=["out/two.txt"]),
                    task("three", owner="external", reviewer="other", locks=["other.txt"]),
                ],
            },
        )
        self.cli("start", "one", "--as", "maker", "--handle", "host-worker")
        self.cli("bind", "qa", "host-review")
        self.cli("start", "three", "--as", "external", "--handle", "astra-task")
        self.cli("bind", "other", "neon-task")
        self.cli("bind", "live", "current", session="session-b")

    def test_preview_release_and_transfer_with_history(self):
        self.start_run()
        for i in (1, 2):
            output = f"Output {i}\nprivate@example.invalid\nPID CMD\n12 hidden-process"
            self.cli("submit", "one", output, "--as", "maker")
            self.cli("start", "one", "--as", "qa")
            self.cli("review", "one", "fix", f"Fix {i}", "--as", "qa")
            self.cli("start", "one", "--as", "maker")
        path = db_path(self.root, self.run_id)
        before = path.read_bytes()
        preview = self.cli("reconcile", "--session", "session-b")
        self.assertEqual(preview["stale"], ["maker", "qa"])
        self.assertFalse(preview["applied"])
        self.assertNotIn("session-a", json.dumps(self.cli("snapshot")))
        self.assertEqual(path.read_bytes(), before)
        changes = self.cli("reconcile", "--session", "session-b", "--apply")
        self.assertEqual(changes["retired"], preview["stale"])
        self.assertEqual(self.cli("status")["members"]["retired"], 2)
        self.assertEqual(self.cli("brief", "one")["state"], "rework")
        again = self.cli("reconcile", "--apply", session="session-b")
        self.assertEqual(again["stale"], [])
        self.assertEqual(again["pending"], preview["stale"])

        folder = self.root / ".swarm" / self.run_id
        folder.mkdir(exist_ok=True)
        (folder / "scope_corrections.md").write_text("Private scope content", encoding="utf8")
        swap = self.cli("rehydrate", "maker", "--as", "next-maker", session="session-b")
        self.assertCountEqual(swap["tasks"], ["one", "two"])
        brief = folder / "handoff/next-maker.md"
        self.assertEqual(brief, Path(swap["brief"]))
        content = brief.read_text(encoding="utf8")
        for text in (
            "worker",
            "Design one",
            "Inspect one",
            "out/one.txt",
            "out/two.txt",
            "Output 2",
            "Fix 1",
            "Fix 2",
            "scope_corrections.md",
        ):
            self.assertIn(text, content)
        for text in (
            "Output 1",
            "other.txt",
            "example.invalid",
            "hidden-process",
            "host-worker",
            "session-a",
            "Private scope content",
        ):
            self.assertNotIn(text, content)
        with self.assertRaises(Invalid):
            self.cli("start", "one", "--as", "maker", "--handle", "new-id")
        with self.assertRaises(Invalid):
            self.cli("rehydrate", "maker", "--as", "another")
        self.cli("start", "one", "--as", "next-maker", "--handle", "new-id", session="session-b")
        with board(self.root, self.run_id) as h:
            self.assertEqual(h.member("next-maker")["host_session"], "session-b")
            self.assertEqual(h.member("maker", active=False)["reason"], "host session ended")
            self.assertEqual(h.member("external")["state"], "working")

    def test_handoff_keeps_arithmetic_and_redacts_phone_numbers(self):
        self.start_run()
        total = "259 (77+67+36+79)"
        text = f"Checkpoint DEMO1234|{total}\nCall +1 (202) 555-0142 or 202-555-0137"
        self.cli("submit", "one", text, "--as", "maker")
        self.cli("start", "one", "--as", "qa")
        fix = f"Keep {total}. Verify the second batch.\nContact +90 (000) 000 00 00."
        self.cli("review", "one", "fix", fix, "--as", "qa")
        swap = self.cli("rehydrate", "maker", "--as", "new-maker")
        brief = Path(swap["brief"]).read_text(encoding="utf8")
        self.assertIn(f"Checkpoint DEMO1234|{total}", brief)
        self.assertIn(f"Keep {total}. Verify the second batch.", brief)
        self.assertIn("Call [redacted] or [redacted]", brief)
        self.assertIn("Contact [redacted].", brief)
        self.assertNotIn("555", brief)
        self.assertNotIn("000", brief)

    def test_old_schema_is_read_only_until_binding(self):
        legacy = swarm_core.SCHEMA.replace(", host_session TEXT DEFAULT 'unknown'", "")
        with patch.object(swarm_core, "SCHEMA", legacy):
            self.run_id = create(self.root, "Old", "claude", "a", plan={"tasks": [task()]})
            with board(self.root, self.run_id, True) as h:
                h.start("one", "maker", "before-upgrade")
        db = db_path(self.root, self.run_id)
        before = db.read_bytes()
        self.assertEqual(self.cli("status")["phase"], "open")
        result = self.cli("reconcile", "--session", "session-b")
        self.assertEqual(result["details"][0]["session"], "unknown")
        self.assertEqual(before, db.read_bytes())
        with board(self.root, self.run_id) as h:
            self.assertNotIn(
                "host_session", [r[1] for r in h.db.execute("pragma table_info(members)")]
            )
        self.cli("bind", "qa", "new-reviewer", session="session-b")
        with board(self.root, self.run_id) as h:
            self.assertEqual(h.member("maker")["host_session"], "unknown")
            self.assertEqual(h.member("qa")["host_session"], "session-b")

    def test_failed_transfer_does_not_overwrite_or_retire(self):
        self.start_run()
        folder = self.root / ".swarm" / self.run_id / "handoff"
        folder.mkdir(parents=True)
        previous = folder / "taken.md"
        previous.write_text("Preserve this", encoding="utf8")
        for old, new in (
            ("maker", "maker"),
            ("maker", "../escape"),
            ("maker", "taken"),
            ("maker", "live"),
            ("external", "fresh"),
            ("other", "fresh"),
        ):
            with self.assertRaises(Invalid):
                self.cli("rehydrate", old, "--as", new)
        self.assertEqual(previous.read_text(encoding="utf8"), "Preserve this")
        self.assertEqual(self.cli("brief", "one")["state"], "working")
        self.assertEqual(self.cli("status")["members"].get("retired", 0), 0)

    def test_same_session_concurrent_replacement(self):
        self.start_run()

        def claim(name):
            try:
                return self.cli("rehydrate", "maker", "--as", name)["brief"]
            except Invalid:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            claimed = list(filter(None, pool.map(claim, ["left", "right"])))
        self.assertEqual(len(claimed), 1)
        folder = self.root / ".swarm" / self.run_id / "handoff"
        self.assertEqual(list(folder.glob("*.md")), [Path(claimed[0])])
        self.assertEqual(self.cli("brief", "one")["owner"], Path(claimed[0]).stem)

    def test_manager_and_in_progress_review_on_both_hosts(self):
        for host in ("claude", "codex"):
            with self.subTest(host=host):
                spec = json.loads((ROOT / "examples/scope.json").read_bytes())
                self.run_id = create(self.root, "Review", host, "session-a", scope=spec)
                flags = ["--model", "gpt-6.3-astra", "--effort", "high"] if host == "codex" else []
                self.cli("approve", self.cli("status")["digest"], "Offline fixture")
                plan = self.root / "plan.json"
                plan.write_text(
                    json.dumps([{"id": "first", "title": "Test", "covers": ["sources", "brief"]}]),
                    encoding="utf8",
                )
                self.cli("roadmap", str(plan))
                self.cli("begin", "first", "manager", "old-manager", *flags)
                plan.write_text(
                    json.dumps({"tasks": [task(locks=["out/one.txt"])]}), encoding="utf8"
                )
                self.cli("plan", str(plan))
                self.cli("start", "one", "--as", "maker", "--handle", "writer")
                self.cli("submit", "one", "Submitted output", "--as", "maker")
                if host == "codex":
                    self.cli("bind", "qa", "reviewer", "--model", "gpt-6.3-astra")
                self.cli("start", "one", "--as", "qa", "--handle", "reviewer")
                self.assertFalse(self.cli("reconcile")["stale"])
                result = self.cli("reconcile", "--session", "session-b", "--apply")
                self.assertEqual(result["retired"], ["maker", "manager", "qa"])
                self.assertEqual(self.cli("brief", "one")["state"], "review")
                manager = self.cli("rehydrate", "manager", "--as", "next-manager")
                self.assertEqual(manager["bind_with"], "bind")
                self.assertIn("first", Path(manager["brief"]).read_text(encoding="utf8"))
                if host == "codex":
                    with self.assertRaises(Invalid):
                        self.cli(
                            "bind",
                            "next-manager",
                            "new-manager",
                            "--model",
                            "gpt-6.1-terra",
                            "--effort",
                            "low",
                        )
                self.cli("bind", "next-manager", "new-manager", *flags, session="session-b")
                verifier = self.cli("rehydrate", "qa", "--as", "next-qa")
                text = Path(verifier["brief"]).read_text(encoding="utf8")
                self.assertIn("Read-only", text)
                self.assertIn("Submitted output", text)
                self.cli(
                    "start",
                    "one",
                    "--as",
                    "next-qa",
                    "--handle",
                    "new-reviewer",
                    session="session-b",
                )
                self.cli("review", "one", "pass", "Checked", "--as", "next-qa")
                self.assertEqual(self.cli("status")["tasks"], {"completed": 1})
                with board(self.root, self.run_id) as h:
                    self.assertEqual(h.team.current()["manager"], "next-manager")
                    self.assertEqual(h.member("next-manager")["host_session"], "session-b")
