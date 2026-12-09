"""Behavior tests for the local Lemonade vision chart analyst."""

from __future__ import annotations

import json
import threading
import time
import unittest
from pathlib import Path

from maatsii_lemonade.analyst import ChartAnalyst
from maatsii_lemonade.benchmark import percentile, summarize, write_reports
from maatsii_lemonade.fixture import FixtureSource, FixtureVision
from maatsii_lemonade.lemonade_client import (
    LemonadeClient,
    build_chat_body,
    parse_chat_response,
)
from maatsii_lemonade.mcp_client import (
    McpClient,
    parse_group_blocks,
    parse_sse_or_json,
    parse_tool_result,
)
from maatsii_lemonade.parse import (
    extract_json_object,
    normalize_setup_id,
    parse_vision_object,
)
from maatsii_lemonade.paths import PACKAGE_ROOT

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
LEMONADE_README = ROOT / "lemonade" / "README.md"
CONTRIBUTING = ROOT / "lemonade" / "CONTRIBUTING.md"


class ParseTests(unittest.TestCase):
    def test_extracts_fenced_json(self) -> None:
        text = """```json
{"trend": "up", "confidence": 0.5}
```"""
        self.assertEqual(extract_json_object(text)["trend"], "up")

    def test_normalize_setup_ids(self) -> None:
        self.assertEqual(normalize_setup_id("#11"), "#11")
        self.assertEqual(normalize_setup_id(19), "#19")
        self.assertEqual(normalize_setup_id("t1"), "T1")
        self.assertEqual(normalize_setup_id({"id": "#3"}), "#3")
        self.assertIsNone(normalize_setup_id(None))
        self.assertIsNone(normalize_setup_id("null"))

    def test_parse_vision_builds_match_features(self) -> None:
        parsed = parse_vision_object(
            {
                "trend": "Up",
                "regression_channel_position": "at_support",
                "matched_setup": {"id": "11", "name": "Demo fan setup A"},
                "confidence": 82,
                "dominant_bias": "long",
                "raw_vision_text": "Held the green fan.",
                "vision_features": {
                    "fan_support_test": True,
                    "pullback_to_fan": True,
                },
            }
        )
        self.assertEqual(parsed.trend, "up")
        self.assertEqual(parsed.matched_setup_id, "#11")
        self.assertEqual(parsed.confidence, 0.82)
        self.assertEqual(parsed.vision_features["dominant_bias"], "LONG")
        self.assertTrue(parsed.vision_features["fan_support_test"])
        self.assertFalse(parsed.vision_features["fan_breakout"])
        self.assertIn("green fan", parsed.vision_features["raw_vision_text"])


class McpShapeTests(unittest.TestCase):
    def test_parse_sse_tool_result(self) -> None:
        raw = (
            'event: message\n'
            'data: {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"ok"}]}}\n\n'
        )
        payload = parse_sse_or_json(raw)
        blocks = parse_tool_result(payload)
        self.assertEqual(blocks[0]["text"], "ok")

    def test_parse_group_pairs_caption_with_image(self) -> None:
        meta = {
            "group": "01 NQ",
            "charts": [
                {
                    "id": "c4",
                    "symbol": "NQ1!",
                    "interval": "15M",
                    "group": "01 NQ",
                    "url": "https://api.maatsii.com/c4.jpg?cb=test&raw=1",
                    "image": "inline",
                }
            ],
        }
        blocks = [
            {"type": "text", "text": json.dumps(meta)},
            {
                "type": "text",
                "text": "c4 | NQ1! | 15M | 01 NQ | url=https://api.maatsii.com/c4.jpg?cb=test&raw=1",
            },
            {"type": "image", "mimeType": "image/jpeg", "data": "aGVsbG8="},
        ]
        frames = parse_group_blocks(blocks)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].chart_id, "c4")
        self.assertEqual(frames[0].symbol, "NQ1!")
        self.assertEqual(frames[0].interval, "15M")
        self.assertEqual(frames[0].image_bytes, b"hello")
        self.assertEqual(frames[0].mime_type, "image/jpeg")

    def test_tool_call_uses_documented_argument_names(self) -> None:
        sent = []

        def real_opener(req, timeout=None):
            sent.append((req.full_url, json.loads(req.data.decode()) if req.data else None))
            payload = sent[-1][1]
            method = payload["method"]
            if method == "notifications/initialized":

                class Empty:
                    headers = {}
                    status = 202

                    def read(self):
                        return b""

                    def __enter__(self):
                        return self

                    def __exit__(self, *args):
                        return False

                return Empty()

            if method == "initialize":
                result = {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "serverInfo": {"name": "probe", "version": "0"},
                }
                content = None
            else:
                name = payload["params"]["name"]
                arguments = payload["params"]["arguments"]
                if name == "maatsii_get_group":
                    self.assertEqual(set(arguments), {"group", "image_mode", "max_images"})
                    text = json.dumps(
                        {
                            "group": "01 NQ",
                            "charts": [
                                {
                                    "id": "c4",
                                    "symbol": "NQ1!",
                                    "interval": "15M",
                                    "group": "01 NQ",
                                    "url": "https://api.maatsii.com/c4.jpg?raw=1&cb=x",
                                    "image": "inline",
                                }
                            ],
                        }
                    )
                    content = [
                        {"type": "text", "text": text},
                        {"type": "text", "text": "c4 | NQ1! | 15M | 01 NQ | url=https://example"},
                        {"type": "image", "mimeType": "image/jpeg", "data": "aGVsbG8="},
                    ]
                elif name == "maatsii_match_setup":
                    self.assertEqual(
                        set(arguments),
                        {"vision_features", "timeframes", "groups_read", "max_results"},
                    )
                    content = [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "best": {
                                        "id": "#11",
                                        "name": "Demo fan setup A",
                                        "fit": "strong fit",
                                    }
                                }
                            ),
                        }
                    ]
                else:
                    content = [{"type": "text", "text": "guide"}]
                result = {"content": content}

            raw = json.dumps({"jsonrpc": "2.0", "id": payload.get("id", 1), "result": result})

            class Response:
                headers = {}
                status = 200

                def read(self):
                    return raw.encode()

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

            return Response()

        client = McpClient("https://mcp.example/mcp", opener=real_opener)
        frames = client.get_group("NQ", max_images=1)
        self.assertEqual(frames[0].chart_id, "c4")
        matched = client.match_setup(
            {"dominant_bias": "LONG", "raw_vision_text": "held support"},
            ["15M"],
            ["NQ"],
        )
        self.assertEqual(matched["best"]["id"], "#11")


class LemonadeRequestTests(unittest.TestCase):
    def test_chat_body_uses_image_url_data_uri(self) -> None:
        body = build_chat_body(
            model="Gemma-4-E2B-it-GGUF",
            prompt="Read the right axis.",
            image_bytes=b"\xff\xd8\xff",
            mime_type="image/jpeg",
            response_format=True,
        )
        self.assertEqual(body["model"], "Gemma-4-E2B-it-GGUF")
        content = body["messages"][1]["content"]
        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1]["type"], "image_url")
        self.assertTrue(content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(body["response_format"], {"type": "json_object"})

    def test_parse_chat_usage(self) -> None:
        text, prompt_tokens, completion_tokens = parse_chat_response(
            {
                "choices": [{"message": {"content": '{"trend":"up"}'}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 4},
            }
        )
        self.assertIn("trend", text)
        self.assertEqual(prompt_tokens, 12)
        self.assertEqual(completion_tokens, 4)

    def test_client_retries_without_response_format(self) -> None:
        calls = []

        def opener(req, timeout=None):
            payload = json.loads(req.data.decode())
            calls.append(payload)
            if "response_format" in payload:
                raise OSError("HTTP 400 response_format")

            class Response:
                status = 200
                headers = {}

                def read(self):
                    return json.dumps(
                        {
                            "choices": [
                                {
                                    "message": {
                                        "content": json.dumps(
                                            {
                                                "trend": "down",
                                                "regression_channel_position": "at_resistance",
                                                "matched_setup": None,
                                                "confidence": 0.4,
                                                "dominant_bias": "SHORT",
                                                "raw_vision_text": "Rejected the red fan.",
                                            }
                                        )
                                    }
                                }
                            ],
                            "usage": {"prompt_tokens": 3, "completion_tokens": 5},
                        }
                    ).encode()

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

            return Response()

        # The first attempt raises before a response. Patch the client method instead.
        client = LemonadeClient(
            "http://127.0.0.1:13305/v1",
            model="Gemma-4-E2B-it-GGUF",
            opener=opener,
        )

        def post(path, payload):
            calls.append(payload)
            if len(calls) == 1:
                error = OSError("bad request")
                error.payload = b'{"error":{"message":"response_format is unsupported"}}'
                raise error
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "trend": "down",
                                    "regression_channel_position": "at_resistance",
                                    "matched_setup": None,
                                    "confidence": 0.4,
                                    "dominant_bias": "SHORT",
                                    "raw_vision_text": "Rejected the red fan.",
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 3, "completion_tokens": 5},
            }

        client._post_json = post  # type: ignore[method-assign]
        read = client.complete("Read the chart.", b"img", "image/png")
        self.assertEqual(read.trend, "down")
        self.assertEqual(read.matched_setup_id, None)
        self.assertIn("response_format", calls[0])
        self.assertNotIn("response_format", calls[1])


class FixturePipelineTests(unittest.TestCase):
    def test_end_to_end_cross_check_and_concurrency(self) -> None:
        source = FixtureSource()
        vision = FixtureVision()
        state = {"current": 0, "max": 0}
        lock = threading.Lock()
        original = vision.complete

        def wrapped(prompt, image_bytes, mime_type, chart_id):
            with lock:
                state["current"] += 1
                state["max"] = max(state["max"], state["current"])
            try:
                time.sleep(0.05)
                self.assertIn("right axis", prompt.lower())
                self.assertIn("#11", prompt)
                self.assertTrue(image_bytes)
                return original(prompt, image_bytes, mime_type, chart_id)
            finally:
                with lock:
                    state["current"] -= 1

        vision.complete = wrapped  # type: ignore[method-assign]
        analyst = ChartAnalyst(source, vision)
        report = analyst.run(desks=["NQ", "BTC"], loops=1, workers=2, max_charts=2)
        self.assertEqual(report.charts_ok, 4)
        self.assertGreaterEqual(state["max"], 2)
        by_id = {row.chart_id: row for row in report.rows}
        self.assertTrue(by_id["c4"].agreed)
        self.assertEqual(by_id["c4"].matcher_setup_id, "#11")
        self.assertFalse(by_id["c5"].agreed)
        self.assertEqual(by_id["c5"].vision_setup_id, "#3")
        self.assertEqual(by_id["c5"].matcher_setup_id, "#11")
        self.assertTrue(by_id["c71"].agreed)
        self.assertIsNone(by_id["c71"].vision_setup_id)
        self.assertEqual(by_id["c4"].symbol, "NQ1!")
        self.assertEqual(by_id["c69"].group, "13 Crypto BTC")
        guide = (PACKAGE_ROOT / "fixtures" / "reading_guide.txt").read_text(encoding="utf-8")
        self.assertNotIn("\u2014", guide)
        self.assertNotIn("\u2013", guide)

    def test_benchmark_files(self) -> None:
        source = FixtureSource()
        vision = FixtureVision()
        analyst = ChartAnalyst(source, vision)
        report = analyst.run(desks=["NQ"], loops=1, workers=1, max_charts=2)
        summary = summarize(report, hardware=source.hardware(), model=vision.model)
        self.assertEqual(summary["charts"], 2)
        self.assertEqual(summary["concurrent_desks"], 1)
        self.assertEqual(percentile([10, 20, 30, 40], 50), 20)
        self.assertEqual(percentile([10, 20, 30, 40], 95), 40)
        out = PACKAGE_ROOT / "fixtures" / "_tmp_bench"
        if out.exists():
            for child in out.iterdir():
                child.unlink()
        else:
            out.mkdir()
        paths = write_reports(summary, report, out)
        payload = json.loads(paths["json"].read_text(encoding="utf-8"))
        self.assertEqual(payload["model"], vision.model)
        self.assertIn("charts_per_minute", payload)
        csv_text = paths["csv"].read_text(encoding="utf-8")
        self.assertIn("chart_id", csv_text)
        self.assertIn("c4", csv_text)
        markdown = paths["markdown"].read_text(encoding="utf-8")
        self.assertIn("Latency p50 ms", markdown)
        self.assertIn("Tokens per second", markdown)
        self.assertNotIn("\u2014", markdown)
        self.assertNotIn("\u2013", markdown)
        for child in out.iterdir():
            child.unlink()
        out.rmdir()


class DocTests(unittest.TestCase):
    def test_new_docs_avoid_em_and_en_dashes(self) -> None:
        for path in (README, LEMONADE_README, CONTRIBUTING):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, path.name)
            self.assertNotIn("\u2013", text, path.name)
            self.assertIn("Lemonade", text)

    def test_fixture_images_exist(self) -> None:
        charts = PACKAGE_ROOT / "fixtures" / "charts"
        for name in ("c4.png", "c5.png", "c69.png", "c71.png"):
            data = (charts / name).read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG"), name)


class CliTests(unittest.TestCase):
    def test_demo_command(self) -> None:
        from maatsii_lemonade.cli import main

        out = PACKAGE_ROOT.parent / "demo-out-test"
        code = main(["demo", "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertTrue((out / "benchmark.md").is_file())
        text = (out / "benchmark.md").read_text(encoding="utf-8")
        self.assertIn("fixture", text)
        for child in out.iterdir():
            child.unlink()
        out.rmdir()


if __name__ == "__main__":
    unittest.main()
