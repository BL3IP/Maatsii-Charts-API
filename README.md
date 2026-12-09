<img src="https://raw.githubusercontent.com/BL3IP/maatsii-mcp/main/assets/logo.svg" width="48" alt="Maatsii logo" align="left">

# Maatsii Charts API

Public chart API docs for AI agents, plus a local AMD Lemonade vision analyst.

[![CI](https://github.com/BL3IP/Maatsii-Charts-API/actions/workflows/lemonade-ci.yml/badge.svg)](https://github.com/BL3IP/Maatsii-Charts-API/actions/workflows/lemonade-ci.yml) [![Drift check](https://github.com/BL3IP/Maatsii-Charts-API/actions/workflows/drift-check.yml/badge.svg)](https://github.com/BL3IP/Maatsii-Charts-API/actions/workflows/drift-check.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![AMD Lemonade Developer Challenge](https://img.shields.io/badge/AMD-Lemonade%20Developer%20Challenge-ED1C24)](lemonade/README.md) [![Connector: maatsii-mcp](https://img.shields.io/badge/connector-maatsii--mcp-0f172a)](https://github.com/BL3IP/maatsii-mcp)

<img src="assets/sample-frame-c5.jpg" width="300" alt="Maatsii chart c5, NQ 1 hour: candles, linear regression fan lines with timeframe labels, and prices on the right axis. Captured 2026-12-09.">

Maatsii serves 200 live annotated chart frames in 25 groups, tick to daily. Each frame is a 720x1280 JPEG that a vision model can read. No API key.

## Quickstart A: one frame, no install

```bash
curl -o nq-1h.jpg "https://api.maatsii.com/c5.jpg?raw=1&cb=$(date +%s)"
```

## Quickstart B: MCP connector

```bash
claude mcp add --transport http maatsii https://mcp.maatsii.com/mcp
```

Full setup for every client: [github.com/BL3IP/maatsii-mcp](https://github.com/BL3IP/maatsii-mcp).

## Quickstart C: local Lemonade analyst

Offline demo. No Lemonade, GPU or credentials needed:

```bash
export PYTHONPATH=lemonade
python3 -m maatsii_lemonade demo
```

Live run, after Lemonade is installed and a vision model is pulled:

```bash
PYTHONPATH=lemonade python3 -m maatsii_lemonade run --desks NQ,BTC --loops 1 --workers 2
```

Full guide: [lemonade/README.md](lemonade/README.md).

## Files

Every file in this table is a mirror. The live copy is the source. `scripts/sync_from_live.py` keeps them equal and a weekly workflow checks it.

| File | What it is | Who should use it | Live copy |
|---|---|---|---|
| [docs/llm/llms.txt](docs/llm/llms.txt) | Agent guide, connector first | Any agent, read this first | https://api.maatsii.com/llms.txt |
| [docs/llm/llm.txt](docs/llm/llm.txt) | Chart map, all 200 charts | People and any model | https://api.maatsii.com/llm.txt |
| [docs/llm/chartmap-200.json](docs/llm/chartmap-200.json) | The connector chart map: symbol, interval, group and url per chart | Code | `maatsii_chart_map` on the connector |
| [grok.json](grok.json) | Reference schema with the chart map inside | Grok | https://api.maatsii.com/grok.json |
| [claude.json](claude.json) | Reference schema with the chart map inside | Claude | https://api.maatsii.com/claude.json |
| [gpt.json](gpt.json) | Reference schema with the chart map inside | ChatGPT and OpenAI models | https://api.maatsii.com/gpt.json |
| [openapi.json](openapi.json) | Direct HTTP reference | OpenAPI tools | https://api.maatsii.com/openapi.json |
| [data/facts.json](data/facts.json) | Counts and versions | Docs and CI in the Maatsii repos | [maatsii-mcp](https://github.com/BL3IP/maatsii-mcp/blob/main/data/facts.json) |

More detail: [docs/llm/README.md](docs/llm/README.md).

## Rules for frame URLs

- Use chart ids only: `c1` to `c200`.
- Always add `raw=1`. Without it you get an HTML page, not a JPEG.
- Always send a fresh `cb` value. A reused value can return a cached frame.
- Ticker URLs such as `NQ_1H.jpg` are legacy. Do not build new work on them.

```text
https://api.maatsii.com/{id}.jpg?raw=1&cb={unique}
```

## Lemonade vision chart analyst

The analyst runs one or more chart desks at the same time (NQ, BTC, GOLD and the other Maatsii groups). Each loop does four things:

1. Fetch the chart JPEG from the Maatsii MCP server (`com.maatsii/linreg`, `https://mcp.maatsii.com/mcp`).
2. Send the image, the reading guide and the setup cards to a local Lemonade vision model (`POST /v1/chat/completions` on port 13305).
3. Parse a JSON read: trend, regression channel position, matched setup, confidence.
4. Cross check that setup with `maatsii_match_setup`.

No chart image and no model call leaves the machine. Setup names and playbooks are returned by the connector at run time. They are not stored in this repo.

```bash
bash lemonade/scripts/demo.sh
PYTHONPATH=lemonade python3 -m maatsii_lemonade bench --desks NQ,BTC --out lemonade/benchmark-out
PYTHONPATH=lemonade python3 -m unittest discover -s lemonade/tests -v
```

## Related

- [Maatsii MCP](https://github.com/BL3IP/maatsii-mcp): the connector docs, client configs and examples.
- [Maatsii for Cursor](https://github.com/BL3IP/maatsii-cursor-plugin): the Cursor plugin.
- [maatsii.com](https://maatsii.com) and [@MaatsiiAI](https://x.com/MaatsiiAI).

## Help

Email hello@maatsii.com. Bugs and requests: [issues](https://github.com/BL3IP/Maatsii-Charts-API/issues).

## Support

Maatsii is free to use. [![Monthly cost](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FBL3IP%2Fmaatsii-mcp%2Fmain%2Fdata%2Fcosts.json&query=%24.summary.including_estimated_usd&prefix=%24&label=monthly%20cost&color=0f172a)](https://github.com/BL3IP/maatsii-mcp/blob/main/docs/costs.md) [![Costs covered](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FBL3IP%2Fmaatsii-mcp%2Fmain%2Fdata%2Fcosts.json&query=%24.summary.covered_pct&suffix=%25&label=costs%20covered&color=f97316)](https://github.com/sponsors/BL3IP)

[Sponsor on GitHub](https://github.com/sponsors/BL3IP). [What it costs](https://github.com/BL3IP/maatsii-mcp/blob/main/docs/costs.md). [What more compute unlocks](https://github.com/BL3IP/maatsii-mcp/blob/main/docs/compute-roadmap.md). [Get involved](https://github.com/BL3IP/maatsii-mcp/blob/main/docs/get-involved.md). [Sponsors](https://github.com/BL3IP/maatsii-mcp/blob/main/SPONSORS.md).

## Disclaimer

Not financial advice. Charts are rendered with TradingView. Maatsii is not affiliated with TradingView, Anthropic, OpenAI, xAI, Cursor, Microsoft or AMD.

## License

MIT. See [LICENSE](LICENSE).
