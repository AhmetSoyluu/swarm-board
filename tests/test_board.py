"""Real SQLite, concurrency, client separation and scaling. No model calls."""

import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime" / "scripts"))
from swarm_core import Invalid, board, create, db_path, resolve_run, runs
from terminal import View


def task(k="one", owner="maker", reviewer="qa", **kw):
    return dict(
        id=k,
        title="Design " + k,
        owner=owner,
        reviewer=reviewer,
        avoid="Protect the original",
        check="Inspect " + k,
        **kw,
    )


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        self.run = create(self.root, "Renk · 测试", "codex", "session", idle=30, now=0)
        self.action("lead", model="gpt-6.3-astra", effort="low", at=0)

    def action(self, op, at=None, **params):
        with board(self.root, self.run, True, now=at) as h:
            return h.apply([dict(op=op, **params)])[0]

    def read(self, fn, *args, **kwargs):
        with board(self.root, self.run) as h:
            return getattr(h, fn)(*args, **kwargs)

    def plan(self, *items, members=None):
        return self.action(
            "plan", plan={"tasks": list(items or [task()]), "members": members or []}, at=1
        )

    def start(self, k="one", who="maker", handle="native-a"):
        return self.action("start", task=k, name=who, handle=handle)

    def submit(self, k="one", who="maker"):
        return self.action("submit", task=k, name=who, result="Real output pointer " + k)

    def start_verifier(self, k, who, handle):
        # Board-only fixtures are private. Hybrid tests exercise the actual outbound route.
        if self.read("info")["client"] == "codex":
            if not self.read("member", who)["handle"]:
                self.action("bind", name=who, handle=handle, model="gpt-6.3-astra")
            return self.action("start", task=k, name=who, handle=handle, native_reason="private")
        return self.start(k, who, handle)

    def review(self, k="one", who="qa", verdict="pass", handle="native-q"):
        self.start_verifier(k, who, handle)
        return self.action(
            "review", task=k, name=who, verdict=verdict, evidence="Observed result " + k
        )

    def complete(self, k="one", owner="maker"):
        self.start(k, owner)
        self.submit(k, owner)
        self.review(k)


class TestBoard(Base):
    def test_discovery_private_session_and_explicit_handoff(self):
        self.assertEqual(list(runs(self.root)), [])
        self.assertEqual(list(runs(self.root, "unknown")), [])
        self.assertEqual(list(runs(self.root, "session"))[0]["id"], self.run)
        self.assertEqual(resolve_run(self.root, self.run, "other"), self.run)
        create(self.root, "two", "claude", "session")
        with self.assertRaises(Invalid):
            resolve_run(self.root, None, "session")
        self.assertEqual((self.root / ".swarm" / ".gitignore").read_text().strip(), "*")

    def test_unknown_format_and_traversal(self):
        for key in ["../private", "sw-/foo", "", 12, None]:
            with self.assertRaises(Invalid):
                db_path(self.root, key)
        path = self.root / ".swarm" / "sw-0000000011111111.sqlite"
        path.touch()
        with self.assertRaises(Invalid):
            with board(self.root, path.stem):
                pass
        self.assertEqual(len(list(runs(self.root, "session"))), 1)

    def test_no_partial_init(self):
        for invalid in [dict(tasks=[task(after=["ghost"])]), {}, dict(tasks="x")]:
            with self.assertRaises(Invalid):
                create(self.root, "new", plan=invalid)
        self.assertEqual(len(list((self.root / ".swarm").glob("*.sqlite"))), 1)

    def test_bad_identifiers_and_control_characters(self):
        for key in ("x/y", "a b", "", 1, "\n", None, "../"):
            with self.assertRaises(Invalid):
                self.plan(dict(task(), id=key))
        for key in ("coordinator", "user", "monitor", "all", "qa", "@Qa"):
            with self.assertRaises(Invalid):
                self.plan(task(owner=key))
        for msg in ("@all \x1b[2J", "@all \u202esecret"):
            with self.assertRaises(Invalid):
                self.action("post", text=msg)

    def test_dag_and_independent_roles(self):
        self.plan(task("second", "artist", after=["one"]), task())
        self.assertEqual([t["task"] for t in self.read("ready")], ["one"])
        with self.assertRaises(Invalid):
            self.start("second", "artist", "a")
        with self.assertRaises(Invalid):
            self.start("one", "qa", "qa")
        self.complete()
        self.assertIn("Real output", self.read("brief", "second")["after"][0]["result"])
        self.assertEqual(self.read("ready")[0]["task"], "second")
        with self.assertRaises(Invalid):
            self.plan(task("bad", "qa", "maker"))
        with self.assertRaises(Invalid):
            self.plan(task("cycle", after=["loop"]), task("loop", after=["cycle"]))
        self.assertEqual(self.read("status")["tasks"], {"completed": 1, "pending": 1})

    def test_exclusive_resources_include_ancestors_and_review(self):
        self.plan(
            task(locks=["scenes"]),
            task("two", "other", locks=["Scenes\\Intro.PSD"]),
            task("third", "renderer", locks=["SCENES-old"]),
        )
        self.assertEqual([t["task"] for t in self.read("ready")], ["one", "third"])
        self.start()
        self.submit()
        with self.assertRaises(Invalid):
            self.start("two", "other", "b")
        self.review()
        self.start("two", "other", "b")
        with self.assertRaises(Invalid):
            self.plan(task("bad", locks=["../out"]))

    def test_native_identity_never_leaks_or_approves_itself(self):
        self.plan()
        with self.assertRaises(Invalid):
            self.start(handle=None)
        self.start(handle="hidden-handle")
        self.submit()
        with self.assertRaises(Invalid):
            self.start_verifier("one", "qa", "hidden-handle")
        with self.assertRaises(Invalid):
            self.action("review", name="qa", task="one", verdict="pass", evidence="x")
        self.assertNotIn("hidden-handle", json.dumps(self.read("snapshot")))
        self.assertNotIn("session", self.read("status"))

    def test_review_fix_back_to_maker_then_seal(self):
        self.plan()
        self.start()
        self.submit()
        self.review(verdict="fix")
        self.assertEqual(self.read("ready")[0]["state"], "rework")
        self.assertIn("Observed", self.read("brief", "one")["evidence"])
        with self.assertRaises(Invalid):
            self.action("finish", summary="too early")
        self.complete()
        self.assertEqual(self.read("brief", "one")["round"], 2)
        self.action("finish", summary="verified")
        with self.assertRaises(Invalid):
            self.action("post", text="@all after close")
        self.assertEqual(self.read("status")["phase"], "done")

    def test_group_mentions_ack_and_steering(self):
        self.plan(task(), task("two", "mixer"), members=[{"name": "maker", "group": "studio"}])
        with self.assertRaises(Invalid):
            self.plan(task("new", "studio"))
        for name in ("maker", "mixer", "coordinator"):
            self.action("ack", name=name, seq=self.read("last"))
        seq = self.action("post", text="Hello @studio and @studio")["seq"]
        self.assertEqual([e["seq"] for e in self.read("inbox", "maker")["messages"]], [seq])
        self.assertFalse(self.read("inbox", "mixer")["messages"])
        self.action("ack", name="maker", seq=seq)
        self.assertFalse(self.read("inbox", "maker")["messages"])
        self.action("post", text="Please adjust colour", to="@maker", name="user")
        self.assertEqual(self.read("inbox", "coordinator")["messages"][-1]["sender"], "user")
        self.action("post", text="@all next")
        self.assertEqual(len(self.read("inbox", "mixer")["messages"]), 1)
        with self.assertRaises(Invalid):
            self.action("post", text="hello@example.org")
        with self.assertRaises(Invalid):
            self.action("post", text="@missing")
        with self.assertRaises(Invalid):
            self.action("ack", name="maker", seq=10000)

    def test_relay_compact_assignment_and_user_handoff(self):
        self.plan(
            task(),
            task("two", "artist"),
            members=[{"name": "maker", "group": "crew"}, {"name": "artist", "group": "crew"}],
        )
        self.assertEqual(self.read("ready", limit=1, briefs=True)[0]["check"], "Inspect one")
        self.start()
        seq = self.action("post", text="@crew latest", name="user")["seq"]
        self.assertEqual(self.read("routes")[0]["to"], ["maker"])
        self.assertEqual(self.read("routes")[0]["defer"], ["artist"])
        self.action("ack", name="maker", seq=seq)
        self.assertNotIn("to", self.read("routes")[0])
        self.submit()
        self.review()
        self.start("two", "artist", "native-artist")
        self.submit("two", "artist")
        self.review("two")
        with self.assertRaisesRegex(Invalid, "steering"):
            self.action("finish", summary="early")
        self.action("ack", name="coordinator", seq=seq)
        self.action("finish", summary="steering checked")

    def test_backpressure_quota_and_monitor(self):
        self.plan()
        self.start()
        self.action("pause", name="maker", reason="quota", at=2)
        with self.assertRaises(Invalid):
            self.submit()
        with board(self.root, self.run, True, now=31) as h:
            self.assertFalse(h.scan()["alert"])
        with board(self.root, self.run, True, now=33) as h:
            self.assertTrue(h.scan()["alert"])
        with board(self.root, self.run, True, now=5000) as h:
            self.assertFalse(h.scan()["alert"])
        self.assertEqual(self.read("member", "maker")["state"], "paused")
        self.assertEqual(
            self.action("resume", name="maker", note="User confirmed quota reset")["state"],
            "working",
        )
        self.submit()
        self.action("pause", name="qa", reason="permission")
        self.assertEqual(self.read("status")["pending_input"], 1)
        self.assertFalse(self.read("ready"))

    def test_retirement_is_permanent_and_reassignment_keeps_state(self):
        self.plan()
        self.start()
        with self.assertRaises(Invalid):
            self.action("retire", name="maker", reason="lost")
        self.action("retire", name="maker", replace="second", reason="lost")
        with self.assertRaises(Invalid):
            self.action("bind", name="maker", handle="new")
        self.start("one", "second", "second-id")
        self.submit("one", "second")
        self.start_verifier("one", "qa", "first-qa")
        self.action("retire", name="qa", replace="new-qa", reason="lost")
        self.assertEqual(self.read("brief", "one")["result"], "Real output pointer one")
        self.review("one", "new-qa")
        self.assertEqual(self.read("brief", "one")["state"], "completed")

    def test_aggregate_only_measured_usage(self):
        self.assertIsNone(self.read("status")["usage"]["input"])
        self.plan()
        self.start()
        for i in (7, 11):
            self.action("usage", name="maker", input_tokens=i, output_tokens=5)
        with self.assertRaises(Invalid):
            self.action("usage", name="maker", input_tokens=4, output_tokens=5)
        self.assertEqual(
            self.read("status")["usage"], {"reported": 1, "agents": 1, "input": 11, "output": 5}
        )

    def test_atomic_batch_idempotence_and_rollback(self):
        before = self.read("last")
        a = {"op": "post", "text": "@all verified"}
        b = {"op": "start", "name": "x", "task": "missing"}
        with self.assertRaises(Invalid):
            with board(self.root, self.run, True) as h:
                h.apply([a, b], "retry")
        self.assertEqual(self.read("last"), before)
        for _ in range(2):
            with board(self.root, self.run, True) as h:
                self.assertEqual(h.apply([a], "retry")[0]["seq"], before + 1)
        with self.assertRaises(Invalid):
            with board(self.root, self.run, True) as h:
                h.apply([dict(a, text="@all changed")], "retry")
        self.assertEqual(self.read("last"), before + 1)

    def test_concurrent_claim_and_retry(self):
        self.plan()

        def race(i):
            try:
                self.start(handle=f"agent-{i}")
                return True
            except Invalid:
                return False

        def append(i):
            with board(self.root, self.run, True) as h:
                return h.apply([{"op": "post", "text": "@all once"}], "unique")[0]["seq"]

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(race, range(16))), 1)
            self.assertEqual(len(set(pool.map(append, range(16)))), 1)

    def test_terminal_and_incremental_events(self):
        self.plan()
        view = View()
        view.load(self.read("snapshot"))
        self.assertIn("Members", view.frame(116, 20))
        for key in ["g", "j", "p", "D", "\r", "o", "\t", "z", "\x1b", "G"]:
            self.assertTrue(view.key(key))
            self.assertTrue(view.frame(60, 20))
        self.assertFalse(view.key("q"))
        self.assertEqual(len(self.read("events", 1, 1)), 1)

    def test_scale_large_roster_without_model_calls(self):
        # The chosen workload size is a regression fixture, never a product limit.
        count = 12347
        self.plan(*(task("t" + str(n), "worker" + str(n)) for n in range(count)))
        self.assertEqual(self.read("status")["tasks"]["pending"], count)
        self.assertEqual(len(self.read("ready")), count)
        self.assertEqual(len(self.read("ready", 17)), 17)
        self.assertEqual(self.read("status")["usage"]["agents"], 0)

    def test_deep_plan_without_recursion(self):
        self.plan(*(task("d" + str(n), after=["d" + str(n - 1)] if n else []) for n in range(1600)))
        self.assertEqual(len(self.read("ready")), 1)


if __name__ == "__main__":
    unittest.main()
