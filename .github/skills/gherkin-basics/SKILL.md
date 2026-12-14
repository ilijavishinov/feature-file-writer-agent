---
name: gherkin-basics
description: Domain-agnostic Gherkin authoring rules shared by every feature file in this repo (structure, AC traceability, one behaviour per scenario). Use whenever writing a .feature file.
user-invocable: false
---
# Gherkin basics (all domains)

The domain conventions (`CONV-UI`, `CONV-API`, `CONV-DB`) come on top of these rules and
win when they are more specific.

- **G-01** One `Feature:` per file, written in English, 2-space indentation.
- **G-02** The header block (`# ticket`, `# run`, `# conventions`, `# nonce`) is the very first
  thing in the file. `# conventions` is the ID of the domain conventions file attached for that
  folder, and `# nonce` is that file's load nonce. Never copy them from another domain.
  Each file carries exactly one conventions ID.
- **G-03** Every `Scenario` / `Scenario Outline` has at least one `When` and one `Then`
  (a `Background` may supply the `Given`).
- **G-04** One behaviour per scenario. The title states the expected behaviour, not the steps
  ("Unknown cart id is rejected", not "Send request and check 404").
- **G-05** Scenario titles are unique within the file.
- **G-06** Every scenario has at least one `@AC-<n>` tag. Every AC of the ticket that belongs to
  this domain is covered by at least one scenario, or has a `# TODO(clarify): AC-<n> ...` comment.
- **G-07** Out-of-scope requests from the ticket are recorded as
  `# out-of-scope: <text>` comments directly below the header, never as scenarios.
- **G-08** No real data: fixtures are created in `Given` steps by the test itself.
