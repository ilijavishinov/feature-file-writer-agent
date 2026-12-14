---
name: Governance wikimap
description: Always-loaded index of the governance pack and repository, listing each instruction, agent, skill, hook and record with its name, purpose and when it applies. Use it to find where a rule, tool or audit record lives.
applyTo: "**"
---
# Wikimap: governance pack (`.github/`) and repository

Use this map to find things. It contains **no domain conventions**: those load only
for the declared domains (see `instructions/`).

## Governance pack (`.github/`)

### Customizations (name and description as in each file's frontmatter)
| Path | Name | Description | Loaded |
|---|---|---|---|
| `copilot-instructions.md` | Repository instructions | Always-on rules: domain map, policy summary | every chat |
| `wikimap.instructions.md` | Governance wikimap | This map | every chat (`applyTo: "**"`) |
| `instructions/ui.instructions.md` | UI feature conventions | `CONV-UI`, rules UI-01..UI-10 for storefront (ui) feature files | `applyTo: features/ui/**`, ui runs only |
| `instructions/api.instructions.md` | API feature conventions | `CONV-API`, rules API-01..API-11 for REST API (api) feature files | `applyTo: features/api/**`, api runs only |
| `instructions/db.instructions.md` | DB feature conventions | `CONV-DB`, rules DB-01..DB-10 for database (db) feature files | `applyTo: features/db/**`, db runs only |
| `agents/ticket-to-feature.agent.md` | ticket-to-feature | Turns one ticket into feature files for exactly its domains: fetch → triage → `start_run` → write → lint → `post_audit` | the user picks it in the agent picker |
| `skills/run-ticket/` | run-ticket | Entry point `/run-ticket TKT-n` | the user, via slash command |
| `skills/ticket-triage/` | ticket-triage | Decides the domains from the acceptance criteria and prints the TRIAGE block | the agent, before `start_run` |
| `skills/gherkin-basics/` | gherkin-basics | Rules G-01..G-08 shared by every feature file | the agent, when writing |

### Enforcement (not loaded into the model; executed by the Copilot runtime)
| Path | Name | Description | Used by |
|---|---|---|---|
| `read-scope.json` | Read policy | In-scope globs per domain, `always_allowed`, out-of-scope `deny` / `ask` (human approval) | preToolUse |
| `hooks/governance.json` | Hook registration | sessionStart, userPromptSubmitted, preToolUse, postToolUse, agentStop, sessionEnd, subagent* → `hook.py` | Copilot runtime |
| `hooks/policy.py` | Scope policy | Allows, denies or asks about each tool call | preToolUse |
| `hooks/lint.py` | Convention linter | Checks feature files against the G/UI/API/DB rules | postToolUse, render |
| `hooks/audit.py` | Audit recorder | Event log and `AUDIT.md` renderer | all hooks, `post_audit` |
| `hooks/lock.py`, `governance.lock` | Tamper lock | sha256 lock of this pack | sessionStart, render |
| `hooks/tests/` | Hook tests | Offline tests of the policy, linter and audit | humans / CI |

## Rest of the repository
| Path | Role | Agent access |
|---|---|---|
| `shop/{ui,api,db}/` | System-under-test specs (pages, endpoints, schema) | read |
| `features/{ui,api,db}/` | Example and generated `.feature` files | read and write, **declared domains only, after `start_run`** |
| `mcp/tickets/` | Ticket system (MCP server `tickets`). Its data is reachable only through its tools | tools only |
| `audit/` | Run records (`runs/<run-id>/AUDIT.md`), written by hooks/MCP | none |
| `transcripts/` | Exported chats | none |
| `README.md`, `WRITEUP.md`, `plan.md`, `docs/` | Human documentation | read |

## Ticket tools (MCP server `tickets`)
`list_tickets` · `get_ticket` · `get_comments` · `start_run` (declares scope, immutable) ·
`add_comment` · `post_audit` (closes the run, attaches the audit) · `transition`

## Where to look when…
- **A read asked for approval:** it is outside the declared scope in `read-scope.json`; the human's answer is recorded in AUDIT §7.
- **A tool call was denied:** the reason starts with `[governance]`. The rule is in `hooks/policy.py`, and the record is in AUDIT §6.
- **The linter failed:** the rule id prefix tells you the source. `G-` is `skills/gherkin-basics`, and `UI-`, `API-` or `DB-` is the matching `instructions/<domain>.instructions.md`.
- **Which domain a criterion belongs to:** `skills/ticket-triage`.
- **What happened in a run:** `audit/runs/<run-id>/AUDIT.md`.
