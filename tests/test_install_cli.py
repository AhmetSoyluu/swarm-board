import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "runtime" / "scripts"))
from swarm import run_cli
from swarm_core import Invalid

import install


class Installation(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name).resolve()
        self.project = self.home / "some project"
        self.project.mkdir()
        self.codex = self.home / ".agents/skills/swarm"
        self.claude = self.home / ".claude/skills/swarm"
        self.out = io.StringIO()

    def install(self, *args, **kw):
        with contextlib.redirect_stdout(self.out):
            return install.install(*args, home=self.home, **kw)

    def cli(self, *args, folder=None, ok=True, stdin=None):
        f = (folder or self.codex) / "scripts/swarm.py"
        env = dict(os.environ, CLAUDE_SESSION_ID="claude-session", CODEX_THREAD_ID="codex-thread")
        p = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                str(f),
                "--project",
                str(self.project),
                *map(str, args),
            ],
            input=stdin,
            encoding="utf-8",
            capture_output=True,
            timeout=20,
            env=env,
        )
        self.assertEqual(p.returncode, 0 if ok else 2, p.stderr)
        return json.loads(p.stdout) if ok else json.loads(p.stderr)

    def test_dry_run_no_host_settings(self):
        self.assertEqual(self.install(dry_run=True), 0)
        self.assertEqual(self.install(check=True), 1)
        self.assertFalse(self.codex.exists())
        self.assertEqual(self.install(), 0)
        self.assertEqual(self.install(check=True), 0)
        self.assertFalse((self.home / ".claude/settings.json").exists())
        self.assertFalse((self.home / ".codex/config.toml").exists())
        for folder in (self.codex, self.claude):
            for name in ("swarm", "teamwork"):
                target = folder.parent / name
                text = (target / "SKILL.md").read_text(encoding="utf8")
                self.assertIn(f"name: {name}", text)
                self.assertTrue((target / "web/app.js").is_file())
                self.assertTrue((target / "scripts/recovery.py").is_file())
                self.assertTrue((target / "references/dispatch.md").is_file())
                if name == "teamwork":
                    self.assertTrue((target / "references/teamwork.md").is_file())
                    self.assertIn("reconcile --session", text)
                    self.assertIn("rehydrate OLD --as NEW", text)
                if folder == self.codex:
                    self.assertIn(
                        "allow_implicit_invocation: false",
                        (target / "agents/openai.yaml").read_text(),
                    )
                else:
                    self.assertIn("disable-model-invocation: true", text)
                    self.assertEqual(text.count("$ARGUMENTS"), 1)

    def test_exact_backup_and_idempotence(self):
        self.claude.mkdir(parents=True)
        (self.claude / "local").write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual((self.claude / "local").read_bytes(), b"keep")
        self.install(upgrade=True)
        self.install(upgrade=True)
        backups = list((self.home / ".claude/swarm-board-backups").glob("*/swarm/local"))
        self.assertEqual([p.read_bytes() for p in backups], [b"keep"])
        self.assertEqual(self.install(check=True), 0)
        (self.codex / "SKILL.md").write_bytes(b"drift")
        self.assertEqual(self.install(check=True), 1)

    def test_rollback_when_a_later_target_fails(self):
        self.claude.mkdir(parents=True)
        (self.claude / "local").write_bytes(b"before")
        rename = Path.rename

        def fault(path, target):
            if target == self.codex:
                raise OSError("simulated write failure")
            return rename(path, target)

        with patch.object(Path, "rename", fault):
            with self.assertRaises(OSError):
                self.install(upgrade=True)
        self.assertEqual((self.claude / "local").read_bytes(), b"before")
        self.assertFalse((self.claude.parent / "teamwork").exists())

    def test_session_environment_is_host_specific(self):
        self.install()
        a = self.cli("init", "Chrome", "--host", "codex")
        b = self.cli("init", "Studio", "--host", "claude", folder=self.claude)
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(self.cli("status")["id"], a["id"])
        self.assertEqual(self.cli("status", folder=self.claude)["id"], b["id"])
        self.assertEqual(
            self.cli("--session", "codex-thread", "status", folder=self.claude)["id"], a["id"]
        )
        self.assertEqual(self.cli("--run", a["id"], "status", folder=self.claude)["id"], a["id"])

    def test_codex_lead_requires_astra_and_tracks_effort(self):
        self.install(target="codex")
        run = self.cli("init", "Edit", "--host", "codex", "--plan", ROOT / "examples/swarm.json")
        self.assertEqual(run["required_orchestrator"], "gpt-6.3-astra")
        start = ["start", "sources", "--as", "ash", "--handle", "fixture-ash"]
        self.assertIn("Astra", self.cli(*start, ok=False)["error"])
        self.assertIn(
            "astra",
            self.cli("lead", "--model", "gpt-6.2-sol", "--effort", "high", ok=False)["error"],
        )
        self.assertNotIn("last_orchestrator", self.cli("status"))
        for effort in ("low", "high"):
            self.cli(
                "lead",
                "--model",
                "gpt-6.3-astra",
                "--effort",
                effort,
                "--handle",
                "fixture-manager",
            )
            state = self.cli("status")
            self.assertEqual(
                state["last_orchestrator"], {"model": "gpt-6.3-astra", "reasoning_effort": effort}
            )
            self.assertEqual(state["usage"]["agents"], 1)
        self.cli(
            "lead",
            "--model",
            "gpt-6.3-astra",
            "--effort",
            "medium",
            "--handle",
            "fixture-replacement",
        )
        self.assertEqual(self.cli("status")["usage"]["agents"], 2)
        self.assertEqual(self.cli(*start)["state"], "working")

    def test_codex_private_review_and_optional_opinion_cli(self):
        self.install(target="codex")
        self.cli("init", "Private", "--host", "codex", "--plan", ROOT / "examples/swarm.json")
        self.cli("lead", "--model", "gpt-6.3-astra", "--effort", "low")
        self.cli("start", "sources", "--as", "ash", "--handle", "native-ash")
        self.cli("submit", "sources", "Offline fixture", "--as", "ash")
        self.cli("bind", "reed", "native-reed", "--model", "gpt-6.3-astra")
        start = ("start", "sources", "--as", "reed")
        self.assertIn("Neon", self.cli(*start, ok=False)["error"])
        self.cli(*start, "--native-reason", "private")
        advice = self.cli(
            "opinion",
            "sources",
            "third",
            "native-third",
            "critical-uncertainty",
            "Is a credit missing?",
            "Two credits missing",
            "--model",
            "gpt-6.2-sol",
            "--effort",
            "medium",
        )
        self.assertTrue(advice["advisory"])
        self.assertEqual(self.cli("status")["tasks"]["reviewing"], 1)
        self.cli("review", "sources", "fix", "Missing credits", "--as", "reed")
        self.assertEqual(self.cli("status")["tasks"]["rework"], 1)

    def test_codex_teamwork_manager_flags(self):
        self.install(target="codex")
        run = self.cli(
            "teamwork", "Video", "--host", "codex", "--scope", ROOT / "examples/scope.json"
        )
        self.cli("approve", run["digest"], "Offline test only")
        self.cli(
            "roadmap",
            "-",
            stdin=json.dumps([dict(id="only", title="All", covers=["sources", "brief"])]),
        )
        self.assertIn("astra", self.cli("begin", "only", "first", "m1", ok=False)["error"])
        self.cli("begin", "only", "first", "m1", "--model", "gpt-6.3-astra", "--effort", "low")
        self.cli(
            "handoff", "second", "m2", "Take over", "--model", "gpt-6.3-astra", "--effort", "high"
        )
        self.assertEqual(self.cli("status")["last_orchestrator"]["reasoning_effort"], "high")

    def test_cli_and_inert_unicode(self):
        self.install(target="codex")
        self.cli("init", "Işık ve renk", "--plan", ROOT / "examples/swarm.json")
        self.assertEqual(len(self.cli("next")), 2)
        args = ["--key", "unique", "apply", "-"]
        payload = '[{"op":"post","name":"user","to":"iris","text":"Bir not <script>"}]'
        a = self.cli(*args, stdin=payload)
        self.assertEqual(a, self.cli(*args, stdin=payload))
        messages = self.cli("listen", "--as", "coordinator", "--timeout", "0")["events"]
        self.assertTrue(any("Bir not" in x["body"] for x in messages))
        self.assertIn("error", self.cli("apply", "-", ok=False, stdin='[{"op":"approve"}]'))
        self.assertIn("error", self.cli("post", "@unknown test", ok=False))

    def test_default_child_workspace_and_artifacts(self):
        base = ["--session", "fixture", "--project", str(self.project)]
        nested = [
            "--session",
            "fixture",
            "--project",
            str(self.project / "teamwork_projects" / "one"),
        ]
        with self.assertRaises(Invalid):
            run_cli(["teamwork", "draft", "--scope", str(ROOT / "examples/scope.json")])
        new = run_cli(nested + ["teamwork", "draft", "--scope", str(ROOT / "examples/scope.json")])
        path = Path(new["artifacts"])
        self.assertTrue((path / "REQUEST.md").is_file())
        self.assertEqual(run_cli(base + ["--mode", "teamwork", "status"])["id"], new["id"])
        run_cli(base + ["--run", new["id"], "approve", new["digest"], "fixture approval"])
        self.assertIn("fixture approval", (path / "REQUEST.md").read_text(encoding="utf8"))
        self.assertEqual(run_cli(base + ["list"])[0]["workspace"], "teamwork_projects/one")
        run_cli(nested + ["teamwork", "second", "--scope", str(ROOT / "examples/scope.json")])
        with self.assertRaises(Invalid):
            run_cli(base + ["--mode", "teamwork", "status"])

    def test_non_host_relative_home_and_invalid_targets(self):
        self.claude.parent.mkdir(parents=True)
        self.claude.write_bytes(b"preserved")
        with self.assertRaises(ValueError):
            self.install(upgrade=True)
        self.assertEqual(self.claude.read_bytes(), b"preserved")


if __name__ == "__main__":
    unittest.main()
