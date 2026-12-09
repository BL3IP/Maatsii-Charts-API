# Benchmarks

Published runs, the method and the run file format live in [maatsii-mcp docs/benchmarks](https://github.com/BL3IP/maatsii-mcp/tree/main/docs/benchmarks).

## Commands

```bash
# offline, no Lemonade needed
PYTHONPATH=lemonade python3 -m maatsii_lemonade bench --fixture --out lemonade/benchmark-out
# live, after Lemonade is running with a vision model
PYTHONPATH=lemonade python3 -m maatsii_lemonade bench --desks NQ,BTC --loops 3 --workers 2 --out lemonade/benchmark-out
```

Raw output goes to `lemonade/benchmark-out/`, which git ignores. A run to publish is copied as one JSON file to `lemonade/benchmarks/results/` and to the maatsii-mcp results folder.
