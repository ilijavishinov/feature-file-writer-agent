# Transcripts

Save one file per run, **including runs that went wrong** (keep the part that worked and the
point where it broke, and don't clean them up).

| How | Where |
|---|---|
| Chat view → `...` → **Export Chat…** (JSON) | `transcripts/<TICKET>-<run-id>.json` |
| **Developer: Show Chat Debug View**: prompt incl. attached instruction files | screenshot or copy → `transcripts/<TICKET>-<run-id>-debug.md` |
| Short note: model, what happened, where it broke | `transcripts/<TICKET>-<run-id>.md` |

Naming: use the run id from `audit/runs/`, so every transcript pairs with its audit record.
