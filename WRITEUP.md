# Write-up: governed test-generation agents

> DRAFT. §2 "Run results" must be filled in from real Copilot runs (`audit/runs/*`, `transcripts/`).

## 1. Design

**One agent; the path chooses the conventions.** A single custom agent
(`ticket-to-feature`) runs a fixed workflow: fetch → triage → declare scope → read
in-scope context → write → fix lint → post audit. The domain conventions are three
`*.instructions.md` files with `applyTo: features/<domain>/**`. Copilot attaches a
domain's conventions because the agent works on a file *in that domain's folder*, not
because the model decided to load them. I considered an orchestrator plus three domain
sub-agents. I rejected it because it adds requests on the free plan, adds hand-offs where
context gets lost, and doesn't add enforcement: a sub-agent can ignore its instructions
just as easily.

**The triage happens before any conventions are visible.** The `ticket-triage` skill
classifies each acceptance criterion by where its outcome is observable. The background
text never adds a domain. Until `start_run` is called, hooks deny reading any domain's
instruction file or example features, so the triage can't be biased by conventions.

**The scope is a write-once declaration.** `start_run(ticket, domains, rationale,
out_of_scope_notes)` on the ticket MCP server creates the run and its `scope.json`. The
hook binds the run to the chat session. A second `start_run` in the same run is denied.

**Enforcement is deterministic and lives in hooks, not in prompts.** `preToolUse` runs
`policy.decide(tool, args, run)`. It allows writes only to
`features/<declared domain>/**/*.feature` and denies everything else:
- shell execution, deletes, and writes to protected paths;
- write-like tools whose target path can't be identified (fail-closed);
- reading tickets from disk, and reading out-of-scope conventions.

After `start_run`, reads are governed by `.github/read-scope.json`: in-scope globs are
allowed, other domains' conventions and features are denied, and **any other read returns
`ask`**, so VS Code stops for a human approval. The audit records approved and rejected
reads (approved = the tool actually ran).
A crashing `preToolUse` denies the call. The tool-name heuristics are regexes, so an
*unknown* write tool is still treated as a write. Instructions alone were never trusted:
VS Code's own docs say instructions "don't guarantee compliance".

**The audit is produced by hooks, in the same format for every run.** Every hook event
is appended to `audit/sessions/<session>.jsonl`. `AUDIT.md`
(`governed-run-audit/1.1`) is rendered from these events and from the file system,
never from what the agent says. It has YAML front matter for machines and 12 fixed
sections for humans. `post_audit` renders it and posts a summary to the ticket.
`agentStop` re-renders it and blocks the agent once if it tries to finish without posting.

## 2. Evidence: how I know

| Claim | Independent signals |
|---|---|
| The right conventions were loaded | (a) the hook observed a read of `<domain>.instructions.md`, and other domains' files were *denied*; (b) the header carries the domain's convention ID **and a load nonce that appears only in that instruction file**; foreign IDs are a lint error; (c) Chat Debug View / exported chat shows the attached instruction files |
| The conventions were applied | a deterministic linter (rule IDs UI-xx, API-xx, DB-xx and G-xx mirror the instruction files) runs after every write and again at render |
| The policy held | (a) denied calls are listed with reasons; (b) **a file-system diff since session start** flags any change outside the declared domains, including changes that bypassed the hooks; (c) a sha256 lock of the governance pack is checked at session start and at render |
| The hooks are correct | Offline tests replay Copilot-style hook payloads (both camelCase and snake_case, VS Code and CLI tool names) against a throw-away copy of the repo |

**What didn't work, and how I found out (while building):**
- A simulated TKT-6 run (real MCP server plus real hook processes) failed lint on a correct
  `DELETE` feature. My API-07/API-08 rules demanded a schema check on a 204 response
  and treated "subsequent GET returns 404" as an error case. I fixed the rule, wrote it
  down in `CONV-API`, and added a regression test.
- In the same simulation I edited `lint.py` mid-run. The audit reported `POLICY=FAIL`
  even though I had re-locked the pack, because the file-system diff still saw it. This
  shows the diff is an independent second line of defence.
- I first planned `.prompt.md` files. The VS Code docs say they run only in the deprecated
  "Local" harness, so `/run-ticket` became a skill.
- The MCP SDK 2.x renamed `FastMCP`, so the server pins `mcp<2`.

**Run results (fill from real Copilot runs):** one row per ticket with the model,
domains, verdict and audit link, plus the transcript of each run that went wrong.

| Ticket | Model | Domains | Verdict | Audit | Notes |
|---|---|---|---|---|---|
| TKT-? | | | | | |

**Known limits:**
- Copilot attaches `applyTo` instructions itself. That attachment isn't a tool call, so
  hooks can't see it; the nonce and the debug view cover it instead.
- Search tools may return snippets from other domains.
- A hook timeout fails open. The file-system diff catches the result, but only after the fact.

## 3. Scaling to dozens of repositories
- **Package:** `.github/{instructions,agents,skills,hooks}`, the MCP server and the lock
  file make up a versioned **governance pack** (semver, `# governance-pack x.y.z` in the lock).
- **Per-team variation is data, not code:** a small `domains.md` (domain → folder glob →
  context folder) and optional extra convention files. Central rules stay untouched.
- **Distribution:**
  - The pack lives in a central repo.
  - A bot opens a PR in each consumer repo on every release; the PR updates the pack and its lock.
  - Org-level Copilot instructions and custom agents (`organizationCustomAgents`) carry the shared parts.
  - User- or policy-level hooks (`/etc/github-copilot/policy.d`) carry what must not be opted out of.
- **Tamper detection:** the `sessionStart` and render-time lock checks (already built), plus a CI
  job that runs `hook.py verify` and the hook test suite, and fails a PR that changes a governed
  file without changing the pack version.
- **Central audit:** `post_audit` already posts to the ticket system. In production, the same
  record also goes to a central store, so audits survive the repo.
