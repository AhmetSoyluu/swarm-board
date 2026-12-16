# Large jobs

Preserve every required unit. Use the natural unit of verification, such as an asset, claim or scene. When distinct agents are explicitly requested, also retain their actual launch identifiers. A job count, role title or batch label does not prove an agent was launched.

## Choose the cheapest correct execution

- Inventory once with local tools. Deduplicate equivalent inputs without dropping original IDs. Keep common constraints short and stable. Put only the variable item data after the shared prefix. Let workers read their own ranges. Return IDs, changes, evidence pointers and exceptions. Avoid logging full files to the conversation.
- If a deterministic transformation solves a whole set, have a specialist design it and use it in bulk. Spend model calls on interpretation, difficult cases and validation. Reuse prior outputs only where inputs and constraints still match. Prefer targeted review of disagreements over full duplicate runs.
- For regular fan-out, use a native dynamic Workflow when available and authorized. Read the installed workflow-authoring guidance for the actual API. Fit each run to the current runtime's supported call and item limits, leaving room for checks. Reduce results in the script. Preserve pending units for later runs, subject to budget and approvals. Do not bypass service or account limits.
- For irregular work, keep durable specialists on related units, hand off dependencies as they resolve, and release idle resources. When capacity is low, queue work rather than discard it. Stop adding workers when they would only duplicate effort. Respect explicitly requested separate workers. Distinguish requested, launched, finished and still needed.
- Track total usage across coordinator and workers when exposed. Compare actual input, output and cache usage per verified deliverable, elapsed time, reruns and quality. Don't add a session total to its own subtotals. Lower cost and fewer tokens are separate claims.

## Optional work ledger

Prefer existing project tooling or native tasks. If a large list would otherwise flood the conversation or risk losing progress, the lead can use the local helper below in a private scratch directory. It accounts for work, not launches. Use actual Agent or Workflow calls for delegation. Keep credentials and raw content out of the ledger. If files are disallowed, use native task state only.

Find `scripts/queue_items.py` beside the skill's references directory. Invoke with `python -I -B -X utf8 "<helper>" "<job>.swarm.sqlite" <operation>`. Supply a fresh path per job. All data files are UTF-8 JSON Lines. Use a single lead to write the ledger.

- `add inputs.jsonl` adds unique string IDs and short references, for example `{"id":"intro","ref":"edits/intro.edl"}`. Append additional independent work the same way. Only enqueue ready units, or track dependencies in native tasks before dispatch.
- `take <batch> <count> assigned.jsonl` reserves the next group. Choose count from available slots, cost and context, never as a total limit. Use fresh batch and file names. Give each assignee only its part. Keep other items pending.
- `record <batch> results.jsonl` accepts partial or complete receipts for assigned IDs. Each has `id`, `state` (`done` or `blocked`), `evidence` (verified output pointer or reason), and optional `agent` (real worker ID). Use a local transform to build receipts from worker outputs. Accept completion only after verification.
- `status` returns aggregate counts. `status --export audit.jsonl` writes an item-level index to a new file. On resume reconcile assigned IDs with real workers and side effects first. Mark unresolved lost work blocked with an explanation.
- `retry <batch> cleared.jsonl` returns selected blocked IDs to pending only after the cause is resolved and retry is safe. Each line contains `id`. Use a fresh batch for reassignment.

Repeat while useful work is ready. Reconcile every ID with the original inventory at delivery. Report unresolved work explicitly. Keep the user's main request and outputs recoverable without the helper.
