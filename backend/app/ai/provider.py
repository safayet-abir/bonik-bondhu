"""LLM adapter (AI doc §2.2; SUG-47). The ONLY module that talks to an LLM
vendor. Gemini and Groq both offer an OpenAI-compatible chat API, so one
small httpx client serves both — no vendor SDK. Prompts, schemas and tool
definitions stay vendor-neutral.

Order: LLM_PROVIDER first, then every other configured vendor as a fallback
(groq -> nvidia -> gemini) for every feature; receipt photos use each vendor's
vision model.
LLM_PROVIDER=none, or no key -> no providers -> every caller uses its
non-AI path. API keys are never logged or returned."""
from __future__ import annotations

import base64
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field, replace

import httpx

from ..config import get_settings

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GROQ_URL = "https://api.groq.com/openai/v1"
NVIDIA_URL = "https://integrate.api.nvidia.com/v1"
log = logging.getLogger("bonik.ai.provider")
# A request keeps its database connection while it waits for a vendor. At most six may wait at once, so a busy AI
# can never use up the connections the rest of the app needs; the seventh gets the non-AI path (SUG-86).
_slots = threading.BoundedSemaphore(6)


class AIUnavailable(Exception):
    """Timeout, network/HTTP error, provider quota (429) or an unreadable response."""


@dataclass
class Reply:
    text: str
    tool_calls: list[dict]  # [{"id", "name", "arguments": dict}]
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int = 0
    # The provider's own assistant message, sent back unchanged in the next round: Gemini rejects
    # (400) tool calls that lose their `extra_content.google.thought_signature`.
    assistant_message: dict | None = None


@dataclass
class Provider:
    name: str
    url: str
    key: str = field(repr=False)
    model: str = ""
    timeout: float = 20
    extra: dict = field(default_factory=dict)  # vendor-specific body fields

    def chat(self, messages: list[dict], tools: list[dict] | None = None, max_tokens: int = 1500) -> Reply:
        body: dict = {"model": self.model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.2,
                      **self.extra}
        if tools:
            body["tools"] = tools
        start = time.monotonic()
        if not _slots.acquire(timeout=2):
            raise AIUnavailable("busy")
        try:
            r = httpx.post(f"{self.url}/chat/completions", json=body, timeout=self.timeout,
                           # a local own-model server has no key; httpx refuses an empty "Bearer "
                           headers={"Authorization": f"Bearer {self.key}"} if self.key else {})
        except httpx.HTTPError as exc:
            log.warning("ai provider failed", extra={"provider": self.name, "model": self.model,
                                                     "status": type(exc).__name__})
            raise AIUnavailable(type(exc).__name__) from None
        finally:
            _slots.release()
        if r.status_code != 200:
            # status code only (never the body, key or prompt): shows in the host log why a vendor is down
            log.warning("ai provider failed", extra={"provider": self.name, "model": self.model,
                                                     "status": r.status_code, "error_status": error_status(r)})
            raise AIUnavailable(f"http_{r.status_code}")
        try:
            data = r.json()
            msg = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise AIUnavailable("bad_response") from None
        calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            calls.append({"id": tc.get("id") or fn.get("name", ""), "name": fn.get("name", ""),
                          "arguments": args if isinstance(args, dict) else {}})
        usage = data.get("usage") or {}
        return Reply(text=msg.get("content") or "", tool_calls=calls, provider=self.name, model=self.model,
                     input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"),
                     latency_ms=int((time.monotonic() - start) * 1000),
                     assistant_message={"role": "assistant", "content": msg.get("content"),
                                        "tool_calls": msg["tool_calls"]} if calls else None)


_CATEGORY = re.compile(r"[A-Za-z_]{1,40}")


def error_status(r: httpx.Response) -> str | None:
    """The vendor's error category only (Gemini `INVALID_ARGUMENT`, Groq `model_not_found`) — never the
    message or body, which may quote the request."""
    try:
        body = r.json()
        err = (body[0] if isinstance(body, list) else body)["error"]
        value = err.get("status") or err.get("code") or err.get("type")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None
    return value if isinstance(value, str) and _CATEGORY.fullmatch(value) else None


def providers(feature: str) -> list[Provider]:
    """Providers to try, in order, for `feature` (empty list = AI is off)."""
    s = get_settings()
    if s.LLM_PROVIDER == "none":
        return []
    vision = feature == "receipt_extraction"
    small = feature in ("question_pick", "purpose_parse")  # one short JSON answer: small model, little thinking (SUG-87)
    gemini = Provider("gemini", GEMINI_URL, s.GEMINI_API_KEY, s.LLM_VISION_MODEL if vision else s.LLM_MODEL,
                      s.LLM_TIMEOUT_SECONDS) if s.GEMINI_API_KEY else None
    groq = Provider("groq", GROQ_URL, s.GROQ_API_KEY,
                    s.GROQ_VISION_MODEL if vision else s.GROQ_SMALL_MODEL if small else s.GROQ_MODEL, s.LLM_TIMEOUT_SECONDS,
                    {"reasoning_effort": "low"} if small and "gpt-oss" in s.GROQ_SMALL_MODEL else {}) if s.GROQ_API_KEY else None
    # NIM models "think" first; with thinking on they spent the whole token budget and returned no answer
    # (6 Dec 2026 test). Longer timeout: one 40-headline news batch took 17 s.
    nvidia = Provider("nvidia", NVIDIA_URL, s.NVIDIA_API_KEY, s.NVIDIA_VISION_MODEL if vision else s.NVIDIA_MODEL,
                      s.LLM_TIMEOUT_SECONDS if feature in ("advisor", "question_pick") else max(s.LLM_TIMEOUT_SECONDS, 45),  # a person is waiting
                      {"chat_template_kwargs": {"enable_thinking": False}}) \
        if s.NVIDIA_API_KEY else None
    by_name = {"groq": groq, "nvidia": nvidia, "gemini": gemini}
    order = [s.LLM_PROVIDER] + [n for n in ("groq", "nvidia", "gemini") if n != s.LLM_PROVIDER]
    # Our own model (SUG-73/74) answers the advisor first; the vendors stay behind it. A sleeping Space may be slow.
    own = [Provider("own", s.OWN_AI_URL.rstrip("/"), s.OWN_AI_KEY, s.OWN_AI_MODEL, max(s.LLM_TIMEOUT_SECONDS, 45),
                    {"chat_template_kwargs": {"enable_thinking": False}})] \
        if feature == "advisor" and s.OWN_AI_URL else []
    plist = own + [by_name[n] for n in order if by_name[n] is not None]
    if small and groq and s.GROQ_SMALL_MODEL != s.GROQ_MODEL:  # small model's quota used up: the large one is right more often here than the next vendor (SUG-88)
        plist.insert(plist.index(groq) + 1, replace(groq, model=s.GROQ_MODEL, extra={"reasoning_effort": "low"} if "gpt-oss" in s.GROQ_MODEL else {}))
    return plist


def image_part(data: bytes, mime: str) -> dict:
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}}


def json_object(text: str) -> dict:
    """The {...} block of a model reply (models sometimes add prose or ```json fences)."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object")
    raw = text[start:end + 1]
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        # E2 run: Gemini sometimes writes a broken "\u…" escape inside Bangla text; keep such a
        # backslash as a literal character instead of losing the whole (otherwise valid) answer.
        value = json.loads(re.sub(r'\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})', r"\\\\", raw))
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value
