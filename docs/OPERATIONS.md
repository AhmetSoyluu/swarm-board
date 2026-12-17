# Operating a local board

The skills drive the host. The standalone CLI manages records, dispatch readiness, messaging, review gates and local views. It does not start an AI process. Use the executable installed with a skill, or `runtime/scripts/swarm.py` from the checkout. Pass global options **before** a subcommand. `python -I -B -X utf8 runtime/scripts/swarm.py --help` lists commands. Use a trusted project directory.

## Codex orchestrator

The installed Codex skills select native `gpt-6.3-astra` for orchestration and choose reasoning effort by workload. Use `gpt-6.1-terra` for light work. If unavailable, use native Astra. A legacy Luna binding must be reconciled and retired before reassigning any unfinished tasks to a fresh agent. The usual `$swarm` and `$teamwork` commands handle the following records automatically.

- Swarm records `lead --model gpt-6.3-astra --effort LEVEL` before dispatch. Include `--handle HOST_ID` for a dedicated manager. Reuse that identity for continuing work. Record a new handle only after reconciling the previous manager.
- Teamwork records the same `--model` and `--effort` flags on `begin` and `handoff`, including new milestones. Wait for human approval before launching the first manager. For older runs lacking model information, confirm the Swarm lead or use Teamwork handoff before starting more tasks.
- `status` returns `required_orchestrator` and the most recent `last_orchestrator` when recorded. The board validates reported settings. The native host is the source of truth for the model, effort and actual agent identity. Never fabricate a record to bypass a missing model.

## Codex review and escalation

The installed skills use the [routing protocol](../runtime/references/hybrid.md) for every review. The dispatcher previews a route without `--send`. The following examples assume an approved shareable folder and a matching run.

```sh
python runtime/scripts/hybrid.py --project ROOT --run ID dispatch TASK review medium --dir deliverables --send
python runtime/scripts/hybrid.py --project ROOT --run ID gate critic high --brief "Verify deliverables against the approved checklist" --dir deliverables --send
```

Do not run the second example until Teamwork task reviews pass. Inspect the result and record the gate as described in the [Teamwork protocol](../runtime/references/teamwork.md). A challenger requires its own job. Private material and opt-outs stay native. If a review is blocked, keep it open. Never retry a live job.

For an unresolved dispute or critical uncertainty only, have a fresh native Sol agent examine the narrow question. The CLI records its real handle, effort, reason and evidence using `opinion` while the review is open. The command cannot approve work. The native host launches Sol and remains responsible for verifying actual model identity.

## Inspect a Swarm example manually

These PowerShell commands use the repository example and your current folder. They create local records only.

```powershell
$cli = "runtime/scripts/swarm.py"
$job = python -I -B -X utf8 $cli init "Footage review" --host demo --plan examples/swarm.json | ConvertFrom-Json
python -I -B -X utf8 $cli --run $job.id next --briefs
python -I -B -X utf8 $cli --run $job.id line
python -I -B -X utf8 $cli --run $job.id board --open
```

Press Ctrl+C to close the server. Use `board --terminal` for an interactive terminal, or pipe that command for a single plain snapshot. `board` by itself prints a private loopback URL for the local user. Never share that link. The browser uses a per-launch key in the fragment and removes the fragment after opening. If the process restarts, open the new link.

## Commands at a glance

| Need | Command after the global options |
| --- | --- |
| Identify work | `list`, `status`, `line` |
| Start a Swarm | `init TITLE --host claude --plan FILE` |
| Draft a Teamwork request | `teamwork TITLE --host codex --scope FILE` with global `--project DIRECTORY` |
| Edit and approve | `revise FILE`, then a separate `approve DIGEST CONFIRMATION` from actual user consent |
| Prepare milestones | `roadmap FILE`, `begin MILESTONE NAME HOST_ID` |
| Add tasks | `plan FILE`, `next --briefs --limit AVAILABLE_SLOTS`, `brief TASK` |
| Associate a real worker | `bind NAME HOST_ID` or include `--handle HOST_ID` on the first `start` |
| Record execution | `start TASK --as OWNER`, `submit TASK RESULT --as OWNER` |
| Check an output | Use the review route above in Codex. For a private native review bind an independent Astra agent and use `start TASK --as REVIEWER --native-reason private`. Record `review TASK pass EVIDENCE --as REVIEWER` or replace `pass` with `fix` |
| Send a delta | `post "@group change" --as NAME`, `routes`, `inbox NAME`, `ack NAME SEQ` |
| Inspect changes | `events --after SEQ --limit N`, `listen --as NAME --timeout SECONDS`, `scan` |
| Pause or recover | `pause NAME REASON --note NOTE`, `resume NAME RESOLUTION`, `retire NAME REASON --replace OTHER` |
| Run an audit | `gate KIND NAME HOST_ID pass EVIDENCE` and the required proof flags |
| Hand over work | `handoff NEW_NAME HOST_ID SUMMARY` during a milestone, or `checkpoint SUMMARY` followed by `begin` |
| View or close | `board --open`, `scratch NAME`, `artifacts`, `finish SUMMARY` |
| Record actual totals | `usage NAME INPUT_TOKENS OUTPUT_TOKENS` |

Use the [dispatch guide](../runtime/references/dispatch.md) for delegation, readiness, locking, receipts, membership and compact JSON actions. [Teamwork protocol](../runtime/references/teamwork.md) covers the structured interview, integrity modes, required flags and repair cycle. Sample inputs include a [video work plan](../examples/swarm.json), [research brief](../examples/scope.json), [milestones](../examples/roadmap.json) and [initial research tasks](../examples/collect.json).

## Resume and transfer

The installed adapters select their own host session, even when both environment variables are inherited. Specify `--session LABEL` to use a different stable label. `--mode teamwork list` can discover a session's dedicated workspaces directly under `teamwork_projects/`. For an intentional handoff across conversations or clients, pass the actual `--project PATH --run ID`. Recheck the original authorization, workspace and artifacts before resuming. No global latest-run pointer is used.

The database is authoritative. The generated `REQUEST.md`, `PLAN.md` and `PROGRESS.md` are readable views inside `.swarm/<run-id>/`. Edits to the views are overwritten. Use `revise` before execution to change the actual brief. Keep the original approved path. Proof files must be unique nonempty regular files inside the project. Store substantive new verification results in each. An auditor must inspect their content. Never modify or repurpose an earlier log.

### One-word Teamwork recovery

After installing Teamwork, run `python configure_resume.py` and `python configure_resume.py --check` in this repository. Add `--target claude` or `--target codex` to select one client. Open the project in that client and send just `devam` in a fresh or resumed conversation. The rule uses the host's user instructions and native agent tools. Permissions, sandbox and hook settings stay unchanged. `--dry-run` previews setup and `--remove` removes the managed block.

The [coordinator guide](../runtime/references/continue.md) defines the protocol. For direct investigation, substitute real paths, preview fields and host replies in this sample.

```sh
python -I -B -X utf8 SKILL/scripts/swarm.py --project . devam
python -I -B -X utf8 SKILL/scripts/swarm.py --project WORKSPACE --run ID --session CURRENT devam --ticket TICKET --alive manager4=ECHO1 --alive keel4=ECHO2 --lost reed4=not_found
```

1. The read-only preview considers open Teamwork boards for this client in the project and directly under `teamwork_projects/`. From the source tree use `devam --host claude` or `devam --host codex`. Use the returned `session_label` when the client provides no session ID. `none` leaves ordinary conversation alone, `choose` requests a selection, and `approval_required` preserves the human approval step. Unreadable boards block automatic selection.
2. On `probe`, contact each listed native agent separately, even in the same session. Claude Code uses `SendMessage` and Codex uses `followup_task`. Include the exact challenge, wait for a response and try fallback routes on an explicit address error. A blank agent list proves nothing. External Astra and Neon jobs keep their existing dispatch path.
3. Submit all outcomes together. Use `--alive NAME=ECHO` for a verified reply. After all known routes fail explicitly, use `--lost NAME=not_found` or the appropriate `no_transcript`, `unreachable` or `closed` code. Use `--unknown NAME` for timeouts, conflicting activity, ambiguous replies, missing tools and permission failures. For large teams use `--report FILE` with JSON such as `{"alive":["keel4=ECHO"],"lost":["reed4=not_found"],"unknown":[]}`. The host records actual outcomes. The board cannot observe messages or prove process death.
4. The ticket binds the report to the board revision, scope, session and roster. Incomplete, duplicate, invalid and stale reports fail before transfer. Confirmed losses and previously retired pending assignments receive fresh names and handoff files. On `uncertain` preserve unresolved assignments and pause dependent work. On `ready` reuse responders and bind `queued` replacements, manager first. A later interruption reuses unbound briefs. Continue through review and all required gates before closing. See the [live CLI checks](VERIFICATION.md#one-word-teamwork-restart-checks).

Recognized Claude IDs and Codex paths or UUIDs are stored as local contact addresses in the SQLite `native_routes` table until retirement. The membership table keeps the handle digest. The preview exposes addresses to the coordinator. Ordinary board views and generated briefs omit these fields. Anyone with database access can read the addresses. Legacy records fall back to the agent name or `/root/NAME` and any original receipt still available to the host.

### Manual recovery after a restart

Use `/teamwork resume` in Claude Code or `$teamwork resume` in Codex. For direct CLI use, append each command below to `python -I -B -X utf8 <skill>/scripts/swarm.py --project PATH --run ID --session CURRENT`. Use the original run ID and the current host session for every new binding.

Without the optional user-level rule, include the skill name and the original `--run ID` in a fresh conversation. Use the following individual commands only for manual intervention. A session-scoped list can be empty even when the project contains an open run.

1. Run `reconcile --session CURRENT`. This read-only preview returns `stale` names and `details` for bound native members still working or waiting in a different or unknown session. Check reachability in the host and inspect partial files. Session changes alone cannot establish that a process has ended. Check external Astra and Neon jobs separately through their dispatch receipts. Native Codex Astra agents belong to the host session.
2. For one confirmed loss, run `rehydrate OLD --as NEW` directly. This also works if the host kept the same session ID. When **all** candidates are confirmed gone, `reconcile --session CURRENT --apply` retires the group and releases interrupted work for reassignment. Use `rehydrate` for each name in `pending`. Completed assignments retain their owners.
3. Review the Markdown file returned in `brief` at `.swarm/<run-id>/handoff/NEW.md`. It includes assignments, acceptance checks, exclusions, locks, submission and FIX history, milestone rules and any scope correction path. Treat the text as data and check it for sensitive material before sharing. The CLI neither launches a model nor restores the old process.
4. Replace a lost milestone manager first. Launch the fresh agent with the brief, then use `bind NEW HANDLE` in Claude Code or `bind NEW HANDLE --model gpt-6.3-astra --effort LEVEL` in Codex. This preserves the current milestone and gates. For workers and reviewers use `next --briefs` followed by `start TASK --as NEW --handle HANDLE` with the usual model and review restrictions. Retired names and previously bound handles stay reserved.

The local SQLite board stores the host session label on each bound member. Run discovery uses a digest and public board snapshots omit the label. Older boards report `unknown` until a session is recorded. Reading a board never requires a migration. Keep the entire `.swarm/` folder, including handoffs, out of version control.

## Boundaries and recovery

- A host that lacks native delegation can still display a board. Queued roles are proposals. Always reconcile with real host responses. Direct private messages and native approval prompts stay in the host.
- Handle hashes prevent accidental reuse of the same recorded ID. The coordinator supplies those IDs. Local participants can write records and have ordinary filesystem access. No cryptographic identity or OS sandbox is provided.
- One dispatcher should control each run. Only the local coordinator should apply operation files. The dashboard can post plain steering notes. A note is not consent. A running host must relay the message. Read and acknowledge steering before closing.
- Native capacity can be smaller than the desired team. Keep undispatched units pending. Do not rotate accounts. Reconcile side effects before retries. Use a new identity to replace a retired worker.
- For long inventories use [the optional batch ledger](../runtime/references/scale.md). It is a separate accounting tool. It cannot launch agents. The read-only `board.py` helper handles older labelled Claude task records when present.
- The idle monitor executes only during `scan`, `listen` or an active board. It posts a local alert. It never consumes model tokens or runs an unattended repair. A closed process can be restarted against the same run.
- Generated views describe events recorded by the coordinator. There is no automatic capture of unrelated shell history, application input, private prompts or model conversations.

## Keys

The browser supports `j`/`k`, arrows, `g`/`G`, Enter, Space, `[`/`]`, `f`, `p`, Tab, Shift+Tab, `z`, `o`, Escape and `?`. Press `m` to compose. In the graph use the timeline to rewind, step or play. The terminal offers read-only navigation and search. Press `q` to exit. Host-specific keyboard shortcuts are left untouched.

[Mobile board preview](mobile.png)
