"""Read-only Claude snapshot and bulk ledger compatibility with the previous skill."""

import json
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1] / "runtime" / "scripts"
sys.path.insert(0, str(RUNTIME))
from board import snapshot


class Compatibility(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def ledger(self, *args, ok=True):
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                str(RUNTIME / "queue_items.py"),
                str(self.root / "items.swarm.sqlite"),
                *map(str, args),
            ],
            capture_output=True,
            encoding="utf8",
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0 if ok else 2, proc.stderr)
        return json.loads(proc.stdout) if ok else proc.stderr

    def test_bulk_preserves_input_and_verified_receipts(self):
        data = self.root / "input.jsonl"
        data.write_text('{"id":"a"}\n{"id":"b"}\n', encoding="utf8")
        self.assertEqual(self.ledger("add", data)["total"], 2)
        self.ledger("add", data, ok=False)
        self.assertEqual(self.ledger("take", "first", 2, self.root / "part.jsonl")["assigned"], 2)
        outcomes = self.root / "results.jsonl"
        outcomes.write_text(
            '{"id":"a","state":"done","agent":"fixture","evidence":"shown"}\n'
            '{"id":"b","state":"blocked","evidence":"needs permission"}\n',
            encoding="utf8",
        )
        self.assertEqual(self.ledger("record", "first", outcomes)["blocked"], 1)
        self.ledger("record", "first", outcomes, ok=False)
        outcomes.write_text('{"id":"b"}\n', encoding="utf8")
        self.assertEqual(self.ledger("retry", "first", outcomes)["pending"], 1)
        report = self.ledger("status", "--export", self.root / "audit.jsonl")
        self.assertEqual(report["done"], 1)
        self.assertEqual(report["distinct_reported_agents"], 1)
        self.assertEqual(data.read_text().count("\n"), 2)

    def test_native_task_view_scopes_records_by_session(self):
        key = str(uuid.uuid4())
        team = "session-" + key[:8]
        config = self.root / "teams" / team / "config.json"
        config.parent.mkdir(parents=True)
        config.write_text(
            json.dumps({"leadSessionId": key, "members": [{"name": "iris"}]}), encoding="utf8"
        )
        folder = self.root / "tasks" / team
        folder.mkdir(parents=True)
        item = folder / "1.json"
        item.write_text(
            json.dumps(
                {
                    "id": "1",
                    "subject": "[sw-film] Check timeline",
                    "status": "pending",
                    "owner": "iris",
                    "blockedBy": ["4"],
                }
            ),
            encoding="utf8",
        )
        before = item.read_bytes()
        report = snapshot(self.root, key, True)
        self.assertIn("sw-film", report)
        self.assertIn("iris", report)
        self.assertEqual(before, item.read_bytes())
        config.write_text(json.dumps({"leadSessionId": str(uuid.uuid4())}), encoding="utf8")
        self.assertNotIn("sw-film", snapshot(self.root, key, True))


if __name__ == "__main__":
    unittest.main()
