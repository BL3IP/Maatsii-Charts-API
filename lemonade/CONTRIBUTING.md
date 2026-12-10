# Contributing

This package is the AMD Lemonade integration for Maatsii. Changes should keep the live path local and the fixture path offline.

## Rules

* MIT license. Do not add a dependency unless the stdlib cannot do the job.
* The vision call goes to Lemonade on localhost, or to the fixture stub. Do not add a cloud model client.
* MCP argument names must match the live Maatsii tool schemas. If a schema changes, update the client and the tests in the same change.
* Docs use short declarative sentences. Do not use em dashes or en dashes.
* Fixture mode must keep working with no network. It is how anyone tries the project without Lemonade installed.

## Tests

From the repo root:

```bash
PYTHONPATH=lemonade python3 -m unittest discover -s lemonade/tests -v
```

Add a failing test before you change behavior. Cover the JSON parser, the MCP content blocks, the cross-check, and the benchmark files when you touch those paths.

## Demo

```bash
bash lemonade/scripts/demo.sh
```

That script is the first thing a new user runs. Keep its output stable and readable.

## Pull requests

Say what changed, how you tested it, and whether you ran fixture mode, live Maatsii, or both. Do not commit `demo-out/` or `benchmark-out/`.
