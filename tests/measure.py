"""Reproducible local queue and payload measurements. No model calls or token estimates."""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime" / "scripts"))
from swarm_core import board, create, dump


def size(data):
    return len(dump(data).encode("utf-8"))


def measure(count, capacity):
    with tempfile.TemporaryDirectory() as temp:
        begin = time.perf_counter()
        run = create(temp, "Synthetic coverage", "demo")
        with board(temp, run, True) as h:
            items = [
                {
                    "id": f"s{i}",
                    "title": f"Inspect scene {i}",
                    "owner": f"artist{i}",
                    "reviewer": "verify",
                    "avoid": "Keep originals",
                    "check": "Check alpha and dimensions",
                    "locks": [f"renders/scene-{i}.png"],
                }
                for i in range(count)
            ]
            h.plan({"tasks": items})
        planned = time.perf_counter()
        with board(temp, run) as h:
            wave = h.ready(limit=capacity, briefs=True)
            ready = time.perf_counter()
            summary = h.status()
            all_ready = len(h.ready())
            snapshot = h.snapshot()
        assert all_ready == count and len(wave) == min(count, capacity)
        return {
            "tasks": count,
            "ready": all_ready,
            "selected": len(wave),
            "model_calls": 0,
            "plan_ms": round((planned - begin) * 1000, 2),
            "selected_ms": round((ready - planned) * 1000, 2),
            "summary_bytes": size(summary),
            "selected_briefs_bytes": size(wave),
            "full_snapshot_bytes": size(snapshot),
        }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", type=int, required=True)
    ap.add_argument("--slots", type=int, required=True)
    opts = ap.parse_args()
    if min(opts.tasks, opts.slots) < 1:
        ap.error("Use positive counts")
    print(json.dumps(measure(opts.tasks, opts.slots), indent=2))
