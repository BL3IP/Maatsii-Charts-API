#!/usr/bin/env bash
# Screen-recording demo. Fixture mode only. No credentials and no cloud calls.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO"
export PYTHONPATH="${REPO}/lemonade"
OUT="${REPO}/lemonade/demo-out"

echo "Maatsii + AMD Lemonade vision chart analyst"
echo "Repo: ${REPO}"
echo "This pass uses offline fixture charts so a judge can record without Lemonade or a Maatsii key."
echo

python3 -m maatsii_lemonade demo --out "${OUT}"

echo
echo "----- benchmark.md -----"
cat "${OUT}/benchmark.md"
echo
echo "Open ${OUT}/benchmark.csv for per-chart rows."
echo "Live desks, after Lemonade is installed:"
echo "  PYTHONPATH=lemonade python3 -m maatsii_lemonade run --desks NQ,BTC --loops 1 --workers 2"
