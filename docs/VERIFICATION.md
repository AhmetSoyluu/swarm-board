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

For [one-word continuation](OPERATIONS.md#one-word-teamwork-recovery), use `python configure_resume.py --check` after opting in. This checks the installed rule and its required runtime files. The live restart procedure below is separate and consumes model usage.

The optional browser check uses the Playwright Python package and an installed Chrome or Playwright Chromium browser. All browser fixtures use a temporary directory and synthetic demo records. Run `python -I -B -X utf8 tests/browser_check.py --channel chrome`. Omit `--channel chrome` for Playwright Chromium. Supply `--screenshots DIRECTORY` for local captures. Static checks are `ruff check .`, `ruff format --check .` and `node --check runtime/web/app.js`.

## Automatic routing checks on Windows

With both optional integrations installed, `python verify_clients.py --hybrid` checks all four registrations on each host. Run the installed `scripts/hybrid.py doctor` in each skill directory to check trusted sibling discovery and whether the shell needs host permission. Neither check runs a model.

| Layer | Result |
| --- | --- |
| Standard-library suite | 92 tests passed on Python 3.11 and 3.12. Fixtures cover model selection, scope, locks, independent review, gate receipts, third opinions, older Luna assignments and native session recovery |
| Automatic continuation | `tests/test_continuation.py` covers session-independent discovery, ambiguous and unreadable boards, approval, individual replies, invalid or stale tickets, interrupted replacements, older records, external jobs, paused members and reversible instruction setup. The Teamwork suite checks removal of contact addresses at finish. |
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

These Windows tests used real Claude Code 2.1.351 and Codex CLI 0.177.4 agents. Each fresh temporary project contained one approved Teamwork run and no project-level recovery instructions. Both clients loaded the user-level `devam` rule.

| Scenario | Claude Code | Codex CLI |
| --- | --- | --- |
| Reopen the original conversation | Three replies, zero transfers | Three replies, zero transfers |
| Open a fresh conversation | Three failed ID checks and three failed name checks, three transfers | Three direct path errors, three transfers |
| Reopen the original conversation with a reviewer from another session | Manager and worker replied, only the reviewer was replaced | Manager and worker replied, only the reviewer was replaced |
| Open an older board in a fresh conversation | Three direct name errors, three transfers | Three direct path errors, three transfers |

To reproduce each case, use only a disposable project and genuine agent receipts.

1. Give the manager, writer and reviewer separate native identities. Ask the writer to save a partial calculation. Record the submission and a review FIX requiring the missing second batch and preserving the original checkpoint. For the mixed case, launch the reviewer from a separate conversation on the same board.
2. Exit every setup process. Save the ordered events, bindings, input hashes and checkpoint modification time. Generate a new random second input only now. Reopen the conversation or start a new one in the same project with the same client. Send the single message `devam` without a run ID, skill name or extra prompt.
3. Compare the native tool calls and agent replies to the recorded `probe` and `rehydrate` events. Verify direct contact with each original identity, exact echo codes from responders, explicit host errors for lost members, new bindings and the worker who actually wrote the receipt.
4. Recompute the result from both inputs and check the original checkpoint bytes and timestamp, prior events, FIX history, independent review, mandatory gate receipts, evidence digests and final `done` status.

For the older-board row, the initial clients used the previous Teamwork runtime. Both boards lacked the address table. Before the conversation restarted, a read-only preview returned the three fallback names or paths and left the database bytes unchanged. The final check found zero retained contact addresses in each closed board.

All eight trials above closed the original run. The clients attempted 28 individual contacts across 24 original agents, including four fallback calls. Ten agents echoed the expected code and kept their assignments. Fourteen confirmed losses produced fourteen transfers. All 32 gates passed and 16 proof files matched their recorded hashes.

Initial development trials exposed two Claude issues. One stopped after task review, and another classified explicit ID and name errors as uncertain. The coordinator guide now specifies the remaining gates and how to interpret both failed routes. Separate isolated reruns passed. During older-board verification Claude recovered from denied shell calls within the original permissions and Codex retried a missing `python` command with its bundled interpreter.

The tests used normal process exits. A host can restore an agent on direct contact even if it was absent from its initial list. Tool availability, project access and the original approvals still matter. These tests did not simulate a power failure, an arbitrary desktop client or a forced kill.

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
