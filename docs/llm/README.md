# docs/llm

Mirrors of the live Maatsii agent docs. Do not edit them here. Fix the source, then run `python scripts/sync_from_live.py --write` from the repo root.

| File | What it is | Live copy |
|---|---|---|
| `llms.txt` | Agent guide, connector first | https://api.maatsii.com/llms.txt |
| `llm.txt` | Chart map, all 200 charts | https://api.maatsii.com/llm.txt |
| `chartmap-200.json` | Connector chart map: `symbol`, `interval`, `group`, `url` for c1 to c200 | `maatsii_chart_map` on https://mcp.maatsii.com/mcp |

The four JSON schemas sit at the repo root: `grok.json`, `claude.json`, `gpt.json`, `openapi.json`. They are mirrors of `https://api.maatsii.com/<name>`.

Notes:

- The schemas have no `servers` block. The host is `https://api.maatsii.com`.
- Frame URL: `https://api.maatsii.com/{id}.jpg?raw=1&cb={unique}` with ids `c1` to `c200`.
- For tools, setups and guides, use the connector: https://github.com/BL3IP/maatsii-mcp
