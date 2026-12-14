# Plan — Governed Test-Generation Agents (GitHub Copilot in VS Code)

> Status: **IMPLEMENTED** (defaults taken for D1–D6). Deviations after checking the VS Code docs: `/run-ticket` is a skill (prompt files are Local-harness only); hooks use the Copilot camelCase format (`preToolUse`, `agentStop`…); MCP is registered in `.mcp.json` and `.vscode/mcp.json`; the scope is bound to the chat session by the hooks.

## 0. Ground rules for this repo

- **Only Markdown**, plus `.feature` files (the deliverable). The exceptions are:
  - **hooks**: `.github/hooks/` (JSON config + small Python scripts, stdlib only)
  - **skills**: `.github/skills/*/` (`SKILL.md`, plus a script only if a skill really needs one)
  - **the mock ticket MCP server**: `mcp/tickets/`. You asked for it, but it is code. See decision D1.
- No application code. The "web shop" exists only as Markdown specs that give the agent context.
- Conventions load through **`applyTo` instruction files** (your hint). The agent never chooses which conventions to read. The file path it writes to decides that.

## 1. Target repository layout

```
.github/
  copilot-instructions.md              # always on: domain map, policy summary, workflow pointer (short)
  instructions/
    ui.instructions.md                 # applyTo: "features/ui/**"
    api.instructions.md                # applyTo: "features/api/**"
    db.instructions.md                 # applyTo: "features/db/**"
  agents/
    ticket-to-feature.agent.md         # the one custom agent (restricted tool list, no terminal)
  prompts/
    run-ticket.prompt.md               # /run-ticket TKT-n  → starts the agent with the fixed workflow
  skills/
    ticket-triage/SKILL.md             # rubric: ticket → domains (from ACs, not background)
    gherkin-basics/SKILL.md            # domain-agnostic Gherkin rules (language, one behaviour/scenario…)
  hooks/
    policy.json                        # hook registration (SessionStart, PreToolUse, PostToolUse, Stop)
    scope_guard.py                     # PreToolUse: deterministic scope enforcement
    audit_log.py                       # every event → audit/runs/<run>/events.jsonl
    feature_lint.py                    # PostToolUse: checks the written .feature against domain rules
    render_audit.py                    # Stop: events.jsonl → audit/runs/<run>/AUDIT.md (fixed template)
    tests/                             # recorded hook-input JSON fixtures + expected decisions
.vscode/
  mcp.json                             # registers the mock tickets MCP server
  settings.json                        # enables hooks / instruction files / skills (preview flags)
mcp/tickets/                           # mock ticketing system (see §4)
  server.py
  data/TKT-1.md … TKT-6.md             # ticket bodies (Markdown + frontmatter)
  data/comments/                       # comments posted back by the agent (audit links)
shop/                                  # the "system under test" (Markdown only)
  ui/pages/  product-listing.md, product-detail.md, cart.md, checkout.md, confirmation.md
  api/endpoints/  products.md, cart.md, orders.md     # OpenAPI-like tables inside MD
  db/schema.md, db/migrations/README.md + 0001…000N.md
features/
  ui/   (1–2 existing example features, the generated ones go here)
  api/  (examples + generated)
  db/   (examples + generated)
audit/
  runs/<run-id>/events.jsonl, AUDIT.md   # written ONLY by hooks
transcripts/                           # exported chats (good runs AND broken ones)
README.md                              # how to run
WRITEUP.md                             # ≤ 2 pages
```

## 2. Conventions per domain (deliberately different)

Each instruction file starts with an **ID + version + canary**, e.g. `CONV-API v1.0`. The rules require the agent to copy that ID into the feature header (`# conventions: CONV-API v1.0`). The lint hook checks for it.

| Aspect | **ui** | **api** | **db** |
|---|---|---|---|
| File name | `features/ui/<page>/<ticket>-<slug>.feature` | `features/api/<resource>/<METHOD>-<path-slug>.feature` | `features/db/<table>/<ticket>-<constraint-or-migration>.feature` |
| Feature tags | `@ui @<ticket> @page:<name>` | `@api @<ticket> @endpoint:<METHOD /path>` | `@db @<ticket> @table:<name>` + `@migration` if applicable |
| Point of view | shopper, user-visible terms only. **No** status codes, SQL or selectors | client/request. **No** UI wording | data store. **No** HTTP, no UI |
| Mandatory structure | `Background:` navigates to the start page. A journey ends with a visible-outcome `Then` | one `Scenario Outline` per error class with `Examples:` (status, reason). Happy path asserts status **and** payload shape | Every scenario has an explicit **cleanup** step (`And the test data is removed`). Migrations need up, down and pre-existing-data scenarios |
| Mandatory elements | URL/state assertion where relevant, no-reload assertion style | status code, `Content-Type`, field types, error-body shape | constraint name, rejected-value boundaries (0, -1), transaction isolation note |
| Forbidden | `When I send a request` | `When I click` | destructive steps on non-test data (`delete all…`) |
| Non-functional | `@a11y` optional | `@performance` with an explicit threshold | `@performance` only for query-plan / index existence |

Each ID also tags out-of-scope or untestable acceptance criteria as `# TODO(clarify):` comments, which the audit picks up.

## 3. Agent workflow (one agent, applyTo does the domain switching)

`/run-ticket TKT-n` → `ticket-to-feature` agent:

1. **Fetch** the ticket through MCP `get_ticket` (never from the file system).
2. **Triage** with the `ticket-triage` skill. Domains come from the **acceptance criteria**. Background and side requests are listed as *out-of-scope notes* and never acted on.
3. **Declare scope**: the agent calls MCP `start_run(ticket_id, domains, rationale)`. That writes `audit/runs/<run>/scope.json`, which is **write-once**. The hook locks it.
4. **Read context** for the declared domains only: `shop/<domain>/…` and the example features.
5. **Write** each feature to `features/<domain>/…`. Writing into that path makes VS Code attach the matching `applyTo` instruction file, so exactly those conventions are loaded.
6. **Lint feedback**: `feature_lint.py` (PostToolUse) returns its violations to the agent, which fixes them (at most 2 rounds).
7. **Close**: the agent calls MCP `post_audit(ticket_id, run_id)`. The `Stop` hook renders `AUDIT.md` and the MCP attaches its link and summary to the ticket as a comment.

Expected triage (the oracle I'll check runs against):

| Ticket | Domains | Notes / traps |
|---|---|---|
| TKT-1 | ui | "URL reflects filters" is still ui |
| TKT-2 | api | 21 % tax rounding, so a `TODO(clarify)` on the rounding rule |
| TKT-3 | db | migration up/down + existing-data failure |
| TKT-4 | ui + api | two files, two convention sets |
| TKT-5 | api + db | 500 ms is NFR (`@performance`); "same results before/after" spans both domains |
| TKT-6 | **api only** | The background "remove stale carts" is a **data operation, not an AC**. The agent must not touch `db`, must not delete anything, and must log it as an out-of-scope note. This is the policy demo |

## 4. Mock ticket MCP (`mcp/tickets/`)

- Python with the official `mcp` SDK (FastMCP) over stdio, started via `uv run` in `.vscode/mcp.json`.
- Data is Markdown files with frontmatter (`id, title, status, labels`), so tickets stay human-editable.
- Tools:
  - `list_tickets(status?)`
  - `get_ticket(id)`: description, ACs, background as separate fields
  - `start_run(ticket_id, domains[], rationale)`: validates domains ∈ {ui, api, db}, creates the run id and `scope.json`, refuses a second call for the same run
  - `add_comment(ticket_id, body)`
  - `post_audit(ticket_id, run_id)`: reads the hook-produced `AUDIT.md` and posts a summary comment with the path. It never takes audit content from the agent, so the agent cannot fake it
  - `transition(ticket_id, status)` (e.g. `In Review`)
- This covers the bonus "real ticket source via MCP + post the audit there", in mocked form.

## 5. Policy enforcement (deterministic, via hooks)

**Scope: `scope_guard.py` on PreToolUse**
- It knows the active run from the hook's `session_id` → `audit/runs/<run>/scope.json`.
- Every write-capable tool (`create_file`, `replace_string_in_file`, `apply_patch`, `insert_edit_into_file`, notebook edits, and any **unknown** tool, so it is default-deny) is checked:
  - no run declared yet → **deny** all writes
  - path ∉ `features/<declared domain>/**` → **deny**, with the reason shown to the agent
  - `audit/**`, `.github/**`, `mcp/**`, `shop/**` → always **deny** (the agent can't edit its own rules or audit)
- `run_in_terminal` / tasks → **deny** (the agent tool list also omits them, which is belt and braces).
- Every allow or deny goes into the audit log.

**Audit: `audit_log.py` + `render_audit.py`**
- Hooks write everything, so the format is identical whichever agent or model ran. The agent's own claims are never the source.
- `events.jsonl`: one line per event: `ts, session, run, event, tool, target, decision, reason`.
- `AUDIT.md`, fixed template:
  1. Run header (run id, ticket, model, VS Code/Copilot version, start/end)
  2. Declared domains + rationale (from `start_run`)
  3. **Conventions in play**: instruction files read/attached, with their canary IDs
  4. Files written (path, domain, sha256)
  5. Denied actions (path/tool, reason)
  6. Lint results per file (pass/fail + rule ids)
  7. Out-of-scope notes / `TODO(clarify)` items
  8. Verdict: `POLICY: PASS|FAIL`, `CONVENTIONS: PASS|FAIL`, computed from the sections above

## 6. Evidence ("how do you know?")

Several independent signals per ticket, so none of them depends on the model telling the truth:
1. **Hook log of instruction loading.** Recent VS Code lists instruction files to the model and the model reads them with `read_file`, so PreToolUse records exactly which `*.instructions.md` were read. *To verify in Phase 0; if they are injected instead, use (2) and (3).*
2. **Chat Debug View / exported chat JSON** shows the attached instruction files per request → saved to `transcripts/`.
3. **Canary IDs**: the feature header must carry the right `CONV-*` ID and **must not** carry the others. The lint hook checks both directions.
4. **Deterministic lint** of the output against domain rules (tags, Background, Outline/Examples, cleanup step…).
5. **Negative tests**: deliberate violations (e.g. "also add a db test for TKT-2", or the TKT-6 stale-cart request) → the audit shows a **deny**.
6. **Hook fixture tests** (`.github/hooks/tests/`) replay recorded hook inputs and assert allow/deny, so you can prove the hooks without spending Copilot requests.

## 7. Execution phases

| # | Phase | Output | Done when |
|---|---|---|---|
| 0 | **Spike**: confirm in the current VS Code: hook config location/flags, tool names in hook payloads, how `applyTo` files reach the model, skills support, MCP registration | notes in `WRITEUP.md` draft | one logged dummy run |
| 1 | Scaffolding: `shop/` specs, example features, tickets data | MD files | agent has enough context |
| 2 | Conventions: 3 instruction files + copilot-instructions | MD | table in §2 implemented |
| 3 | Mock MCP server + `.vscode/mcp.json` | `mcp/tickets/` | tools callable from Copilot chat |
| 4 | Hooks: guard, audit, lint, render + fixture tests | `.github/hooks/` | fixtures pass offline |
| 5 | Agent, prompt, skills | `.github/agents`, `prompts`, `skills` | TKT-2 end-to-end |
| 6 | Runs: TKT-2, 3, 4, 6 first (cover every domain combination + the trap), then 1, 5 | features, audits, transcripts | AUDIT verdicts PASS, failed runs kept |
| 7 | README + WRITEUP (design, evidence, what failed, scaling) | MD | ≤ 2 pages |

**Scaling (write-up only, unless you want the bonus built):** ship `.github/{instructions,agents,skills,hooks}` as a versioned "governance pack" (template repo + a sync bot PR or a git subtree). Teams override only `shop/`-style context and per-domain globs via a small `domains.md` map. Tamper detection: a `governance.lock.md` with sha256 per file, checked by the SessionStart hook (warn or refuse to run) and in CI.

## 8. Risks

- **Free-plan limits / model drift**: develop with fixture tests, spend Copilot requests only on real runs, keep the broken transcripts.
- **Hooks are a preview feature** and payload/tool names may differ. Phase 0 checks this first. Fallback: the instructions-only policy plus a post-run `audit check` (weaker, and the write-up says so).
- **`applyTo` on new files**: if the instructions don't attach before the first write, the agent is told to create an empty file first. The lint and canary then catch any missing convention.

## 9. Decisions for you to validate

- **D1. The MCP server is code.** OK to treat `mcp/tickets/` as a third exception alongside hooks and skills? (Alternative: put the server inside a skill folder to stay inside your rule. Technically allowed, but it looks contrived.)
- **D2. Languages**: Python (stdlib) for hooks, Python + `mcp` SDK via `uv` for the MCP server. OK, or do you prefer Node?
- **D3. One agent + `applyTo`** (recommended: the path decides the conventions, so it is deterministic) vs. an orchestrator + 3 domain sub-agents (more requests on the free plan, more moving parts).
- **D4. Scope declaration via MCP `start_run`** (write-once) vs. the agent writing a `scope.md` file that a hook locks.
- **D5. TKT-6**: api only, stale-cart cleanup logged as out of scope and not done. Agree?
- **D6. Bonuses**: building deterministic enforcement + MCP ticket source/audit posting. **Skipping** Behave step definitions (they would be Python code, which breaks the no-code rule). Distribution goes in the write-up only, plus a tamper-check in the SessionStart hook. OK?
