# Audit records (written by hooks and the ticket MCP server, never by the agent)

| Path | Content |
|---|---|
| `active-run.json` | the current run (scope, status, bound session) |
| `sessions/<session>.jsonl` | every hook event of a chat session, append-only |
| `sessions/<session>.baseline.json` | sha256 snapshot of the repo at session start |
| `runs/<run-id>/scope.json` | declared scope (from `start_run`), immutable |
| `runs/<run-id>/events.jsonl` | the events that belong to this run |
| `runs/<run-id>/AUDIT.md` | the human-readable record, format `governed-run-audit/1.1` |

`AUDIT.md` sections (always the same, for every run):
1. Run
2. Scope
3. Conventions in play
4. Files written
5. File-system diff
6. Denied actions
7. Out-of-scope reads (human approval: approved / rejected)
8. Lint results
9. AC coverage
10. Clarifications / out of scope
11. Timeline
12. Verdict derivation

Re-render: `python3 .github/hooks/hook.py render <run-id>`
