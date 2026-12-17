# Swarm Board

**Two explicit skills for Claude Code and OpenAI Codex.** Launch parallel work with Swarm. For longer projects, use Teamwork to agree on a brief, run milestones and verify the outcome. Both share a local work log, a terminal view and a browser dashboard.

[**Türkçe kurulum ve kullanım**](README.tr.md) · [Dispatch guide](runtime/references/dispatch.md) · [Teamwork protocol](runtime/references/teamwork.md) · [Verification](docs/VERIFICATION.md)

![Swarm board with a documentary production team and an independent review](docs/swarm.png)

## Choose a command

| Goal | Claude Code | Codex |
| --- | --- | --- |
| Start immediately | `/swarm <goal>` | `$swarm <goal>` |
| Scope a project before execution | `/teamwork <goal>` | `$teamwork <goal>` |
| Show the local board | `/swarm board` | `$swarm board` |
| Resume a milestone | `/teamwork resume` | `$teamwork resume` |

Both skills also understand `status`, `board`, `resume` and the Turkish controls `durum`, `pano`, `devam`. Type these in the **host conversation**. In a shell, a dollar-prefixed word can expand as a variable.

**One-word recovery for Teamwork.** Enable the optional rule below. Open the original project with the same client and send just `devam`, even in a fresh conversation. The host looks for an open run in the project and its immediate `teamwork_projects/` workspaces. With several matches it asks which run to resume. Without a match it continues the conversation normally. The usual `list` remains session-scoped.

The [recovery protocol](docs/OPERATIONS.md#resume-and-transfer) contacts each active, bound native agent individually, including the manager. Responders keep their work. Only confirmed contact failures trigger a transfer with the original brief, file limits, submission and FIX notes. Uncertain contacts stay assigned. External Astra and Neon jobs keep running independently. The original approval and verification requirements still apply.

### Install

You need Python 3.10+ with SQLite and at least one supported host with agent tools available. The runtime uses the Python standard library and local browser assets. Calls use the selected provider's existing account, permissions and quota.

```sh
git clone https://github.com/AhmetSoyluu/swarm-board.git
cd swarm-board
python install.py --dry-run
python install.py --target both
python install.py --check
python verify_clients.py
```

Use `python3` where applicable. Use `--target claude` or `--target codex` consistently for one client. Start a new conversation after installing if the current skill list is cached. The optional registry check starts the installed CLIs and asks for their skill lists without sending a model turn. Local CLI initialization can still run the host's usual startup behavior.

| Host | Installed directories |
| --- | --- |
| Claude Code | `~/.claude/skills/{swarm,teamwork}` or the corresponding `CLAUDE_CONFIG_DIR` |
| Codex | `~/.agents/skills/{swarm,teamwork}` |

The installer leaves global configuration, API keys, models, native concurrency and unrelated skills alone. It compares all managed files. An existing, different directory needs `python install.py --upgrade`. Review the proposed paths first. The installer moves the entire previous directory to the client's `swarm-board-backups/<timestamp>/` outside the skill scanner. To undo, close active jobs, remove the optional rule below, move the two installed skill folders aside and restore any saved versions by their original names. Local project records are separate.

### Enable just `devam`

After installation or an upgrade, run these commands for the clients you use. Add `--target claude` or `--target codex` for a single client.

```sh
python configure_resume.py --dry-run
python configure_resume.py
python configure_resume.py --check
```

This adds a managed block to the user's Claude `CLAUDE.md` and Codex `AGENTS.md` (or active `AGENTS.override.md`) and backs up existing content. It matches only the entire word, ignoring case and surrounding whitespace. Open a new conversation so the host loads the rule. Use `python configure_resume.py --remove` to remove it. Explicit `/teamwork resume --run <id>` and `$teamwork resume --run <id>` still work without the rule.

### Automatic routing on both hosts

Give either command a goal. Codex always uses native Astra (`gpt-6.3-astra`) for the Swarm orchestrator, every Teamwork manager and their replacements. The host chooses the reasoning effort for each workload. A small plan can run on Astra at low effort. Astra handles production and final decisions. Terra (`gpt-6.1-terra`) handles light work such as formatting, field extraction and interpreting screenshots. If Terra is unavailable, the host uses native Astra. Codex excludes Luna from new and resumed assignments. If Astra is unavailable, orchestration pauses. The main model and global settings stay unchanged.

In Codex, Neon provides read-only independent verification and critical review of shareable work at every effort level. A fresh native Astra checks Neon outputs and handles private or native-only reviews. Teamwork uses separate Neon critic and challenger calls followed by independent native audits. A missing required reviewer blocks acceptance. Sol (`gpt-6.2-sol`) gives a third opinion only for unresolved disagreement or critical uncertainty. Astra evaluates the evidence and makes the final decision.

Claude Code follows its project instructions for the manager, including projects that pin Opus. Native Claude workers can use Haiku for routine tasks, Sonnet for ordinary work and Opus for complex work.

On Windows, if trusted, compatible `codex-astra` and `neon-agy` skills are installed beside these two skills, the lead automatically uses their scripts for suitable shareable work. Neon handles research and planning from medium effort in Claude and high effort in Codex. Astra handles technical implementation and authorized desktop work. Claude Code keeps its existing review policy. Both integrations remain separately callable. This repository does not supply those wrappers or credentials. Ordinary work can stay native when a wrapper is missing. A specifically requested provider or desktop permission cannot be silently substituted.

Use `python verify_clients.py --hybrid` to check all four registrations. The installed `scripts/hybrid.py doctor` checks local wrapper discovery without a model call. See the [routing guide](runtime/references/hybrid.md) for supported jobs and controls.

External calls share a short assignment and grant the selected wrapper access to its working folder under the provider's own rules. Keep sensitive work native and use a narrow shareable folder. You can say “native only” with either command. Teamwork includes eligible providers in the existing scope approval. An omitted list, an earlier scope, demo mode or benchmark mode keeps work native. The user handles interactive permissions.

### Try a demo without an account

```sh
python examples/demo.py --open
python examples/demo.py --teamwork --open
python examples/demo.py --terminal
```

Run one command at a time. Press Ctrl+C to stop a browser demo or `q` to exit the terminal. Each demo uses temporary synthetic records. No agents are launched. The interface supports English and Turkish.

## What the two skills do

**Swarm** assigns named specialists, records their boundaries and checks, and dispatches available work in waves. Dependency edges and exclusive resources govern readiness. A separate verifier can request a correction or accept actual evidence. Use it for a game prototype, a batch of images, a film edit, a source review or a software change.

**Teamwork** starts with an interview. Review the request, workspace, integrity mode and acceptance checks before giving an explicit confirmation. Each milestone has a fresh manager and independent critic, challenger and auditor. A separate final auditor checks every requirement end to end. Failed reviews require new work and new checks. The plan and evidence stay in the dedicated project folder.

![Teamwork request and requirements](docs/teamwork.png)

The five paths cover general projects, a deliberately focused change, document review, proof work and explicitly requested large-scale proof searches. The integrity levels are `development`, `demo` and `benchmark`. See [the exact rules](runtime/references/teamwork.md).

### Follow work in progress

- Filter by person, event type or text. Read a task's owner, boundaries, acceptance criteria, revisions and evidence. Inspect a member's history.
- Post steering to a named agent, group or `@all`. The coordinator relays it using native host tools when it is running. Board posts never grant permissions or human approval.
- Review directed mentions and their frequency. Scrub the graph from the first event to the live state. Use `?` for keyboard shortcuts in the browser.
- Check idle work without a model call. One local notice is emitted per quiet interval while the board, listener or scan runs. Quota and permission pauses require explicit resolution.

![Directed mention graph and replay controls](docs/graph.png)

## How execution works

The lead starts native agents or launches a selected wrapper with `hybrid.py dispatch --send`. It records assignments, outcomes and handoffs through `runtime/scripts/swarm.py`. Opening the dashboard or creating rows alone never launches a model. A wrapper reply requires inspection and independent review. The dispatcher never selects accounts. The compatible Neon wrapper serializes requests and handles only verified quota exhaustion. A stopped host needs an explicit resume. Permission dialogs stay with the user.

There is **no product cap on total tasks or agent identities**. Actual simultaneous work depends on the host, available resources, budget and permissions. Queue the rest. Reuse relevant context, route only new messages and use deterministic tools for repeated operations. More agents can increase total token use. Report measured usage separately from payload size and elapsed time.

A creative tool still needs to be available and authorized in the host. Only one controller should drive a shared desktop, timeline or open document. Local ownership tags are cooperative scheduling constraints. Agents and other processes with filesystem access still have their normal permissions.

## Data and safety

Keep the project folder private. New Windows board folders inherit the project's permissions so that the owner and the sandbox can read the same run. On other systems the engine requests owner-only directory access. The dispatcher never changes existing folder permissions. External requests and answer files are stored under `.swarm/` and may contain work material.

Run the skills in a trusted project. A private-by-default `.swarm/` folder holds one SQLite database per run, a local Git ignore rule, generated Markdown views and per-agent scratch space. Board data is visible to anyone with workspace access. Keep secrets and sensitive logs out. Never force-add session files to Git. Session filters aid discovery. An explicit run ID allows an intentional handoff in the same workspace.

The browser server binds to `127.0.0.1` on a random port, uses a per-launch key, checks the host and origin and serves only bundled assets. Keep the private URL local. The only write endpoint records a user message. Use Ctrl+C to stop the process. By default it exits after 30 minutes without connected clients. No telemetry or external resources are included in the board.

A digest ties an approval to a request revision and workspace. Audit logs have content hashes. This helps detect changed files and repeated evidence. Host identities, real command results, human decisions and proof quality still require honest recording and independent inspection. See [operations and limitations](docs/OPERATIONS.md).

## Background

This is an independent implementation inspired by Google's [Swarm](https://antigravity.google/docs/swarm/) and [Teamwork](https://antigravity.google/docs/teamwork/) workflows. It uses [Claude Code skills](https://code.claude.com/docs/en/skills), [Claude agent tools](https://code.claude.com/docs/en/agent-teams) and [Codex skills](https://developers.openai.com/codex/skills/). Its board runs locally outside the host's native panel. It is not affiliated with Google, Anthropic or OpenAI.
