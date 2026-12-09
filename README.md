# Maatsii

Maatsii publishes 200 live annotated chart frames for vision models, plus a remote MCP server with 64 LinReg setup playbooks.

This repo now includes a local **Lemonade vision chart analyst**. It pulls those charts and asks an AMD Lemonade vision model to read them on the machine. No chart image and no model call leaves the box.

Full guide: [lemonade/README.md](lemonade/README.md).

## Lemonade vision chart analyst

The analyst runs one or more chart desks at the same time (NQ, BTC, GOLD, and the other Maatsii groups). Each loop does four things:

1. Fetch the chart JPEG from the Maatsii MCP server (`com.maatsii/linreg`, `https://mcp.maatsii.com/mcp`).
2. Send the image, the reading guide, and the setup cards to a local Lemonade vision model (`POST /v1/chat/completions` on port 13305).
3. Parse a JSON read: trend, regression channel position, matched setup, confidence.
4. Cross-check that setup with `maatsii_match_setup`.

```bash
export PYTHONPATH=lemonade
python3 -m maatsii_lemonade demo
bash lemonade/scripts/demo.sh
```

Demo mode is offline. Sample chart images ship in the package. Judges do not need Lemonade, a GPU, or credentials.

Live desks, after Lemonade is installed and a vision model is pulled:

```bash
PYTHONPATH=lemonade python3 -m maatsii_lemonade run --desks NQ,BTC --loops 1 --workers 2
PYTHONPATH=lemonade python3 -m maatsii_lemonade bench --desks NQ,BTC --out lemonade/benchmark-out
```

Tests:

```bash
PYTHONPATH=lemonade python3 -m unittest discover -s lemonade/tests -v
```

License: MIT. See [LICENSE](LICENSE).

## Chart API for other agents

The public JPEG rules (canonical ids `c1` to `c200`, `?raw=1`, a fresh `cb` on every request) stay in [docs/llm/README.md](docs/llm/README.md).

* Human chart map: https://api.maatsii.com/llm.txt
* Agent catalog: https://api.maatsii.com/llms.txt
* MCP connector (no key): https://mcp.maatsii.com/mcp
* Registry: `com.maatsii/linreg`
* Site: https://maatsii.com

Support: hello@sentinelfabric.com
