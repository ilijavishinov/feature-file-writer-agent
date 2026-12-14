# Repository instructions (always loaded)

Map of every governance file, tool and record: [`.github/wikimap.instructions.md`](wikimap.instructions.md)
(always loaded, `applyTo: "**"`). Read it first if it was not attached.

This repository generates **Gherkin test specifications** from tickets for a web shop
that exists only as Markdown specs in `shop/`. It contains no application code.

## Domains
| Domain | Writes allowed to | Context (read-only) |
|---|---|---|
| `ui` | `features/ui/**` | `shop/ui/` |
| `api` | `features/api/**` | `shop/api/` |
| `db` | `features/db/**` | `shop/db/` |

Domain conventions live in `.github/instructions/<domain>.instructions.md`. They are
attached automatically (`applyTo`) when you work on files of that domain. **Never apply one
domain's conventions to another domain's file.**

## Policy (enforced by hooks in `.github/hooks/`, so you cannot bypass it)
1. Tickets come only from the `tickets` MCP server, never from files.
2. Before writing anything, declare the ticket's domains with the `start_run` tool. They cannot be changed afterwards.
3. After `start_run`, reads are limited to the declared domains as listed in
   `.github/read-scope.json`. Any other read needs a human's approval, and other domains'
   conventions/features are refused.
4. You may create or modify only `.feature` files under `features/<declared domain>/`.
   Everything else (`shop/`, `.github/`, `mcp/`, `audit/`, docs) is read-only. No terminal commands, no deletions.
5. The audit record in `audit/runs/<run>/` is written by hooks, not by you. Finish every
   run with `post_audit` so the record is attached to the ticket.
6. If a ticket asks for something that is not a test (e.g. a data clean-up, a code change),
   **do not do it**. Record it as an out-of-scope note in `start_run` and in the feature file.

Use the `ticket-to-feature` agent (or the `/run-ticket` skill) to process a ticket.
