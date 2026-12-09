"""Offline chart desks, setup cards, and a deterministic vision stub."""

from __future__ import annotations

import json

from maatsii_lemonade.mcp_client import ChartFrame
from maatsii_lemonade.parse import VisionRead, parse_vision_object
from maatsii_lemonade.paths import FIXTURES


class FixtureError(RuntimeError):
    pass


def load_manifest() -> dict:
    path = FIXTURES / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


class FixtureSource:
    mode = "fixture"

    def __init__(self, manifest: dict | None = None):
        self.manifest = manifest if manifest is not None else load_manifest()

    def reading_guide(self) -> str:
        return (FIXTURES / "reading_guide.txt").read_text(encoding="utf-8")

    def setup_cards(self) -> list[dict]:
        return list(self.manifest["setup_cards"])

    def charts(self, desk: str, max_charts: int) -> list[ChartFrame]:
        rows = self.manifest["desks"].get(desk)
        if rows is None:
            known = ", ".join(sorted(self.manifest["desks"]))
            raise FixtureError(f"fixture desk {desk} is not in the sample set ({known})")
        selected = rows if max_charts <= 0 else rows[:max_charts]
        frames = []
        for row in selected:
            image_path = FIXTURES / "charts" / row["image"]
            frames.append(
                ChartFrame(
                    chart_id=row["id"],
                    symbol=row["symbol"],
                    interval=row["interval"],
                    group=row["group"],
                    url=row["url"],
                    image_bytes=image_path.read_bytes(),
                    mime_type="image/png",
                )
            )
        return frames

    def match(self, features: dict, timeframes: list[str], groups: list[str]) -> dict:
        del features, timeframes
        # The fixture cross-check is per chart. The analyst calls match after it
        # knows the chart, via match_chart. This method is the source protocol
        # fallback and uses the first chart of the first named group.
        if not groups:
            return {"best": None, "alternates": []}
        return {"best": None, "alternates": [], "note": "use match_chart"}

    def match_chart(self, chart_id: str) -> dict:
        for rows in self.manifest["desks"].values():
            for row in rows:
                if row["id"] == chart_id:
                    return row["match"]
        return {"best": None, "alternates": []}

    def hardware(self) -> dict:
        return dict(self.manifest["hardware"])


class FixtureVision:
    """Returns the canned read for a chart id. It still requires image bytes and a prompt."""

    def __init__(self, manifest: dict | None = None):
        self.manifest = manifest if manifest is not None else load_manifest()
        self.model = str(self.manifest.get("model") or "fixture-vision")
        self.calls: list[str] = []

    def _row(self, chart_id: str) -> dict:
        for rows in self.manifest["desks"].values():
            for row in rows:
                if row["id"] == chart_id:
                    return row
        raise FixtureError(f"no fixture read for {chart_id}")

    def complete(self, prompt: str, image_bytes: bytes, mime_type: str, chart_id: str | None = None) -> VisionRead:
        del mime_type
        if not prompt or not image_bytes:
            raise FixtureError("fixture vision requires the prompt and the image bytes")
        if not chart_id:
            raise FixtureError("fixture vision requires a chart id")
        self.calls.append(chart_id)
        read = parse_vision_object(self._row(chart_id)["read"])
        read.prompt_tokens = int(self._row(chart_id).get("prompt_tokens") or 48)
        read.completion_tokens = int(self._row(chart_id).get("completion_tokens") or 24)
        return read
