"""Pull a desk of charts, read each image, cross-check the setup."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from maatsii_lemonade.mcp_client import ChartFrame
from maatsii_lemonade.parse import VisionRead, normalize_setup_id


def build_prompt(guide: str, cards: list[dict], frame: ChartFrame) -> str:
    lines = [
        guide.strip(),
        "",
        (
            f"Chart {frame.chart_id} symbol {frame.symbol} "
            f"interval {frame.interval} group {frame.group}."
        ),
        "Use the printed header for symbol and timeframe. Read the right axis.",
        "Return one JSON object with these keys:",
        "trend (up, down, sideways, or unreadable),",
        "regression_channel_position (above_eq, at_eq, below_eq, at_support, at_resistance, outside_channel, or unreadable),",
        "matched_setup ({id, name} or null),",
        "confidence (0 to 1),",
        "dominant_bias (LONG, SHORT, or ANY),",
        "raw_vision_text,",
        "vision_features (boolean flags such as fan_support_test, pullback_to_fan, green_fan_hold, fan_breakout).",
        "Setup cards:",
    ]
    for card in cards:
        lines.append(
            f"{card.get('id')} {card.get('name')} {card.get('category', '')} "
            f"{card.get('direction', '')}: {card.get('description', '')}"
        )
    return "\n".join(lines)


@dataclass
class ChartRow:
    desk: str
    chart_id: str
    symbol: str
    interval: str
    group: str
    ok: bool
    error: str = ""
    trend: str = ""
    regression_channel_position: str = ""
    vision_setup_id: str | None = None
    vision_setup_name: str | None = None
    matcher_setup_id: str | None = None
    matcher_setup_name: str | None = None
    fit: str | None = None
    agreed: bool = False
    confidence: float = 0.0
    dominant_bias: str = ""
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw_text: str = ""

    def as_dict(self) -> dict:
        return {
            "desk": self.desk,
            "chart_id": self.chart_id,
            "symbol": self.symbol,
            "interval": self.interval,
            "group": self.group,
            "ok": self.ok,
            "error": self.error,
            "trend": self.trend,
            "regression_channel_position": self.regression_channel_position,
            "vision_setup_id": self.vision_setup_id,
            "vision_setup_name": self.vision_setup_name,
            "matcher_setup_id": self.matcher_setup_id,
            "matcher_setup_name": self.matcher_setup_name,
            "fit": self.fit,
            "agreed": self.agreed,
            "confidence": self.confidence,
            "dominant_bias": self.dominant_bias,
            "latency_ms": round(self.latency_ms, 3),
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "raw_text": self.raw_text,
        }


@dataclass
class RunReport:
    mode: str
    model: str
    loops: int
    desks: list[str]
    concurrent_desks: int
    elapsed_seconds: float
    rows: list[ChartRow] = field(default_factory=list)

    @property
    def charts_ok(self) -> int:
        return sum(1 for row in self.rows if row.ok)

    @property
    def charts_failed(self) -> int:
        return sum(1 for row in self.rows if not row.ok)

    @property
    def desk_count(self) -> int:
        return len(self.desks)


def _matcher_best(payload: dict) -> tuple[str | None, str | None, str | None]:
    best = payload.get("best") if isinstance(payload, dict) else None
    if not isinstance(best, dict):
        return None, None, None
    return (
        normalize_setup_id(best.get("id")),
        None if best.get("name") is None else str(best.get("name")),
        None if best.get("fit") is None else str(best.get("fit")),
    )


def _read_frame(source, vision, desk: str, frame: ChartFrame, guide: str, cards: list[dict]) -> ChartRow:
    started = time.perf_counter()
    try:
        prompt = build_prompt(guide, cards, frame)
        read: VisionRead = vision.complete(prompt, frame.image_bytes, frame.mime_type, frame.chart_id)
        if hasattr(source, "match_chart"):
            payload = source.match_chart(frame.chart_id)
        else:
            payload = source.match(read.vision_features, [frame.interval], [desk])
        matcher_id, matcher_name, fit = _matcher_best(payload)
        latency_ms = (time.perf_counter() - started) * 1000
        return ChartRow(
            desk=desk,
            chart_id=frame.chart_id,
            symbol=frame.symbol,
            interval=frame.interval,
            group=frame.group,
            ok=True,
            trend=read.trend,
            regression_channel_position=read.regression_channel_position,
            vision_setup_id=read.matched_setup_id,
            vision_setup_name=read.matched_setup_name,
            matcher_setup_id=matcher_id,
            matcher_setup_name=matcher_name,
            fit=fit,
            agreed=read.matched_setup_id == matcher_id,
            confidence=read.confidence,
            dominant_bias=read.dominant_bias,
            latency_ms=latency_ms,
            prompt_tokens=read.prompt_tokens,
            completion_tokens=read.completion_tokens,
            raw_text=read.raw_text,
        )
    except Exception as exc:  # one bad chart must not stop the desk loop
        latency_ms = (time.perf_counter() - started) * 1000
        return ChartRow(
            desk=desk,
            chart_id=frame.chart_id,
            symbol=frame.symbol,
            interval=frame.interval,
            group=frame.group,
            ok=False,
            error=str(exc),
            latency_ms=latency_ms,
        )


def _read_desk(source, vision, desk: str, guide: str, cards: list[dict], max_charts: int) -> list[ChartRow]:
    frames = source.charts(desk, max_charts)
    return [_read_frame(source, vision, desk, frame, guide, cards) for frame in frames]


class ChartAnalyst:
    def __init__(self, source, vision):
        self.source = source
        self.vision = vision

    def run(self, desks: list[str], loops: int = 1, workers: int = 1, max_charts: int = 2, pause_seconds: float = 0) -> RunReport:
        if loops < 1:
            raise ValueError("loops must be at least 1 for a finite run")
        guide = self.source.reading_guide()
        cards = self.source.setup_cards()
        workers = max(1, min(workers, len(desks) or 1))
        started = time.perf_counter()
        rows: list[ChartRow] = []
        for loop_index in range(loops):
            if loop_index and pause_seconds:
                time.sleep(pause_seconds)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_read_desk, self.source, self.vision, desk, guide, cards, max_charts)
                    for desk in desks
                ]
                for future in as_completed(futures):
                    rows.extend(future.result())
        elapsed = time.perf_counter() - started
        return RunReport(
            mode=getattr(self.source, "mode", "live"),
            model=getattr(self.vision, "model", ""),
            loops=loops,
            desks=list(desks),
            concurrent_desks=workers,
            elapsed_seconds=elapsed,
            rows=rows,
        )
