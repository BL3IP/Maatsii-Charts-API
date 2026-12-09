# Contributing

This repo holds two things: mirrors of the live Maatsii agent docs, and the local Lemonade vision analyst.

## The mirrors

Root JSON files, `docs/llm/` and `data/` are copies of live files. Do not edit them in a pull request. If one is wrong, open an issue or email hello@maatsii.com. After the source is fixed, `python scripts/sync_from_live.py --write` updates the copies.

## The Lemonade analyst

See [lemonade/CONTRIBUTING.md](lemonade/CONTRIBUTING.md).

## Rules

- Run `python scripts/check_dashes.py .` before you open a pull request.
- Run `PYTHONPATH=lemonade python3 -m unittest discover -s lemonade/tests -v` if you touched `lemonade/`.
- No setup names or playbook text. Names and playbooks are returned by the connector.
- Add a line under Unreleased in `CHANGELOG.md`.

Questions: hello@maatsii.com
