"""Command line for the desk loop, the benchmark, and the recorded demo."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from maatsii_lemonade.analyst import ChartAnalyst
from maatsii_lemonade.benchmark import summarize, write_reports
from maatsii_lemonade.fixture import FixtureSource, FixtureVision
from maatsii_lemonade.lemonade_client import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    LemonadeClient,
    slim_hardware,
)
from maatsii_lemonade.mcp_client import DEFAULT_MCP_URL, McpClient, McpSource


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="maatsii-lemonade",
        description="Read Maatsii chart desks with a local Lemonade vision model.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_shared(target: argparse.ArgumentParser, *, fixture_default: bool) -> None:
        target.add_argument("--desks", default="NQ,BTC", help="Comma separated Maatsii group aliases.")
        target.add_argument("--loops", type=int, default=1, help="How many times to read every desk. Use 1 or more.")
        target.add_argument("--workers", type=int, default=0, help="Concurrent desks. 0 uses one worker per desk.")
        target.add_argument("--max-charts", type=int, default=2, help="Charts per desk. 0 means the whole group.")
        target.add_argument("--pause-seconds", type=float, default=0, help="Sleep between loops.")
        target.add_argument("--model", default=os.environ.get("LEMONADE_MODEL", DEFAULT_MODEL))
        target.add_argument("--lemonade-url", default=os.environ.get("LEMONADE_BASE_URL", DEFAULT_BASE_URL))
        target.add_argument("--api-key", default=os.environ.get("LEMONADE_API_KEY"))
        target.add_argument("--mcp-url", default=os.environ.get("MAATSII_MCP_URL", DEFAULT_MCP_URL))
        target.add_argument("--out", default="", help="Directory for benchmark.json, benchmark.csv, and benchmark.md.")
        if fixture_default:
            target.add_argument("--fixture", action="store_true", default=True)
            target.add_argument("--live", action="store_true", help="Use live Maatsii and Lemonade instead of fixtures.")
        else:
            target.add_argument("--fixture", action="store_true", help="Use offline sample charts. No network and no Lemonade process.")

    run = sub.add_parser("run", help="Read one or more desks on a loop.")
    add_shared(run, fixture_default=False)
    bench = sub.add_parser("bench", help="Read desks and write latency, throughput, and token stats.")
    add_shared(bench, fixture_default=False)
    demo = sub.add_parser("demo", help="Fixture run for a screen recording. No credentials.")
    demo.add_argument("--out", default="lemonade/demo-out")
    demo.add_argument("--desks", default="NQ,BTC")
    return parser


def _split_desks(text: str) -> list[str]:
    desks = [part.strip() for part in text.split(",") if part.strip()]
    if not desks:
        raise SystemExit("pass at least one desk alias, for example NQ,BTC")
    return desks


def _build(args, *, force_fixture: bool):
    fixture = force_fixture or bool(getattr(args, "fixture", False))
    if force_fixture:
        fixture = not bool(getattr(args, "live", False))
    if fixture:
        source = FixtureSource()
        vision = FixtureVision()
        return source, vision, source.hardware()
    source = McpSource(McpClient(args.mcp_url))
    vision = LemonadeClient(args.lemonade_url, model=args.model, api_key=args.api_key)
    hardware = slim_hardware(vision.system_info())
    return source, vision, hardware


def _print_rows(report) -> None:
    print(
        f"mode={report.mode} model={report.model} desks={','.join(report.desks)} "
        f"concurrent={report.concurrent_desks} charts_ok={report.charts_ok} "
        f"failures={report.charts_failed} elapsed_s={report.elapsed_seconds:.3f}"
    )
    for row in report.rows:
        if not row.ok:
            print(f"desk={row.desk} chart={row.chart_id} error={row.error}")
            continue
        agreed = "yes" if row.agreed else "no"
        vision_id = row.vision_setup_id or "none"
        matcher_id = row.matcher_setup_id or "none"
        print(
            f"desk={row.desk} chart={row.chart_id} symbol={row.symbol} interval={row.interval} "
            f"trend={row.trend} position={row.regression_channel_position} "
            f"setup={vision_id} matcher={matcher_id} agreed={agreed} "
            f"confidence={row.confidence:.2f} latency_ms={row.latency_ms:.1f}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "demo":
        source = FixtureSource()
        vision = FixtureVision()
        desks = _split_desks(args.desks)
        analyst = ChartAnalyst(source, vision)
        print("Maatsii Lemonade vision chart analyst")
        print("Mode: fixture. No Maatsii credentials. No Lemonade process. No cloud model calls.")
        print(f"Desks: {', '.join(desks)}. Each desk is read at the same time.")
        report = analyst.run(desks=desks, loops=1, workers=len(desks), max_charts=2)
        _print_rows(report)
        summary = summarize(report, hardware=source.hardware(), model=vision.model)
        out = Path(args.out)
        paths = write_reports(summary, report, out)
        print(f"Wrote {paths['markdown']}")
        print(f"Wrote {paths['json']}")
        print(f"Wrote {paths['csv']}")
        return 0

    fixture = bool(getattr(args, "fixture", False))
    if args.command != "demo" and not hasattr(args, "live"):
        pass
    source, vision, hardware = _build(args, force_fixture=False)
    if fixture:
        hardware = source.hardware()
    desks = _split_desks(args.desks)
    workers = args.workers if args.workers > 0 else len(desks)
    if args.loops < 1:
        print("loops must be 1 or more. For a long session, pass a large --loops and a --pause-seconds value.", file=sys.stderr)
        return 2
    analyst = ChartAnalyst(source, vision)
    try:
        report = analyst.run(
            desks=desks,
            loops=args.loops,
            workers=workers,
            max_charts=args.max_charts,
            pause_seconds=args.pause_seconds,
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("Offline path: python -m maatsii_lemonade demo", file=sys.stderr)
        return 1
    _print_rows(report)
    if args.command == "bench" or args.out:
        summary = summarize(report, hardware=hardware, model=getattr(vision, "model", args.model))
        out = Path(args.out or "lemonade/benchmark-out")
        paths = write_reports(summary, report, out)
        print(f"Wrote {paths['markdown']}")
    return 0
