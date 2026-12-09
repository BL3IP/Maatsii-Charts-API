"""Docs lint for CI. Standard library only.

usage: python scripts/check_dashes.py <paths...>

Fails (exit 1) when a text file under the given paths contains:
  1. an em dash or en dash, or one of their HTML entities
  2. invalid JSON in a .json file
  3. a playbook key (entry, exit, stop, target, confirmation, edge) next to a setup id.
     Setup names and playbooks are returned by the connector and never live in this repo.
"""
import json
import re
import sys
from pathlib import Path

EM, EN, AMP = chr(0x2014), chr(0x2013), "&"
ENTITIES = [AMP + "m" + "dash;", AMP + "n" + "dash;", AMP + "#" + "8212;", AMP + "#" + "8211;",
            AMP + "#x" + "2014;", AMP + "#x" + "2013;"]
DASH = re.compile("|".join([EM, EN] + [re.escape(e) for e in ENTITIES]), re.I)
PLAYBOOK_KEY = re.compile(r'"(entry|exit|stop|target|confirmation|edge)"\s*:')
SETUP_ID = re.compile(r'"id"\s*:\s*"(#\d+|T\d+)"')
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".pyc"}
SKIP_DIRS = {".git", "__pycache__", "node_modules", "demo-out", "demo-out-test", "benchmark-out"}


def files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            out += [f for f in sorted(p.rglob("*")) if f.is_file() and not SKIP_DIRS & set(f.parts)]
        elif p.is_file():
            out.append(p)
    return [f for f in out if f.suffix.lower() not in BINARY]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    problems = 0
    checked = files(sys.argv[1:])
    for f in checked:
        try:
            text = f.read_text("utf-8")
        except UnicodeDecodeError:
            continue
        lines = text.splitlines()
        for n, line in enumerate(lines, 1):
            for m in DASH.finditer(line):
                print(f"{f}:{n}:{m.start() + 1}: dash")
                problems += 1
            if PLAYBOOK_KEY.search(line) and SETUP_ID.search("\n".join(lines[max(0, n - 12):n + 12])):
                print(f"{f}:{n}: playbook key next to a setup id")
                problems += 1
        if f.suffix.lower() == ".json":
            try:
                json.loads(text)
            except ValueError as e:
                print(f"{f}: invalid JSON: {e}")
                problems += 1
    print(f"docs lint: {problems} problem(s) in {len(checked)} file(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
