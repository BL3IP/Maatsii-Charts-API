"""Benchmark math and CSV, JSON, and Markdown writers."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from maatsii_lemonade.analyst import RunReport


def percentile(values: list[float], p: float):
    if not values:
        return None
    ordered = sorted(values)
    rank = math.ceil((p / 100.0) * len(ordered)) - 1
    rank = max(0, min(rank, len(ordered) - 1))
    return ordered[rank]


def summarize(report: RunReport, hardware: dict, model: str | None = None) -> dict:
    ok = [row for row in report.rows if row.ok]
    latencies = [row.latency_ms for row in ok]
    prompt_tokens = sum(row.prompt_tokens for row in ok)
    completion_tokens = sum(row.completion_tokens for row in ok)
    elapsed = report.elapsed_seconds if report.elapsed_seconds > 0 else 1e-9
    charts = len(ok)
    return {
        "mode": report.mode,
        "model": model or report.model,
        "hardware": hardware,
        "desks": report.desks,
        "desk_count": report.desk_count,
        "concurrent_desks": report.concurrent_desks,
        "loops": report.loops,
        "charts": charts,
        "failures": report.charts_failed,
        "elapsed_seconds": round(elapsed, 6),
        "charts_per_minute": round(charts / elapsed * 60, 3),
        "latency_p50_ms": None if percentile(latencies, 50) is None else round(percentile(latencies, 50), 3),
        "latency_p95_ms": None if percentile(latencies, 95) is None else round(percentile(latencies, 95), 3),
        "tokens_per_second": round(completion_tokens / elapsed, 3),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
    }


def _fmt(value) -> str:
    if value is None or value == "":
        return "n/a"
    return str(value)


def render_markdown(summary: dict) -> str:
    hardware = summary.get("hardware") or {}
    lines = [
        "# Benchmark",
        "",
        f"Mode: {_fmt(summary.get('mode'))}",
        f"Model: {_fmt(summary.get('model'))}",
        f"Lemonade version: {_fmt(hardware.get('lemonade_version'))}",
        f"Processor: {_fmt(hardware.get('processor') or hardware.get('Processor'))}",
        f"GPU: {_fmt(hardware.get('gpu'))}",
        f"GPU family: {_fmt(hardware.get('gpu_family'))}",
        f"NPU: {_fmt(hardware.get('npu'))}",
        f"Memory: {_fmt(hardware.get('physical_memory') or hardware.get('Physical Memory'))}",
        f"OS: {_fmt(hardware.get('os_version') or hardware.get('OS Version'))}",
        f"Desks: {_fmt(summary.get('desk_count'))} ({', '.join(summary.get('desks') or [])})",
        f"Concurrent desks: {_fmt(summary.get('concurrent_desks'))}",
        f"Loops: {_fmt(summary.get('loops'))}",
        f"Charts: {_fmt(summary.get('charts'))}",
        f"Failures: {_fmt(summary.get('failures'))}",
        f"Elapsed seconds: {_fmt(summary.get('elapsed_seconds'))}",
        f"Charts per minute: {_fmt(summary.get('charts_per_minute'))}",
        f"Latency p50 ms: {_fmt(summary.get('latency_p50_ms'))}",
        f"Latency p95 ms: {_fmt(summary.get('latency_p95_ms'))}",
        f"Tokens per second: {_fmt(summary.get('tokens_per_second'))}",
        f"Prompt tokens: {_fmt(summary.get('prompt_tokens'))}",
        f"Completion tokens: {_fmt(summary.get('completion_tokens'))}",
        "",
        "Fixture mode times a local stub. Live mode times Lemonade plus the Maatsii cross-check.",
        "",
    ]
    return "\n".join(lines)


def write_reports(summary: dict, report: RunReport, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = dict(summary)
    payload["rows"] = [row.as_dict() for row in report.rows]
    json_path = out_dir / "benchmark.json"
    csv_path = out_dir / "benchmark.csv"
    md_path = out_dir / "benchmark.md"
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    fieldnames = [
        "desk",
        "chart_id",
        "symbol",
        "interval",
        "group",
        "ok",
        "trend",
        "regression_channel_position",
        "vision_setup_id",
        "matcher_setup_id",
        "agreed",
        "fit",
        "confidence",
        "latency_ms",
        "prompt_tokens",
        "completion_tokens",
        "error",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in report.rows:
            writer.writerow(row.as_dict())
    md_path.write_text(render_markdown(summary), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": md_path}
