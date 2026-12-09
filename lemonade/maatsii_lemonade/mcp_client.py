"""Minimal streamable-HTTP client for the Maatsii MCP server.

Endpoint checked live on 2026-12-09:
https://mcp.maatsii.com/mcp
Registry id: com.maatsii/linreg
No API key. Responses are SSE (`event: message` / `data: {jsonrpc...}`).
"""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from maatsii_lemonade.parse import features_for_matcher

DEFAULT_MCP_URL = "https://mcp.maatsii.com/mcp"
PROTOCOL = "2025-03-26"


class McpError(RuntimeError):
    """The MCP server returned an error or an unexpected payload."""


@dataclass
class ChartFrame:
    chart_id: str
    symbol: str
    interval: str
    group: str
    url: str
    image_bytes: bytes
    mime_type: str


def parse_sse_or_json(raw: str) -> dict:
    text = raw.strip()
    if not text:
        raise McpError("empty MCP response")
    if text.startswith("{") or text.startswith("["):
        value = json.loads(text)
    else:
        data_lines = []
        for line in text.splitlines():
            if line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if not data_lines:
            raise McpError("MCP response had no data line")
        value = json.loads("\n".join(data_lines))
    if not isinstance(value, dict):
        raise McpError("MCP response was not a JSON object")
    return value


def parse_tool_result(payload: dict) -> list[dict]:
    if "error" in payload and payload["error"]:
        raise McpError(json.dumps(payload["error"]))
    result = payload.get("result")
    if not isinstance(result, dict):
        raise McpError("MCP response missing result")
    if result.get("isError"):
        texts = []
        for block in result.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "text":
                texts.append(str(block.get("text") or ""))
        raise McpError(" ".join(texts) or "MCP tool error")
    content = result.get("content") or []
    if not isinstance(content, list):
        raise McpError("MCP tool content was not a list")
    return content


def _json_text(blocks: list[dict]) -> dict:
    for block in blocks:
        if block.get("type") != "text":
            continue
        text = str(block.get("text") or "").strip()
        if text.startswith("{") or text.startswith("["):
            value = json.loads(text)
            if isinstance(value, dict):
                return value
    raise McpError("tool result had no JSON object")


def _join_text(blocks: list[dict]) -> str:
    parts = []
    for block in blocks:
        if block.get("type") == "text":
            parts.append(str(block.get("text") or ""))
    return "\n".join(parts).strip()


def parse_group_blocks(blocks: list[dict]) -> list[ChartFrame]:
    """Pair get_group / get_chart content blocks into frames that have image bytes.

    Live shape (2026-12-09): a JSON metadata text block, then for each inlined
    chart a caption `id | symbol | interval | group | url=...` and an image
    block `{type, data, mimeType}`.
    """
    meta_charts: dict[str, dict] = {}
    for block in blocks:
        if block.get("type") != "text":
            continue
        text = str(block.get("text") or "").strip()
        if not text.startswith("{"):
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            continue
        charts = []
        if isinstance(obj, dict) and isinstance(obj.get("charts"), list):
            charts = obj["charts"]
        elif isinstance(obj, dict) and obj.get("id"):
            charts = [obj]
        for chart in charts:
            if isinstance(chart, dict) and chart.get("id"):
                meta_charts[str(chart["id"])] = chart

    frames: list[ChartFrame] = []
    pending = None
    for block in blocks:
        if block.get("type") == "text":
            text = str(block.get("text") or "").strip()
            if "|" in text and not text.startswith("{"):
                pending = text
            continue
        if block.get("type") != "image":
            continue
        chart_id = ""
        if pending:
            chart_id = pending.split("|", 1)[0].strip()
        meta = meta_charts.get(chart_id, {})
        if not chart_id:
            chart_id = str(meta.get("id") or "")
        raw = base64.b64decode(str(block.get("data") or ""))
        frames.append(
            ChartFrame(
                chart_id=chart_id,
                symbol=str(meta.get("symbol") or ""),
                interval=str(meta.get("interval") or ""),
                group=str(meta.get("group") or ""),
                url=str(meta.get("url") or ""),
                image_bytes=raw,
                mime_type=str(block.get("mimeType") or "image/jpeg"),
            )
        )
        pending = None
    return frames


class McpClient:
    def __init__(self, url: str = DEFAULT_MCP_URL, opener=None, timeout: float = 90):
        self.url = url
        self.timeout = timeout
        self._opener = opener or urllib.request.urlopen
        self._id = 0
        self._session_id = None
        self._ready = False

    def _request(self, payload: dict) -> tuple[int, dict, str]:
        data = json.dumps(payload).encode()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": PROTOCOL,
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        req = urllib.request.Request(self.url, data=data, method="POST", headers=headers)
        try:
            with self._opener(req, timeout=self.timeout) as response:
                status = getattr(response, "status", 200)
                header_map = {k.lower(): v for k, v in dict(getattr(response, "headers", {})).items()}
                session = header_map.get("mcp-session-id")
                if session:
                    self._session_id = session
                body = response.read().decode()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:800]
            raise McpError(f"HTTP {exc.code} from Maatsii MCP: {detail}") from exc
        return status, {}, body

    def _rpc(self, method: str, params: dict | None = None, *, notify: bool = False) -> dict | None:
        self._ensure_ready(method)
        payload: dict = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        if not notify:
            self._id += 1
            payload["id"] = self._id
        _status, _headers, body = self._request(payload)
        if notify or not body.strip():
            return None
        return parse_sse_or_json(body)

    def _ensure_ready(self, method: str) -> None:
        if self._ready or method == "initialize":
            return
        self._id += 1
        init = {
            "jsonrpc": "2.0",
            "id": self._id,
            "method": "initialize",
            "params": {
                "protocolVersion": PROTOCOL,
                "capabilities": {},
                "clientInfo": {"name": "maatsii-lemonade", "version": "0.1.0"},
            },
        }
        _status, _headers, body = self._request(init)
        if body.strip():
            parse_sse_or_json(body)
        self._ready = True
        note = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self._request(note)

    def call_tool(self, name: str, arguments: dict) -> list[dict]:
        payload = self._rpc("tools/call", {"name": name, "arguments": arguments})
        if payload is None:
            raise McpError(f"{name} returned an empty body")
        return parse_tool_result(payload)

    def reading_guide(self) -> str:
        return _join_text(self.call_tool("maatsii_reading_guide", {}))

    def list_setups(self) -> dict:
        # detail=card is the documented lightweight catalog. type=ALL is the full 64.
        return _json_text(self.call_tool("maatsii_list_setups", {"detail": "card", "type": "ALL"}))

    def get_group(self, group: str, max_images: int | None = None, ids: list[str] | None = None) -> list[ChartFrame]:
        arguments: dict = {"group": group, "image_mode": "inline"}
        if max_images is not None:
            arguments["max_images"] = int(max_images)
        if ids:
            arguments["ids"] = list(ids)
        return parse_group_blocks(self.call_tool("maatsii_get_group", arguments))

    def get_chart(self, id_or_ticker: str) -> list[ChartFrame]:
        return parse_group_blocks(
            self.call_tool(
                "maatsii_get_chart",
                {"id_or_ticker": id_or_ticker, "image_mode": "inline"},
            )
        )

    def match_setup(
        self,
        vision_features: dict,
        timeframes: list[str],
        groups_read: list[str],
        max_results: int = 4,
    ) -> dict:
        arguments = {
            "vision_features": features_for_matcher(vision_features),
            "timeframes": list(timeframes),
            "groups_read": list(groups_read),
            "max_results": int(max_results),
        }
        return _json_text(self.call_tool("maatsii_match_setup", arguments))


class McpSource:
    """Live chart source. Tool arguments use the published schema names only."""

    mode = "live"

    def __init__(self, client: McpClient | None = None):
        self.client = client or McpClient()
        self._guide: str | None = None
        self._cards: list[dict] | None = None

    def reading_guide(self) -> str:
        if self._guide is None:
            self._guide = self.client.reading_guide()
        return self._guide

    def setup_cards(self) -> list[dict]:
        if self._cards is None:
            payload = self.client.list_setups()
            cards = payload.get("setups") or []
            if not isinstance(cards, list):
                raise McpError("maatsii_list_setups did not return setups")
            self._cards = cards
        return self._cards

    def charts(self, desk: str, max_charts: int) -> list[ChartFrame]:
        limit = max_charts if max_charts > 0 else None
        return self.client.get_group(desk, max_images=limit)

    def match(self, features: dict, timeframes: list[str], groups: list[str]) -> dict:
        return self.client.match_setup(features, timeframes, groups)
