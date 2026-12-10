# Changelog

Format: Keep a Changelog. Dates are YYYY-MM-DD.

## Unreleased

### Changed
- `lemonade/README.md`: removed the unfinished demo video and results placeholders and the internal task list. It now says plainly that no AMD hardware runs are published yet and links to where they will be.
- Lemonade docs, the demo script and the `demo` command help are worded for any reader, not for contest judges.

### Added
- `FUNDING.yml` links to the support section on maatsii.com. Mirrors resynced: measured frame age wording, and `raw` is optional in `openapi.json`.
- `FUNDING.yml`, a Support section in the README, and `lemonade/BENCHMARKS.md`.
- `scripts/sync_from_live.py`: mirrors the six live docs, the connector chart map and the shared facts. Supports `--check` and `--write`.
- Weekly drift check workflow that fails when a mirror differs from live.
- `docs/llm/llm.txt`, the live chart map for all 200 charts.
- `data/facts.json` and `data/links.json`, shared with the maatsii-mcp repository.
- Sample frame, root `llms.txt`, `CONTRIBUTING.md`, `SECURITY.md`, `CITATION.cff`, issue and pull request templates.

### Changed
- README rewritten: three quickstarts, a files table and the frame URL rules.
- `grok.json`, `claude.json`, `gpt.json`, `openapi.json` and `docs/llm/llms.txt` now equal the live copies.
- `docs/llm/chartmap-200.json` now uses the connector schema: `symbol`, `interval`, `group`, `url`. It has 25 groups.
- `docs/llm/README.md` shortened to a list of what each file is and where its live copy lives.
- The docs lint now covers the whole repository.

### Fixed
- Chart maps that listed stale symbols, intervals and groups.

## lemonade 0.1.0

- 2026-12-09: first version of the local Lemonade vision chart analyst, with an offline demo, tests and CI.
