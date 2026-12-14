# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/): MAJOR for breaking changes to the governance policy or
audit format, MINOR for new capabilities or content, PATCH for fixes.

## [1.1.0] - 2026-12-14
### Added
- Ticket TKT-7 "Low-stock warning on product detail", the first ticket that spans **ui + db**
  (a domain combination none of TKT-1 to TKT-6 covers).

### Changed
- Governance pack version bumped to 1.1.0 (`.github/governance.lock` regenerated).

## [1.0.0] - 2026-12-14
### Added
- Domain conventions `CONV-UI`, `CONV-API`, `CONV-DB` as `applyTo` instruction files.
- `ticket-to-feature` custom agent, skills `run-ticket`, `ticket-triage`, `gherkin-basics`.
- Always-loaded governance wikimap.
- Hooks: deterministic scope policy, convention linter, audit record (`governed-run-audit/1.1`),
  human-approval (`ask`) for out-of-scope reads driven by `.github/read-scope.json`,
  tamper lock (`.github/governance.lock`).
- Mock ticket system as an MCP server with tickets TKT-1 to TKT-6.
- Web-shop specification (`shop/`) and example features per domain.

[1.1.0]: https://github.com/ilijavishinov/feature-file-writer-agent/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ilijavishinov/feature-file-writer-agent/releases/tag/v1.0.0
