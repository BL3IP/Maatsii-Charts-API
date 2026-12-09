"""Parse model JSON and Maatsii setup ids. Fields follow the live tool schemas."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

# Boolean flags accepted by maatsii_match_setup vision_features.
# Source: maatsii_get_concept("vision features"), checked 2026-12-09.
VISION_FLAGS = (
    "fan_support_test",
    "fan_resistance_test",
    "pullback_to_fan",
    "green_fan_hold",
    "red_fan_rejection",
    "tick_absorption",
    "stoprun_sweep",
    "liquidity_sweep",
    "fan_breakout",
    "mean_reversion",
    "mtf_squeeze",
    "pin_bar",
    "volume_spike",
)

TRENDS = ("up", "down", "sideways", "unreadable")
CHANNEL_POSITIONS = (
    "above_eq",
    "at_eq",
    "below_eq",
    "at_support",
    "at_resistance",
    "outside_channel",
    "unreadable",
)


class VisionParseError(ValueError):
    """The vision model did not return the required JSON object."""


@dataclass
class VisionRead:
    trend: str
    regression_channel_position: str
    matched_setup_id: str | None
    matched_setup_name: str | None
    confidence: float
    dominant_bias: str
    vision_features: dict
    raw_text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    notes: str = ""
    extra: dict = field(default_factory=dict)


def extract_json_object(text: str) -> dict:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        value = None
    if isinstance(value, dict):
        return value
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start >= 0 and end > start:
        value = json.loads(stripped[start : end + 1])
        if isinstance(value, dict):
            return value
    raise VisionParseError("model did not return a JSON object")


def normalize_setup_id(value) -> str | None:
    """Normalize ids the way maatsii_get_setup accepts them: #19, 19, T1, t1."""
    if isinstance(value, dict):
        value = value.get("id")
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in {"", "null", "none"}:
        return None
    if text.startswith("#"):
        rest = text[1:].strip()
        if rest[:1].upper() == "T" and rest[1:].isdigit():
            return "T" + str(int(rest[1:]))
        if rest.isdigit():
            return f"#{int(rest)}"
        return "#" + rest
    if text[:1].upper() == "T" and text[1:].isdigit():
        return "T" + str(int(text[1:]))
    if text.isdigit():
        return f"#{int(text)}"
    return text


def _confidence(value) -> float:
    number = float(value)
    if number > 1:
        number = number / 100.0
    if number < 0 or number > 1:
        raise VisionParseError("confidence must be between 0 and 1")
    return number


def _bias(value: str) -> str:
    text = (value or "ANY").strip().upper()
    if text not in {"LONG", "SHORT", "ANY"}:
        return "ANY"
    return text


def parse_vision_object(obj: dict) -> VisionRead:
    if "trend" not in obj or "regression_channel_position" not in obj:
        raise VisionParseError("trend and regression_channel_position are required")
    if "confidence" not in obj:
        raise VisionParseError("confidence is required")
    trend = str(obj["trend"]).strip().lower()
    position = str(obj["regression_channel_position"]).strip().lower()
    raw_features = obj.get("vision_features")
    if not isinstance(raw_features, dict):
        raw_features = {}
    features: dict = {}
    for flag in VISION_FLAGS:
        features[flag] = bool(raw_features.get(flag, obj.get(flag, False)))
    features["dominant_bias"] = _bias(
        str(obj.get("dominant_bias") or raw_features.get("dominant_bias") or "ANY")
    )
    raw_text = str(obj.get("raw_vision_text") or raw_features.get("raw_vision_text") or "")
    features["raw_vision_text"] = raw_text
    conditions = obj.get("conditions", raw_features.get("conditions", []))
    if not isinstance(conditions, list):
        conditions = []
    features["conditions"] = [str(item) for item in conditions]
    setup = obj.get("matched_setup")
    setup_name = None
    if isinstance(setup, dict):
        setup_name = setup.get("name")
        if setup_name is not None:
            setup_name = str(setup_name)
    return VisionRead(
        trend=trend,
        regression_channel_position=position,
        matched_setup_id=normalize_setup_id(setup),
        matched_setup_name=setup_name,
        confidence=_confidence(obj["confidence"]),
        dominant_bias=features["dominant_bias"],
        vision_features=features,
        raw_text=raw_text,
        notes=str(obj.get("notes") or ""),
    )


def features_for_matcher(features: dict) -> dict:
    """Drop nothing the matcher documents. Extra human keys stay out."""
    payload = {flag: bool(features.get(flag, False)) for flag in VISION_FLAGS}
    payload["dominant_bias"] = _bias(str(features.get("dominant_bias") or "ANY"))
    payload["raw_vision_text"] = str(features.get("raw_vision_text") or "")
    conditions = features.get("conditions") or []
    if isinstance(conditions, list) and conditions:
        payload["conditions"] = [str(item) for item in conditions]
    return payload
