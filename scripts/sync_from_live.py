"""Mirror the live Maatsii docs into this repo. Standard library only.

usage: python scripts/sync_from_live.py --check   exit 1 if a repo copy differs from live
       python scripts/sync_from_live.py --write   update the repo copies

What it mirrors:
  1. Six files from https://api.maatsii.com, byte for byte.
  2. docs/llm/chartmap-200.json, from the connector's maatsii_chart_map tool
     (schema per chart: symbol, interval, group, url).
  3. data/facts.json and data/links.json, from the maatsii-mcp repository.
Never edit a mirrored file by hand. Fix it at the source, then run --write.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.maatsii.com/"
MCP = "https://mcp.maatsii.com/mcp"
SHARED = "https://raw.githubusercontent.com/BL3IP/maatsii-mcp/main/data/"
UA = {"User-Agent": "maatsii-sync/1.0"}

API_FILES = {
    "grok.json": "grok.json",
    "claude.json": "claude.json",
    "gpt.json": "gpt.json",
    "openapi.json": "openapi.json",
    "llm.txt": "docs/llm/llm.txt",
    "llms.txt": "docs/llm/llms.txt",
}
SHARED_FILES = {"facts.json": "data/facts.json", "links.json": "data/links.json"}
CHARTMAP = "docs/llm/chartmap-200.json"


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def rpc(method: str, params: dict, session: str | None, notify: bool = False) -> tuple[dict, str | None]:
    body: dict = {"jsonrpc": "2.0", "method": method, "params": params}
    if not notify:
        body["id"] = 1
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": "2025-06-18", **UA}
    if session:
        headers["Mcp-Session-Id"] = session
    try:
        with urllib.request.urlopen(urllib.request.Request(MCP, json.dumps(body).encode(), headers), timeout=120) as r:
            session = r.headers.get("Mcp-Session-Id") or session
            raw = r.read().decode()
    except urllib.error.HTTPError:
        if notify:
            return {}, session
        raise
    if notify or not raw.strip():
        return {}, session
    for line in raw.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:]), session
    return json.loads(raw), session


def connector_chartmap() -> bytes:
    _, session = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "maatsii-sync", "version": "1"}}, None)
    rpc("notifications/initialized", {}, session, notify=True)
    reply, _ = rpc("tools/call", {"name": "maatsii_chart_map", "arguments": {}}, session)
    text = "\n".join(c["text"] for c in reply["result"]["content"] if c.get("type") == "text")
    charts = json.loads(text)["charts"]
    ordered = {k: {f: charts[k][f] for f in ("symbol", "interval", "group", "url")}
               for k in sorted(charts, key=lambda c: int(c[1:]))}
    if len(ordered) != 200:
        raise SystemExit(f"connector returned {len(ordered)} charts, expected 200")
    return (json.dumps(ordered, indent=2) + "\n").encode()


def wanted() -> dict[str, bytes]:
    out = {dest: get(f"{API}{name}?cb={time.time_ns()}") for name, dest in API_FILES.items()}
    out.update({dest: get(SHARED + name) for name, dest in SHARED_FILES.items()})
    out[CHARTMAP] = connector_chartmap()
    return out


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) == 2 else ""
    if mode not in ("--check", "--write"):
        print(__doc__)
        return 2
    changed = []
    for dest, data in sorted(wanted().items()):
        path = ROOT / dest
        if path.exists() and path.read_bytes() == data:
            continue
        changed.append(dest)
        if mode == "--write":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    verb = "updated" if mode == "--write" else "differs from live"
    for dest in changed:
        print(f"{verb}: {dest}")
    print(f"sync: {len(changed)} file(s) {verb}" if changed else "sync: every mirrored file matches live")
    return 1 if changed and mode == "--check" else 0


if __name__ == "__main__":
    sys.exit(main())
