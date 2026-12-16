# Verification

## Reproduce the checks

Run these from the repository root. The unit and integration suite has no Python package dependency.

```sh
python -I -B -X utf8 -m unittest discover -s tests -p "test_*.py"
python -I -B -X utf8 tests/measure.py --tasks 12347 --slots 8
python install.py --check
python verify_clients.py
```

The last two commands check a local installation. They require the corresponding skills and CLIs. Each accepts `--target claude` or `--target codex`. Client verification queries skill registries without submitting a model turn.

The optional browser check uses the Playwright Python package and an installed Chrome or Playwright Chromium browser. All browser fixtures use a temporary directory and synthetic demo records. Run `python -I -B -X utf8 tests/browser_check.py --channel chrome`. Omit `--channel chrome` for Playwright Chromium. Supply `--screenshots DIRECTORY` for local captures. Static checks are `ruff check .`, `ruff format --check .` and `node --check runtime/web/app.js`.

## Initial validation on Windows

| Layer | Observed result |
| --- | --- |
| Standard-library suite | 44 tests passed, including concurrent claims, rollback, session separation, proof replay, approval scope, browser API boundaries and a full two-milestone cycle |
| Client registries | Claude Code and Codex each returned both skill names following installation |
| Browser | Both dashboards passed desktop and mobile interaction checks in headless Chrome. Checked steering, refresh, inert message text, search, timeline, filters, keyboard navigation and the Teamwork request |
| Host-assisted QA | Two native Codex agents tried independent offline scenarios. A third checked their artifacts and reran the defects. A mixed-session routing error and cross-audit proof reuse were reproduced, corrected and independently rechecked |
| Scope of validation | Host registration was tested separately from scripted CLI state transitions. The fixture roles are synthetic. Live Claude model execution, provider quota handling, actual editing applications and large paid model teams were outside the tests |

## What the scale test measures

One local run with 12,347 synthetic assignments returned all 12,347 eligible tasks. With eight available slots, the selected briefs occupied 1,577 UTF-8 bytes. The compact status occupied 422 bytes. The entire serialized snapshot was about 8.4 MB. Timestamps, timings and byte counts vary. These numbers describe local data size and queue capacity only. The test made zero model calls. It establishes no fixed token or cost saving.

For a meaningful comparison, run equivalent work with the same quality criteria and model settings. Record input, output and cached tokens across the coordinator and workers, wall time, retries and acceptance results. Avoid adding a session total to its own subtotals.
