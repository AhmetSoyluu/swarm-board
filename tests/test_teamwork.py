import json
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime" / "scripts"))
from swarm_core import Invalid, board, create
from teamwork import PATHS, RULES, proof, validate_spec
from test_board import ROOT, Base, task


def spec():
    return json.loads((ROOT / "examples" / "scope.json").read_text(encoding="utf-8"))


class TestTeamwork(Base):
    def setUp(self):
        super().setUp()
        self.run = create(self.root, "Study", "claude", "session", scope=spec())
        self.i = 0

    def unique(self):
        self.i += 1
        return "agent-" + str(self.i)

    def approve(self):
        return self.action(
            "approve", digest=self.read("status")["digest"], confirmation="Test fixture approval"
        )

    def start_milestone(self, key="first"):
        n = self.unique()
        return self.action("begin", milestone=key, name=n, handle="native-" + n)

    def setup_stage(self, two=False):
        self.approve()
        plan = [
            {
                "id": "first",
                "title": "First",
                "covers": ["sources"] if two else ["sources", "brief"],
            }
        ]
        if two:
            plan.append({"id": "second", "title": "Second", "covers": ["brief"]})
        self.action("roadmap", milestones=plan)
        self.start_milestone()
        self.plan(task(locks=["evidence.csv"]))
        self.complete()

    def gate(self, kind, verdict="pass", **extra):
        n = self.unique()
        defaults = dict(
            name=n, handle="native-" + n, evidence="Read test evidence", verdict=verdict
        )
        if kind in ("auditor", "success") and verdict == "pass":
            p = self.root / (n + ".log")
            p.write_text(f"Fixture result for {n} - {kind}\n", encoding="utf8")
            defaults.update(covers=["sources", "brief"], attest=["real"], proofs=[p.name])
        defaults.update(extra)
        return self.action("gate", kind=kind, **defaults)

    def cleared(self, **kw):
        self.gate("challenger")
        self.gate("critic")
        self.gate("auditor", **kw)
        return self.action("checkpoint", summary="Test files and independent evidence")

    def test_scope_is_bound_to_revision(self):
        self.assertEqual(self.read("status")["stage"], "draft")
        with self.assertRaises(Invalid):
            self.plan(task(locks=["x"]))
        old = self.read("status")["digest"]
        self.approve()
        self.action("revise", spec=spec())
        self.assertNotEqual(self.read("status")["digest"], old)
        with self.assertRaises(Invalid):
            self.action("approve", digest=old, confirmation="old")
        with self.assertRaises(Invalid):
            self.action("approve", digest=self.read("status")["digest"], confirmation=" ")
        self.action("post", name="user", text="@coordinator approved")
        self.assertEqual(self.read("status")["stage"], "draft")
        self.approve()
        with self.assertRaises(Invalid):
            self.plan()

    def test_scope_requirements_and_integrity(self):
        for s in (
            dict(spec(), requirements=[]),
            dict(spec(), integrity="unknown"),
            dict(spec(), path="fiction"),
            dict(spec(), requirements=[{"id": "x"}]),
        ):
            with self.assertRaises(Invalid):
                validate_spec(s)
        for path in PATHS:
            self.assertEqual(validate_spec(dict(spec(), path=path))["path"], path)

    def test_workspace_copy_cannot_inherit_approval(self):
        self.approve()
        other = self.root / "copy"
        shutil.copytree(self.root / ".swarm", other / ".swarm")
        with self.assertRaisesRegex(Invalid, "workspace"):
            with board(other, self.run, True) as h:
                h.apply([{"op": "post", "text": "@all migrated"}])

    def test_roadmap_and_fresh_handoff(self):
        self.approve()
        with self.assertRaises(Invalid):
            self.action("roadmap", milestones=[{"id": "x", "title": "Part", "covers": ["sources"]}])
        self.action(
            "roadmap", milestones=[{"id": "x", "title": "Part", "covers": ["sources", "brief"]}]
        )
        self.start_milestone("x")
        with self.assertRaises(Invalid):
            self.action("revise", spec=spec())
        with self.assertRaises(Invalid):
            self.action("handoff", name="a", handle="native-agent-1", summary="stale")
        self.action("handoff", name="b", handle="new", summary="context recovered")
        self.assertEqual(self.read("member", "agent-1", False)["state"], "retired")

    def test_writer_ownership_and_explorer(self):
        self.approve()
        self.action(
            "roadmap", milestones=[{"id": "x", "title": "Part", "covers": ["sources", "brief"]}]
        )
        self.start_milestone("x")
        with self.assertRaises(Invalid):
            self.plan()
        self.plan(members=[{"name": "maker", "role": "explorer"}])
        with self.assertRaises(Invalid):
            self.gate("critic")

    def test_full_two_milestone_flow(self):
        self.setup_stage(two=True)
        with self.assertRaises(Invalid):
            self.action("finish", summary="early")
        self.assertEqual(self.cleared(covers=["sources"])["stage"], "handoff")
        with self.assertRaises(Invalid):
            self.action("begin", milestone="second", name="copy", handle="native-agent-1")
        self.start_milestone("second")
        with self.assertRaises(Invalid):
            self.gate("critic")
        self.plan(task("next", after=["one"], locks=["brief.pdf"]))
        self.complete("next")
        self.assertEqual(self.cleared(covers=["brief"])["stage"], "final")
        with self.assertRaises(Invalid):
            self.gate("success", covers=["brief"])
        self.gate("success")
        self.action("finish", summary="Verified")
        self.assertEqual(self.read("status")["stage"], "done")

    def test_finish_forgets_route_addresses_but_preserves_identity_history(self):
        self.setup_stage()
        self.plan(task("more", owner="second", reviewer="qa2", locks=["more.txt"]))
        self.start("more", "second", "a123456789abc")
        self.submit("more", "second")
        self.review("more", "qa2", handle="a987654321abc")
        self.cleared()
        self.gate("success")
        with board(self.root, self.run) as h:
            self.assertEqual(h.one("SELECT count(*) FROM native_routes")[0], 2)
            identity = h.member("second")["handle"]
        self.action("finish", summary="Verified")
        with board(self.root, self.run) as h:
            self.assertFalse(h.one("SELECT 1 FROM native_routes"))
            self.assertEqual(h.member("second", False)["handle"], identity)
            self.assertEqual(h.task("more")["state"], "completed")

    def test_proof_replay_is_rejected_under_any_filename(self):
        self.setup_stage()
        self.cleared()
        approved = "agent-" + str(self.i) + ".log"
        (self.root / "copy.log").write_bytes((self.root / approved).read_bytes())
        for name in (approved, "copy.log"):
            with self.assertRaisesRegex(Invalid, "fresh proof"):
                self.gate("success", proofs=[name])
        self.gate("success")

    def test_independent_gates_and_proof_integrity(self):
        self.setup_stage()
        with self.assertRaises(Invalid):
            self.gate("critic", handle="native-a")
        with self.assertRaises(Invalid):
            self.gate("auditor")
        self.gate("critic")
        with self.assertRaises(Invalid):
            self.plan(task("late", locks=["x"]))
        with self.assertRaises(Invalid):
            self.gate("critic")
        self.gate("challenger")
        for params in (
            {"proofs": []},
            {"attest": []},
            {"covers": ["sources"]},
            {"proofs": ["../file"]},
        ):
            with self.assertRaises(Invalid):
                self.gate("auditor", **params)
        self.gate("auditor")
        (self.root / ("agent-" + str(self.i) + ".log")).write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(Invalid, "changed"):
            self.action("checkpoint", summary="cannot accept altered logs")

    def test_on_failure_require_new_repair_and_all_fresh_reviews(self):
        self.setup_stage()
        self.gate("critic")
        self.gate("challenger", "fix")
        self.assertEqual(self.read("status")["gates"], [])
        with self.assertRaises(Invalid):
            self.gate("critic")
        self.plan(task("repair", locks=["evidence.csv"]))
        self.complete("repair")
        self.cleared()
        self.gate("success", "fix")
        self.assertEqual(self.read("status")["stage"], "handoff")
        self.start_milestone()
        with self.assertRaises(Invalid):
            self.gate("critic")
        self.plan(task("repair-more", locks=["evidence.csv"]))
        self.complete("repair-more")
        self.cleared()
        self.gate("success")
        self.action("finish", summary="repaired and verified")

    def test_stricter_profiles_enforce_rule_set(self):
        self.action("revise", spec=dict(spec(), integrity="benchmark"))
        self.setup_stage()
        self.gate("challenger")
        self.gate("critic")
        with self.assertRaises(Invalid):
            self.gate("auditor", attest=list(RULES["demo"]))
        self.gate("auditor", attest=list(RULES["benchmark"]))
        self.assertEqual(self.read("status")["stage"], "cleared")

    def test_iterative_path_requires_a_focused_milestone(self):
        self.action("revise", spec=dict(spec(), path="iterative"))
        self.approve()
        with self.assertRaises(Invalid):
            self.action(
                "roadmap",
                milestones=[
                    {"id": "first", "title": "A", "covers": ["sources"]},
                    {"id": "second", "title": "B", "covers": ["brief"]},
                ],
            )

    def test_artifacts_scratch_and_file_boundaries(self):
        self.setup_stage()
        with board(self.root, self.run) as h:
            folder = h.team.export()
            self.assertIn(
                h.team.status()["digest"], (folder / "REQUEST.md").read_text(encoding="utf8")
            )
            self.assertIn("evidence.csv", (folder / "PLAN.md").read_text(encoding="utf8"))
            self.assertIn("Observed", (folder / "PROGRESS.md").read_text(encoding="utf8"))
            self.assertNotEqual(h.team.scratch("maker"), h.team.scratch("qa"))
            with self.assertRaises(Invalid):
                h.team.scratch("../bad")
        (self.root / ".env").write_text("fixture", encoding="utf8")
        (self.root / "empty").touch()
        for path in (".env", "../x.txt", "empty", "./", str(self.root / ".env")):
            with self.assertRaises(Invalid):
                proof(self.root, path)


if __name__ == "__main__":
    unittest.main()
