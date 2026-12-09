"""OpenAI-compatible client for a local AMD Lemonade server.

Docs checked 2026-12-09 against lemonade-sdk/lemonade main:
POST /v1/chat/completions on port 13305.
Vision input is a content array of text plus image_url data URLs.
GET /v1/system-info reports hardware. GET /v1/health reports the server version.
Models with the vision label accept images. Gemma-4-E2B-it-GGUF is a current hot vision model.
The docs image example uses Qwen3.5-0.8B-GGUF.
"""

from __future__ import annotations

import base64
import json
import platform
import urllib.error
import urllib.request

from maatsii_lemonade.parse import VisionRead, extract_json_object, parse_vision_object

DEFAULT_BASE_URL = "http://localhost:13305/v1"
DEFAULT_MODEL = "Gemma-4-E2B-it-GGUF"
# Documented image-input example in docs/api/openai.md. Small enough to smoke-test.
SMALL_VISION_MODEL = "Qwen3.5-0.8B-GGUF"
# Catalog entry whose name and recipe target Strix Halo (gfx1151) and carries the vision label.
STRIX_VISION_MODEL = "Qwen3.8-27B-ROCmFP4-STRIX-MTP"

SYSTEM_PROMPT = (
    "You read one Maatsii LinReg chart image. "
    "Reply with one JSON object and no other text. "
    "Read prices only from the right axis. "
    "The black last-price tag equals the header Close. "
    "Fan labels are a timeframe plus R, S, or EQ. "
    "Do not invent a price that is not printed. "
    "matched_setup.id uses the catalog form such as #11 or T1, or null when no setup fits."
)


class LemonadeError(RuntimeError):
    """The local Lemonade server could not complete the request."""


def build_chat_body(
    *,
    model: str,
    prompt: str,
    image_bytes: bytes,
    mime_type: str,
    response_format: bool,
) -> dict:
    encoded = base64.b64encode(image_bytes).decode("ascii")
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{encoded}"},
                    },
                ],
            },
        ],
    }
    if response_format:
        body["response_format"] = {"type": "json_object"}
    return body


def parse_chat_response(payload: dict) -> tuple[str, int, int]:
    choices = payload.get("choices") or []
    if not choices:
        raise LemonadeError("Lemonade response had no choices")
    message = choices[0].get("message") or {}
    content = message.get("content") or ""
    if isinstance(content, list):
        texts = []
        for part in content:
            if isinstance(part, dict):
                texts.append(str(part.get("text") or ""))
            else:
                texts.append(str(part))
        content = "".join(texts)
    usage = payload.get("usage") or {}
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or 0)
    return str(content), prompt_tokens, completion_tokens


def host_hardware() -> dict:
    processor = platform.processor() or platform.machine()
    memory = ""
    try:
        text = open("/proc/meminfo", encoding="utf-8").read()
        for line in text.splitlines():
            if line.startswith("MemTotal:"):
                memory = line.split(":", 1)[1].strip()
                break
    except OSError:
        memory = ""
    cpu_model = processor
    try:
        cpuinfo = open("/proc/cpuinfo", encoding="utf-8").read()
        for line in cpuinfo.splitlines():
            if line.lower().startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "source": "host",
        "OS Version": platform.platform(),
        "Processor": cpu_model,
        "Physical Memory": memory,
        "devices": {"amd_gpu": []},
    }


def slim_hardware(info: dict) -> dict:
    devices = info.get("devices") or {}
    gpus = devices.get("amd_gpu") or []
    gpu_name = ""
    gpu_family = ""
    if isinstance(gpus, list) and gpus and isinstance(gpus[0], dict):
        gpu_name = str(gpus[0].get("name") or "")
        gpu_family = str(gpus[0].get("family") or "")
    npu = devices.get("amd_npu") or {}
    npu_name = ""
    if isinstance(npu, dict) and npu.get("available"):
        npu_name = str(npu.get("name") or "")
    return {
        "source": info.get("source") or "lemonade",
        "os_version": info.get("OS Version") or "",
        "processor": info.get("Processor") or "",
        "physical_memory": info.get("Physical Memory") or "",
        "gpu": gpu_name,
        "gpu_family": gpu_family,
        "npu": npu_name,
        "lemonade_version": info.get("lemonade_version") or "",
    }


class LemonadeClient:
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        api_key: str | None = None,
        opener=None,
        timeout: float = 180,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self._opener = opener or urllib.request.urlopen

    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _url(self, path: str) -> str:
        if path.startswith("http"):
            return path
        return self.base_url + "/" + path.lstrip("/")

    def _post_json(self, path: str, payload: dict) -> dict:
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            self._url(path),
            data=data,
            method="POST",
            headers=self._headers(),
        )
        return self._read(req)

    def _get_json(self, path: str) -> dict:
        req = urllib.request.Request(self._url(path), method="GET", headers=self._headers())
        return self._read(req)

    def _read(self, req) -> dict:
        try:
            with self._opener(req, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            error = OSError(f"HTTP {exc.code} {payload.decode(errors='replace')[:500]}")
            error.payload = payload  # type: ignore[attr-defined]
            raise error from exc
        except OSError as exc:
            if not hasattr(exc, "payload"):
                exc.payload = str(exc).encode()  # type: ignore[attr-defined]
            raise
        if not raw:
            return {}
        value = json.loads(raw.decode())
        if not isinstance(value, dict):
            raise LemonadeError("Lemonade response was not a JSON object")
        return value

    def health(self) -> dict:
        return self._get_json("/health")

    def system_info(self) -> dict:
        try:
            info = self._get_json("/system-info")
        except OSError:
            info = host_hardware()
        else:
            info = dict(info)
            info["source"] = "lemonade"
            try:
                health = self.health()
                info["lemonade_version"] = health.get("version") or ""
            except OSError:
                info["lemonade_version"] = ""
        return info

    def complete(self, prompt: str, image_bytes: bytes, mime_type: str, chart_id: str | None = None) -> VisionRead:
        del chart_id
        body = build_chat_body(
            model=self.model,
            prompt=prompt,
            image_bytes=image_bytes,
            mime_type=mime_type,
            response_format=True,
        )
        try:
            payload = self._post_json("/chat/completions", body)
        except OSError as exc:
            blob = str(exc)
            extra = getattr(exc, "payload", b"")
            if isinstance(extra, bytes):
                blob += extra.decode(errors="replace")
            else:
                blob += str(extra)
            if "response_format" not in blob:
                raise LemonadeError(blob) from exc
            body = build_chat_body(
                model=self.model,
                prompt=prompt,
                image_bytes=image_bytes,
                mime_type=mime_type,
                response_format=False,
            )
            try:
                payload = self._post_json("/chat/completions", body)
            except OSError as second:
                raise LemonadeError(str(second)) from second
        text, prompt_tokens, completion_tokens = parse_chat_response(payload)
        read = parse_vision_object(extract_json_object(text))
        read.prompt_tokens = prompt_tokens
        read.completion_tokens = completion_tokens
        return read
