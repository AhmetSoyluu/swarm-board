"""Exercise both hosts against isolated boards and inert wrapper processes."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime" / "scripts"))
import hybrid
from swarm_core import Invalid, board, create
from teamwork import validate_spec
from test_board import Base, task
from test_teamwork import spec


class Routing(Base):
    def setUp(self):
        super().setUp()
        self.scripts = self.root / "trusted"
        self.scripts.mkdir()
        self.providers = {k: self.scripts / f"{k}.ps1" for k in ("astra", "neon")}
        self.providers["astra"].write_text("-ComputerUse")
        (self.scripts / "computer_use.py").touch()
        self.host = "claude"
        self.run = create(self.root, "Swarm", self.host)
        self.sent = []
        self.rc = 0
        self.value = "Çıktı. No further actions."
        self.log = b"[neon] account=agy3 exit=0 answer=reply.txt\n"
        wrappers = patch.object(
            hybrid, "installation", side_effect=lambda: (self.host, self.providers)
        )
        wrappers.start()
        self.addCleanup(wrappers.stop)
        permission = patch.object(hybrid, "needs_permission", return_value=False)
        permission.start()
        self.addCleanup(permission.stop)
        spawn = patch.object(hybrid.subprocess, "Popen", side_effect=self.fake_process)
        self.launch = spawn.start()
        self.addCleanup(spawn.stop)

    def fake_process(self, argv, **kwargs):
        self.sent.append((argv, kwargs))
        result = Path(argv[argv.index("-Out") + 1])
        self.assertFalse(result.exists())
        p = Mock(pid=993, returncode=self.rc)

        def communicate():
            # This must be possible in another connection while the wrapper is running.
            with board(self.root, self.run, True) as hub:
                self.assertTrue(
                    hub.one("SELECT 1 FROM posts WHERE kind IN ('dispatch','gate-start')")
                )
            if self.value is not None:
                result.write_text(self.value, encoding="utf-8-sig")
            return self.log, None

        p.communicate.side_effect = communicate
        return p

    def dispatch(self, *args):
        cmd = ["--project", str(self.root), "--run", self.run, "dispatch", *args]
        return hybrid.dispatch(hybrid.parse(cmd))

    def team(self, **options):
        self.run = create(self.root, "Team", self.host, scope=dict(spec(), **options))

    def begin(self):
        digest = self.read("status")["digest"]
        self.action("approve", digest=digest, confirmation="Synthetic test fixture")
        self.action(
            "roadmap", milestones=[{"id": "one", "title": "One", "covers": ["sources", "brief"]}]
        )
        settings = {"model": "gpt-6.3-astra", "effort": "low"} if self.host == "codex" else {}
        self.action("begin", milestone="one", name="lead", handle="fixture-manager", **settings)
        self.plan(task(locks=["output"]))

    def test_weight_and_missing_siblings(self):
        for host in ("claude", "codex"):
            for effort, model in hybrid.MODELS[host].items():
                self.assertEqual(
                    hybrid.choose(host, "creative", effort, self.providers), (host, model)
                )
                self.assertEqual(hybrid.choose(host, "build", effort, {}), (host, model))
            self.assertEqual(hybrid.choose(host, "build", "low", self.providers)[0], host)
            self.assertEqual(
                hybrid.choose(host, "review", "high", self.providers)[0],
                "neon" if host == "codex" else "astra",
            )
            self.assertEqual(hybrid.choose(host, "plan", "high", self.providers)[0], "neon")
            self.assertEqual(
                hybrid.choose(host, "general", "high", self.providers, "native")[0], host
            )
            with self.assertRaises(Invalid):
                hybrid.choose(host, "desktop", "low", {})
            with self.assertRaises(Invalid):
                hybrid.choose(host, "general", "medium", {}, "neon")
        self.assertEqual(hybrid.choose("claude", "plan", "medium", self.providers)[0], "neon")
        self.assertEqual(hybrid.choose("codex", "plan", "medium", self.providers)[0], "codex")
        self.assertEqual(
            hybrid.choose("codex", "plan", "medium", self.providers, "neon")[0], "neon"
        )

    def test_codex_decisions_keep_astra_and_workers_keep_their_tiers(self):
        self.host = "codex"
        self.run = create(self.root, "Design", self.host)
        self.plan(task())
        with self.assertRaisesRegex(Invalid, "Astra orchestrator"):
            self.dispatch("one", "build", "high", "--send")
        self.action("lead", model="gpt-6.3-astra", effort="low")
        for effort in ("low", "medium", "high", "xhigh"):
            answer = self.dispatch("one", "decision", effort, "--send")
            self.assertEqual((answer["model"], answer["effort"]), ("gpt-6.3-astra", effort))
            self.assertFalse(answer["sent"])
        self.assertEqual(self.dispatch("one", "general", "low")["model"], "gpt-6.1-terra")
        self.assertEqual(self.dispatch("one", "general", "medium")["model"], "gpt-6.3-astra")
        self.assertEqual(
            self.dispatch("one", "review", "high", "--only", "native")["model"], "gpt-6.3-astra"
        )
        self.launch.assert_not_called()

    def codex_work(self, *, team=False, providers=("neon", "astra")):
        self.host = "codex"
        if team:
            self.team(providers=list(providers))
            self.begin()
        else:
            self.run = create(self.root, "Review", self.host)
            self.action("lead", model="gpt-6.3-astra", effort="low")
            self.plan(task(locks=["output", "desktop"]))

    def test_codex_terra_is_light_worker_in_both_modes(self):
        for team in (False, True):
            self.codex_work(team=team)
            for kind in ("general", "creative", "research", "plan", "build"):
                with self.subTest(team=team, kind=kind):
                    route = self.dispatch("one", kind, "low", "--send")
                    self.assertEqual(
                        (route["provider"], route["model"], route["sent"]),
                        ("codex", "gpt-6.1-terra", False),
                    )
            self.assertEqual(self.dispatch("one", "decision", "low")["model"], "gpt-6.3-astra")
            self.assertEqual(self.dispatch("one", "review", "low")["provider"], "neon")
            self.action("bind", name="maker", handle="worker-id", model="gpt-6.1-terra")
            self.start(handle=None)
            self.submit()
            self.assertEqual(self.dispatch("one", "review", "medium")["provider"], "neon")
        self.assertEqual(hybrid.choose("codex", "desktop", "low", self.providers)[0], "astra")
        self.assertEqual(
            hybrid.choose("claude", "general", "low", self.providers), ("claude", "haiku")
        )
        self.launch.assert_not_called()

    def test_codex_never_reuses_a_legacy_luna_binding(self):
        for team in (False, True):
            self.codex_work(team=team)
            for old in ("gpt-6-luna", "gpt-5.6-luna", "Luna"):
                with self.assertRaisesRegex(Invalid, "terra"):
                    self.action("bind", name="maker", handle="old", model=old)
                with self.assertRaisesRegex(Invalid, "terra"):
                    self.action("plan", plan={"members": [{"name": "old", "model": old}]})
            self.action("bind", name="maker", handle="legacy-host-id")
            # Simulate a valid board saved before the upgrade.
            with board(self.root, self.run, True) as h:
                h.db.execute("UPDATE members SET model='gpt-6-luna' WHERE name='maker'")
            with self.assertRaisesRegex(Invalid, "terra"):
                self.dispatch("one", "general", "low", "--send")
            with self.assertRaisesRegex(Invalid, "terra"):
                self.start(handle=None)
            self.action("pause", name="maker", reason="blocked")
            with self.assertRaisesRegex(Invalid, "terra"):
                self.action("resume", name="maker", note="reconnect")
            self.action("retire", name="maker", reason="Reconciled", replace="fresh")
            self.assertEqual(self.read("member", "maker", False)["model"], "gpt-6-luna")
            self.assertFalse(self.read("member", "fresh")["handle"])
            route = self.dispatch("one", "general", "low")
            self.assertEqual(route["model"], "gpt-6.1-terra")
            self.action("bind", name="fresh", handle="new-host-id", model=route["model"])
            self.start(who="fresh", handle=None)
        self.launch.assert_not_called()

    def opinion(self, **kw):
        params = dict(
            subject="one",
            name="sol",
            handle="sol-id",
            reason="disagreement",
            question="Does the first frame count?",
            evidence="Frame zero is included",
            model="gpt-6.2-sol",
            effort="medium",
        )
        return self.action("opinion", **(params | kw))

    def gate_job(self, kind="critic", *extra):
        cmd = [
            "--project",
            str(self.root),
            "--run",
            self.run,
            "gate",
            kind,
            "high",
            "--brief",
            "Inspect output against the approved check",
            "--send",
            *extra,
        ]
        return hybrid.dispatch(hybrid.parse(cmd))

    def accept_gate(self, receipt, verdict="pass", **kw):
        params = dict(
            kind=receipt["gate"],
            name=receipt["as"],
            handle=receipt["handle"],
            verdict=verdict,
            evidence="Observed the fixture",
        )
        return self.action("gate", **(params | kw))

    def test_codex_neon_read_only_review_after_astra_both_modes(self):
        for team in (False, True):
            self.codex_work(team=team)
            self.dispatch("one", "build", "medium", "--send")
            self.submit()
            with self.assertRaises(Invalid):
                self.dispatch("one", "review", "medium", "--write", "--send")
            with self.assertRaises(Invalid):
                self.dispatch("one", "review", "medium", "--only", "astra", "--send")
            receipt = self.dispatch("one", "general", "low", "--send")
            self.assertEqual(receipt["model"], "neon/low")
            self.assertEqual(receipt["status"], "inspect")
            argv = self.sent[-1][0]
            self.assertNotIn("-Write", argv)
            self.assertNotIn("-ComputerUse", argv)
            body = Path(argv[argv.index("-PromptFile") + 1]).read_text(encoding="utf8")
            for part in (
                "independent",
                "edge cases",
                "optional suggestions",
                "Real output pointer",
            ):
                self.assertIn(part, body)
            self.assertEqual(self.read("task", "one")["state"], "reviewing")
            self.action("review", task="one", name="qa", verdict="pass", evidence="Inspected")
        self.assertEqual(len(self.sent), 4)

    def test_codex_neon_production_requires_native_astra(self):
        for team in (False, True):
            self.codex_work(team=team)
            self.dispatch("one", "research", "high", "--send")
            self.submit()
            self.action("retire", name="maker", reason="Ended", replace="new-maker")
            self.action("bind", name="new-maker", handle="new", model="gpt-6.3-astra")
            with self.assertRaises(Invalid):
                self.dispatch("one", "review", "low", "--only", "neon", "--send")
            route = self.dispatch("one", "review", "low", "--send")
            self.assertEqual((route["sent"], route["model"]), (False, "gpt-6.3-astra"))
            with self.assertRaisesRegex(Invalid, "Astra"):
                self.start("one", "qa", "plain")
            self.action("bind", name="qa", handle="native", model=route["model"])
            self.start("one", "qa", None)
            self.action("review", task="one", name="qa", verdict="pass", evidence="Native check")
            if team:
                self.assertEqual(self.gate_job()["model"], "gpt-6.3-astra")
        self.assertEqual(len(self.sent), 2)

    def test_codex_review_privacy_missing_wrapper_and_desktop(self):
        self.codex_work()
        self.start()
        self.submit()
        with self.assertRaises(Invalid):
            self.dispatch("one", "desktop", "high", "--send")
        self.providers.pop("neon")
        with self.assertRaisesRegex(Invalid, "Neon unavailable"):
            self.dispatch("one", "review", "medium", "--send")
        native = self.dispatch("one", "review", "low", "--only", "native", "--send")
        self.assertEqual(native["model"], "gpt-6.3-astra")
        self.providers["neon"] = self.scripts / "neon.ps1"
        self.codex_work(team=True, providers=())
        self.start()
        self.submit()
        self.assertEqual(self.dispatch("one", "review", "low", "--send")["model"], "gpt-6.3-astra")
        self.review()
        self.assertFalse(self.gate_job()["sent"])
        self.launch.assert_not_called()

    def test_codex_third_opinion_is_optional_advisory_and_independent(self):
        for team in (False, True):
            self.codex_work(team=team)
            with self.assertRaises(Invalid):
                self.opinion()
            with self.assertRaises(Invalid):
                self.action("bind", name="maker", handle="worker", model="gpt-6.2-sol")
            self.start()
            self.submit()
            self.dispatch("one", "review", "medium", "--send")
            for invalid in (
                dict(reason="routine"),
                dict(handle="native-a"),
                dict(question=" "),
                dict(model="gpt-6.3-astra"),
                dict(effort="bad"),
            ):
                with self.assertRaises(Invalid):
                    self.opinion(**invalid)
            self.assertTrue(self.opinion()["advisory"])
            self.assertEqual(self.read("member", "sol", False)["state"], "retired")
            self.assertEqual(self.read("task", "one")["state"], "reviewing")
            with self.assertRaises(Invalid):
                self.action("review", task="one", name="sol", verdict="pass", evidence="Vote")
            self.action("review", task="one", name="qa", verdict="fix", evidence="Frame zero")
            self.assertEqual(self.read("task", "one")["state"], "rework")
            with self.assertRaises(Invalid):
                self.opinion(name="other", handle="new")

    def test_codex_review_requires_current_successful_neon_reply(self):
        self.codex_work()
        self.start()
        self.submit()
        with self.assertRaisesRegex(Invalid, "Neon review"):
            self.start("one", "qa", "bypass")
        self.rc = 2
        self.assertEqual(self.dispatch("one", "review", "high", "--send")["status"], "quota")
        self.action("resume", name="qa", note="Reconcile")
        with self.assertRaisesRegex(Invalid, "receipt"):
            self.opinion()
        with self.assertRaisesRegex(Invalid, "receipt"):
            self.action("review", task="one", name="qa", verdict="pass", evidence="No reply")

    def test_codex_neon_milestone_gates_use_separate_receipts(self):
        self.codex_work(team=True)
        with self.assertRaises(Invalid):
            self.gate_job()
        self.start()
        self.submit()
        self.dispatch("one", "review", "high", "--send")
        self.action("review", task="one", name="qa", verdict="pass", evidence="Read the report")
        first = self.gate_job()
        self.assertEqual(first["status"], "inspect")
        self.assertNotIn("-Write", self.sent[-1][0])
        with self.assertRaises(Invalid):
            self.gate_job()
        for fake in (dict(kind="challenger"), dict(handle="guess"), dict(name="replacement")):
            with self.assertRaises(Invalid):
                self.accept_gate(first, **fake)
        self.opinion(gate=True, subject=first["as"], reason="critical-uncertainty")
        self.accept_gate(first)
        second = self.gate_job("challenger")
        self.assertNotEqual(first["handle"], second["handle"])
        self.assertIn(
            "counterexamples", (self.root / second["file"]).with_name("request.md").read_text()
        )
        self.accept_gate(second)
        self.assertEqual(self.read("status")["stage"], "checking")
        self.assertEqual(len(self.sent), 3)

    def test_private_gate_and_interrupted_gate_recovery(self):
        self.codex_work(team=True)
        self.complete()
        receipt = self.gate_job()
        self.action("retire", name=receipt["as"], reason="Reconciled incomplete review")
        with self.assertRaises(Invalid):
            self.accept_gate(receipt)
        self.accept_gate(self.gate_job())
        self.action(
            "gate",
            kind="challenger",
            name="local",
            handle="native-check",
            verdict="pass",
            evidence="Private sources reviewed",
            native_reason="private",
        )
        self.assertEqual(len(self.sent), 2)

    def test_failed_and_stale_gate_receipts_cannot_pass(self):
        self.codex_work(team=True)
        self.complete()
        self.rc = 3
        failed = self.gate_job()
        self.assertEqual(failed["status"], "blocked")
        with self.assertRaises(Invalid):
            self.accept_gate(failed)
        self.rc = 0
        old = self.gate_job()
        self.accept_gate(self.gate_job("challenger"), "fix")
        self.plan(task("repair", locks=["output"]))
        self.complete("repair")
        with self.assertRaises(Invalid):
            self.accept_gate(old)
        self.accept_gate(self.gate_job())

    def test_claude_has_no_codex_opinions_or_gate_dispatch(self):
        self.team(providers=["neon"])
        self.begin()
        self.complete()
        with self.assertRaises(Invalid):
            self.gate_job()
        with self.assertRaises(Invalid):
            self.opinion()
        self.launch.assert_not_called()

    def test_codex_manager_model_is_enforced_on_begin_and_handoff(self):
        self.host = "codex"
        self.team()
        params = dict(milestone="one", name="leader", handle="fixture-1")
        with self.assertRaises(Invalid):
            self.action("begin", **params, model="gpt-6.3-astra", effort="low")
        self.action(
            "approve", digest=self.read("status")["digest"], confirmation="Synthetic fixture"
        )
        self.action(
            "roadmap", milestones=[dict(id="one", title="One", covers=["sources", "brief"])]
        )
        for invalid in (
            {},
            {"model": "gpt-6.2-sol", "effort": "high"},
            {"model": "gpt-6.3-astra", "effort": "unknown"},
        ):
            with self.assertRaises(Invalid):
                self.action("begin", **params, **invalid)
        self.assertEqual(self.read("status")["stage"], "planned")
        self.action("begin", **params, model="gpt-6.3-astra", effort="medium")
        self.assertEqual(self.read("member", "leader")["model"], "gpt-6.3-astra")
        new = dict(name="second", handle="fixture-2", summary="Complex handoff")
        with self.assertRaises(Invalid):
            self.action("handoff", **new, model="gpt-6-luna", effort="xhigh")
        self.assertEqual(self.read("member", "leader")["state"], "working")
        self.action("handoff", **new, model="gpt-6.3-astra", effort="xhigh")
        self.assertEqual(
            self.read("status")["last_orchestrator"],
            {"model": "gpt-6.3-astra", "reasoning_effort": "xhigh"},
        )
        self.assertEqual(self.read("member", "leader", False)["state"], "retired")
        self.launch.assert_not_called()

    def test_preview_and_native_do_not_claim_work(self):
        self.plan(task())
        self.assertFalse(self.dispatch("one", "build", "high")["sent"])
        self.assertEqual(self.dispatch("one", "review", "low", "--send")["model"], "haiku")
        self.assertFalse(self.dispatch("one", "plan", "high", "--only", "native", "--send")["sent"])
        self.assertEqual(self.read("task", "one")["state"], "pending")
        self.launch.assert_not_called()

    def test_permission_check_happens_before_reservation(self):
        self.plan(task())
        with patch.object(hybrid, "needs_permission", return_value=True):
            with self.assertRaisesRegex(Invalid, "No job started"):
                self.dispatch("one", "build", "high", "--send")
            self.assertFalse(self.dispatch("one", "creative", "low", "--send")["sent"])
        self.assertFalse(self.read("member", "maker")["handle"])
        self.assertEqual(self.read("task", "one")["state"], "pending")
        self.launch.assert_not_called()

    def test_real_binding_and_read_only_review(self):
        self.plan(dict(task(locks=["out"]), title='Kısa rapor & $(test) "ıİ"'))
        receipt = self.dispatch("one", "research", "high", "--send")
        self.assertEqual(receipt["status"], "inspect")
        self.assertEqual(receipt["account"], "agy3")
        self.assertNotIn(self.value, json.dumps(receipt))
        self.assertEqual(self.read("member", "maker")["model"], "neon/high")
        self.assertEqual(self.read("task", "one")["state"], "working")
        argv, kwargs = self.sent[0]
        self.assertNotIn("-Account", argv)
        self.assertNotIn("-Write", argv)
        self.assertNotIn("$(test)", " ".join(argv))
        self.assertNotIn("shell", kwargs)
        self.assertIn(
            "$(test)", Path(argv[argv.index("-PromptFile") + 1]).read_text(encoding="utf-8")
        )
        with self.assertRaises(Invalid):
            self.dispatch("one", "research", "high", "--send")
        self.action("submit", task="one", name="maker", result="Inspect the output file")
        with self.assertRaises(Invalid):
            self.dispatch("one", "build", "high", "--send", "--write")
        review = self.dispatch("one", "review", "medium", "--send")
        self.assertNotEqual(review["file"], receipt["file"])
        self.assertEqual(review["provider"], "astra")
        self.assertEqual(self.read("task", "one")["state"], "reviewing")
        self.assertNotIn("-Write", self.sent[-1][0])
        self.assertEqual(len(self.sent), 2)
        self.action("review", task="one", name="qa", verdict="pass", evidence="Checked fixture")

    def test_authorized_build_and_fresh_native_review(self):
        (self.root / "file space").mkdir()
        self.plan(task(locks=["file space/output", "desktop"]))
        self.dispatch("one", "build", "medium", "--send", "--write", "--dir", "file space")
        argv, kwargs = self.sent[0]
        self.assertIn("-Write", argv)
        self.assertEqual(kwargs["cwd"], self.root / "file space")
        self.action("submit", task="one", name="maker", result="Inspect the output")
        self.assertEqual(self.dispatch("one", "review", "high", "--send")["provider"], "claude")
        with self.assertRaises(Invalid):
            self.dispatch("one", "review", "high", "--only", "astra", "--send")
        with self.assertRaises(Invalid):
            self.dispatch("one", "desktop", "high", "--send")
        self.assertEqual(len(self.sent), 1)

    def test_no_unlocked_or_read_only_writes(self):
        self.plan(
            task(),
            task("two", "researcher", "other", locks=["doc"]),
            members=[{"name": "researcher", "role": "explorer"}],
        )
        for key, kind in (("one", "desktop"), ("one", "build"), ("two", "build"), ("two", "plan")):
            with self.assertRaises(Invalid):
                self.dispatch(key, kind, "high", "--send", "--write")
        with self.assertRaises(Invalid):
            self.dispatch("one", "desktop", "high", "--send")
        self.launch.assert_not_called()

    def test_invalid_directory_or_host_no_process(self):
        self.plan(task())
        (self.root / ".agents").mkdir()
        for target in ("..", str(self.root), ".swarm", ".agents", "does-not-exist"):
            with self.assertRaises(Invalid):
                self.dispatch("one", "build", "medium", "--send", "--dir", target)
        self.host = "codex"
        with self.assertRaises(Invalid):
            self.dispatch("one", "build", "medium", "--send")
        self.launch.assert_not_called()

    def test_dependency_conflict_and_spawn_failure(self):
        self.plan(
            task(locks=["shared"]),
            task("two", "bob", "q2", locks=["shared/clip"]),
            task("three", "kim", "q3", after=["one"]),
        )
        self.launch.side_effect = OSError("offline fixture")
        with self.assertRaises(OSError):
            self.dispatch("one", "build", "high", "--send")
        self.assertFalse(self.read("member", "maker")["handle"])
        self.assertEqual(self.read("task", "one")["state"], "pending")
        self.launch.side_effect = self.fake_process
        self.dispatch("one", "build", "high", "--send")
        for key in ("two", "three"):
            with self.assertRaises(Invalid):
                self.dispatch(key, "build", "high", "--send")
        self.assertEqual(len(self.sent), 1)

    def test_no_replay_after_failure(self):
        for rc, value, reason in [
            (2, None, "quota"),
            (3, None, "blocked"),
            (0, " ", "blocked"),
            (0, None, "blocked"),
        ]:
            self.run = create(self.root, "Retry", "claude")
            self.plan(task())
            self.value, self.rc = value, rc
            answer = self.dispatch("one", "plan", "high", "--send")
            self.assertEqual(answer["status"], reason)
            self.assertEqual(self.read("member", "maker")["reason"], reason)
            with self.assertRaises(Invalid):
                self.dispatch("one", "plan", "high", "--send")
        self.assertEqual(len(self.sent), 4)

    def test_neon_needs_a_current_receipt(self):
        self.plan(task())
        self.log = b"[neon] account=agy exit=0 answer=old\nno final receipt\n"
        self.assertEqual(self.dispatch("one", "plan", "high", "--send")["status"], "blocked")

    def test_desktop_uses_computer_use_and_human_permission(self):
        for status, code, verified, outcome in (
            ("done", 0, "visible", "inspect"),
            ("done", 0, "", "blocked"),
            ("permission", 20, "", "permission"),
            ("question", 21, "", "question"),
            ("partial", 23, "", "blocked"),
        ):
            self.run = create(self.root, "UI", "claude")
            self.plan(task(locks=["desktop"]))
            self.value, self.rc = json.dumps({"status": status, "verified": verified}), code
            self.assertEqual(self.dispatch("one", "desktop", "low", "--send")["status"], outcome)
            self.assertIn("-ComputerUse", self.sent[-1][0])
            self.assertNotIn("-Resume", self.sent[-1][0])
            self.assertNotIn("-Write", self.sent[-1][0])

    def test_teamwork_both_hosts_need_approved_provider_and_live_manager(self):
        for host in ("claude", "codex"):
            self.host = host
            self.team(providers=["neon"])
            with self.assertRaises(Invalid):
                self.dispatch("one", "plan", "high", "--send")
            self.begin()
            self.assertEqual(self.read("status")["providers"], ["neon"])
            self.assertEqual(self.dispatch("one", "build", "high", "--send")["provider"], host)
            with self.assertRaises(Invalid):
                self.dispatch("one", "build", "high", "--send", "--only", "astra")
            self.action("pause", name="lead", reason="question")
            with self.assertRaises(Invalid):
                self.dispatch("one", "plan", "high", "--send")
            self.action("resume", name="lead", note="Fixture resolved")
            self.assertEqual(self.dispatch("one", "plan", "high", "--send")["provider"], "neon")
        self.assertEqual(len(self.sent), 2)

    def test_no_provider_without_approved_scope(self):
        for mode in ("development", "benchmark", "demo"):
            self.team(integrity=mode)
            self.begin()
            self.assertFalse(self.dispatch("one", "build", "high", "--send")["sent"])
            with self.assertRaises(Invalid):
                self.dispatch("one", "plan", "high", "--send", "--only", "neon")
        for bad in (
            {"providers": "neon"},
            {"providers": ["invalid"]},
            {"providers": ["neon"], "integrity": "demo"},
        ):
            with self.assertRaises(Invalid):
                validate_spec(dict(spec(), **bad))
        self.launch.assert_not_called()

    def test_public_bundles_reference_the_same_dispatcher(self):
        for host in ("claude", "codex"):
            for skill in ("swarm", "teamwork"):
                path = Path(__file__).resolve().parents[1] / "adapters" / host / skill / "SKILL.md"
                text = path.read_text(encoding="utf-8")
                self.assertIn("scripts/hybrid.py", text)
                self.assertIn("H dispatch TASK KIND EFFORT --send", text)
                self.assertIn("references/hybrid.md", text)


if __name__ == "__main__":
    unittest.main()
