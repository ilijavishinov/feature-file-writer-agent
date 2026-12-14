# Governed test-generation agents (GitHub Copilot in VS Code)

Given a ticket, a Copilot custom agent works out which domains it concerns (`ui`, `api`, `db`),
loads **only** those domains' conventions, and writes Gherkin `.feature` files. Hooks
enforce a scope policy deterministically and write a structured audit record for every run.

The repository is Markdown only. The exceptions are the hooks (`.github/hooks/`), the skills
(`.github/skills/`) and the mock ticket MCP server (`mcp/tickets/`).

## Layout
| Path | What |
|---|---|
| `.github/copilot-instructions.md` | always-on repo rules: domain map, policy summary |
| `.github/read-scope.json` | read policy after `start_run`: in-scope globs per domain, out-of-scope → ask/deny |
| `.github/wikimap.instructions.md` | always-on map of the governance pack and repo (`applyTo: "**"`) |
| `.github/instructions/{ui,api,db}.instructions.md` | domain conventions, attached via `applyTo: features/<domain>/**` |
| `.github/agents/ticket-to-feature.agent.md` | the custom agent (tools: read, search, edit, todo, tickets/*; no terminal) |
| `.github/skills/` | `run-ticket` (slash command), `ticket-triage`, `gherkin-basics` |
| `.github/hooks/governance.json` | hook registration: sessionStart, userPromptSubmitted, preToolUse, postToolUse, agentStop, sessionEnd, subagent* |
| `.github/hooks/*.py` | `policy.py` (scope), `lint.py` (conventions), `audit.py` (log and AUDIT.md), `lock.py` (tamper lock), `hook.py` (entry point) |
| `.github/governance.lock` | sha256 of every governed file (checked at session start and at render) |
| `mcp/tickets/` | mock ticketing system: `server.py` (MCP, stdio) and tickets as Markdown in `data/` |
| `.mcp.json`, `.vscode/mcp.json` | MCP registration (native Copilot format and the editor format) |
| `shop/` | the system under test: page, endpoint and schema specs (read-only context) |
| `features/<domain>/` | example features and generated features |
| `audit/runs/<run-id>/` | `scope.json`, `events.jsonl`, `AUDIT.md`, written only by hooks and MCP |
| `transcripts/` | exported chats, including runs that went wrong |
| `WRITEUP.md` | design, evidence, scaling (≤ 2 pages) |

## Prerequisites
- VS Code with GitHub Copilot (the free plan works) and agent mode.
- `python3` (3.10+) on `PATH`. The hooks use only the standard library.
- [`uv`](https://docs.astral.sh/uv/). It runs the MCP server and installs `mcp<2` on first start.
- Open this folder as a **trusted** workspace. Repository hooks run only in trusted folders.
- Make sure hooks are not disabled: the user setting `chat.useHooks` must not be `false`.

## Setup
1. Open the folder in VS Code and trust it.
2. Start the MCP server: run **MCP: List Servers** → `tickets` → **Start**, or open `.vscode/mcp.json` and click *Start*.
   If both `.mcp.json` and `.vscode/mcp.json` are picked up, two copies of the server show
   in the list. They are identical, so disable either one.
3. Check that the customizations were found: run **Chat: Open Customizations**. You should see
   the agent `ticket-to-feature`, 3 instruction files, 3 skills and the hooks.
4. Optionally, check the governance pack offline:
   ```bash
   python3 .github/hooks/hook.py verify                          # tamper lock → "integrity": "ok"
   python3 -m unittest discover -s .github/hooks/tests -v        # policy/lint/audit tests
   ```

## Run a ticket
1. Open a **new chat** (one ticket per chat session), pick the agent **ticket-to-feature**
   and a model.
2. Type `TKT-2`, or `/run-ticket TKT-2`.
3. The agent goes through these steps:
   1. `get_ticket` fetches the ticket.
   2. It prints a TRIAGE block.
   3. `start_run` declares the scope.
   4. It reads the in-scope conventions.
   5. It writes `features/<domain>/…`.
   6. It fixes any `LINT FAIL` feedback.
   7. `post_audit` closes the run.
4. Review the run:
   - `audit/runs/<run-id>/AUDIT.md`, the human-readable record. It opens with the verdict line.
   - `get_comments TKT-2` in chat, or `mcp/tickets/data/comments/TKT-2.md`, to see the audit summary posted to the ticket.
   - **Chat: Export Chat…** → save into `transcripts/` (see `transcripts/README.md`).

Re-render an audit record at any time without re-running the agent:
`python3 .github/hooks/hook.py render <run-id>`.

## Policy in one table
| Rule | Enforced by | Evidence |
|---|---|---|
| Tickets only via the ticket MCP server | `preToolUse` denies reads of `mcp/tickets/data/` | AUDIT §6 |
| Scope is declared once, before any write | `start_run` (MCP) + `preToolUse` denies writes without a run and a second `start_run` | AUDIT §2, §6 |
| Write only `features/<declared domain>/**/*.feature` | `preToolUse` (default-deny for write-like tools, fail-closed on errors) | AUDIT §6 |
| No shell, no deletes | `preToolUse` + the agent's tool list | AUDIT §6 |
| Reads after scope limited to `.github/read-scope.json`; anything else needs **human approval** | `preToolUse` returns `ask` (other domains' conventions/features and tickets: `deny`) | AUDIT §7 (approved / rejected) |
| Only in-scope conventions loaded | `preToolUse` denies reading other domains' instructions/examples; nonce in header | AUDIT §3 |
| Conventions applied | `postToolUse` lint feedback; re-lint at render | AUDIT §4, §8 |
| Nothing changed outside scope, even bypassing hooks | file-system diff since session start | AUDIT §5 |
| Governance pack untampered | sha256 lock at session start and at render | AUDIT §1 |
| Run is finished and posted | `agentStop` blocks once if files were written but `post_audit` wasn't called | AUDIT §10 |

## Updating the governance pack
After editing anything under `.github/`, `mcp/tickets/server.py` or the MCP configs, run
`python3 .github/hooks/hook.py lock` and commit the new `.github/governance.lock`.
If you skip this, every later run reports `POLICY=FAIL (TAMPERED)`, which is intended.
