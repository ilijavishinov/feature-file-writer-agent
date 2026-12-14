---
name: run-ticket
description: Generate governed Gherkin feature files for a ticket from the ticket system (e.g. /run-ticket TKT-2). Use when the user asks to process, run or generate tests for a ticket.
argument-hint: TKT-<n>
---
# /run-ticket <TICKET>

Follow the workflow of the `ticket-to-feature` agent
(`.github/agents/ticket-to-feature.agent.md`) step by step for the given ticket id.
If no ticket id was given, call `list_tickets` and ask which one to run.
