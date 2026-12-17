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

## Automatic routing checks on Windows

With both optional integrations installed, `python verify_clients.py --hybrid` checks all four registrations on each host. Run the installed `scripts/hybrid.py doctor` in each skill directory to check trusted sibling discovery and whether the shell needs host permission. Neither check runs a model.

| Layer | Result |
| --- | --- |
| Standard-library suite | 80 tests passed on Python 3.11 and 3.12. Fixtures cover model selection, scope, locks, independent review, gate receipts, third opinions, older Luna assignments and native session recovery |
| Handoff text | The worker handoff preserved `259 (77+67+36+79)` in the submission and FIX notes while masking local and international phone numbers. Live handoffs on both hosts preserved the original arithmetic. |
| Session recovery | `tests/test_recovery.py` covers read-only previews, wrapper exclusions, older boards, competing replacements, FIX history and manager and reviewer transfers. Separate temporary installations of both hosts passed 14 offline scenarios with synthetic agent identities. These checks simulate a restart without closing a live host or invoking a provider |
| Registries | Both hosts reported Swarm, Teamwork, codex-astra and neon-agy. The two optional skills are installed separately |
| Claude Code Swarm | A live production-planning and software example chose Neon and Astra without naming either. Two independent Haiku agents checked the results |
| Codex Swarm | In a live run Astra produced two frame ranges at 24 fps. Neon independently recomputed the durations, total and boundary. The board closed after inspection without a Sol call |
| Codex light worker | A live native-only Swarm run sorted three numbered clips and preserved leading zeros. The session records and board showed a low-effort Terra worker, an Astra manager and a separate Astra verifier. The board closed with the correct result |
| Teamwork | Both hosts created real scope records and stopped before approval. Synthetic projects checked Astra startup and handoff, fresh Neon critic and challenger jobs, separate evidence audits, stale receipts and repair cycles |
| Codex third opinions | Isolated tests on both installed skills recorded a Sol opinion only during review. Advice could neither issue a verdict nor close a task. These cases used simulated disagreement and agent identities |
| Codex integration | Windows fixtures exercised 16 dispatches with stub providers across both installed skills. Both routed five light task categories to Terra, rejected Luna, sent Terra output to Neon for review and retained Astra for decisions and desktop work |
| Neon account handling | 37 simulated scenarios passed against an identical copy of the separately installed Neon wrapper. The tests included five-hour and weekly quota exhaustion, staying on the current profile, and stopping on login, network or ambiguous quota errors. No live quota was exhausted for testing |
| Provider boundaries | Desktop connection checks found the local tools without controlling an app. Isolated Windows fixtures checked all 12 combinations of two hosts, two skills and three routes (research, implementation and desktop) |

The live examples used different tasks. They establish successful routing, with no conclusion about token savings or price. The initial Codex runs exposed a restricted Python path and a provider login environment that needed normal host approval. Windows instructions now prefer the host runtime, and the dispatcher checks for a restricted environment before taking an external assignment.

## One-word Teamwork restart checks

These Windows CLI trials used Claude Code 2.1.351 and Codex CLI 0.177.4. Each project had one approved run, a native manager, a worker and a reviewer. The worker submitted a partial receipt and the reviewer requested the missing second batch. The first CLI exited normally before the second input was generated. A new process received only `devam` in the same project. The client logs confirmed the five-character message.

| Client | Reopened conversation | Fresh conversation |
| --- | --- | --- |
| Codex | The original agents responded. The worker finished the receipt and all four gates passed. | The host transferred all three roles, verified the new receipt and closed the original run. |
| Claude Code | The original worker and reviewer completed the task. A compound shell command hit the test's `dontAsk` restriction during verification. The run stayed open after a second `devam`. | The first attempt stopped without a submission. A separate retry with more local read permissions produced a correct receipt through new agents but left the board unchanged. |

In a separate Claude Code control, `/teamwork devam` listed no runs in the new session. With `/teamwork devam --run <id>` the host checked the three original agents, transferred their work and verified the existing receipt. The original run closed after all four gates passed. The initial checkpoint bytes and timestamps survived every trial.

The fresh Codex conversation checked the agent list but did not contact each old agent before transferring the work. The test harness had verified that the old CLI had exited. In the reopened Codex conversation, the initial list showed only the parent, yet all three original agents responded to direct follow-ups. Check known handles before retiring agents.

These observations apply to the tested conversations. To reproduce the distinction, check the assigned writer, task verdict, gate records and final board status separately. An output file can exist while its task is still open. The tests used normal CLI exits and did not simulate power loss or a forced kill.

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
