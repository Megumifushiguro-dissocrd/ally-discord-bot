"""Shared Gemini service: one model, many endpoints, limits and live stats.

Every AI feature (chat, tasks, AI tools) goes through AIService so that:
  * only gemini-3.1-flash-lite is used,
  * API keys and endpoints rotate from ai.txt (Endpoint / 2Endpoint / 3Endpoint /
    4Endpoint blocks, 11 key slots each) with automatic failover on quota errors,
  * the bot personality comes from systemprompt.txt (editable without restart),
  * each user has minute + daily limits,
  * users are pinged with a clear "AI API is not working" message on limits/errors.

ai.txt example (empty slots are skipped, lines can be deleted freely):

    Endpoint:
    api: AIzaSy...
    api1: AIzaSy...

    2Endpoint: https://generativelanguage.googleapis.com
    api: AIzaSy...
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from collections import deque
from typing import Any

import discord
from google import genai
from google.genai import types

import emoji as E
from utils import error_embed

MODEL = "gemini-3.1-flash-lite"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AI_CONFIG_FILE = os.path.join(BASE_DIR, "ai.txt")
SYSTEM_PROMPT_FILE = os.path.join(BASE_DIR, "systemprompt.txt")

DEFAULT_ENDPOINT = "https://generativelanguage.googleapis.com"
DEFAULT_SYSTEM = (
    "You are Ally, a friendly and helpful Discord bot. "
    "Answer clearly and accurately, keep it reasonably concise, and use short paragraphs or bullet points."
)

USER_AGENT = "NeoSearchEngine1.0/MozillaAndroind+11.9"

# "Endpoint:", "2Endpoint:", "Endpoint 2:", "3 endpoint:" ... all open a new block.
ENDPOINT_RE = re.compile(r"^(?:(\d+)\s*endpoint|endpoint\s*(\d+)?)\s*:\s*(.*)$", re.IGNORECASE)
# "api:", "api1:", ... "api0:" — up to 11 key slots per endpoint.
KEY_RE = re.compile(r"^api\d{0,2}\s*:\s*(.*)$", re.IGNORECASE)


def _clean_value(raw: str) -> str:
    value = (raw or "").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        value = value[1:-1].strip()
    return value


def load_ai_endpoints(path: str | None = None) -> list[dict[str, Any]]:
    """Parse ai.txt into [{"url": str, "keys": [str, ...]}, ...].

    Missing/blank files simply return an empty list — callers fall back to
    the GEMINI_API_KEY environment variable. Empty key slots and whole
    endpoints without keys are skipped, so users can delete lines freely.
    """
    path = path or AI_CONFIG_FILE
    endpoints: list[dict[str, Any]] = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return endpoints

    current: dict[str, Any] | None = None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = ENDPOINT_RE.match(stripped)
        if match:
            url = _clean_value(match.group(3) or "") or DEFAULT_ENDPOINT
            current = {"url": url, "keys": []}
            endpoints.append(current)
            continue
        match = KEY_RE.match(stripped)
        if match and current is not None:
            key = _clean_value(match.group(1) or "")
            if key:
                current["keys"].append(key)
    return [ep for ep in endpoints if ep["keys"]] or endpoints


def ai_keys_configured(path: str | None = None) -> bool:
    """True when ai.txt holds at least one non-empty API key."""
    return any(ep["keys"] for ep in load_ai_endpoints(path))


_system_prompt_cache: tuple[float, str] | None = None


def load_system_prompt(path: str | None = None) -> str:
    """Read systemprompt.txt (cached by mtime). Falls back to DEFAULT_SYSTEM.

    Lines starting with # are comments. Edits apply to the next AI message.
    """
    global _system_prompt_cache
    path = path or SYSTEM_PROMPT_FILE
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return DEFAULT_SYSTEM
    if _system_prompt_cache is not None and _system_prompt_cache[0] == mtime:
        return _system_prompt_cache[1] or DEFAULT_SYSTEM
    try:
        with open(path, encoding="utf-8") as f:
            text = "\n".join(
                line for line in f.read().splitlines() if not line.strip().startswith("#")
            ).strip()
    except OSError:
        return DEFAULT_SYSTEM
    _system_prompt_cache = (mtime, text)
    return text or DEFAULT_SYSTEM


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.getenv(name, "") or default))
    except ValueError:
        return default


# Defaults are intentionally generous for a small server but still protect the API key.
USER_LIMIT = _env_int("AI_USER_LIMIT", 8)          # requests per rolling window
USER_WINDOW = _env_int("AI_USER_WINDOW", 60)       # seconds
USER_DAILY_LIMIT = _env_int("AI_USER_DAILY_LIMIT", 150)  # per UTC day
MAX_CONCURRENCY = _env_int("AI_CONCURRENCY", 2)
API_COOLDOWN = _env_int("AI_QUOTA_COOLDOWN", 60)   # seconds after quota/rate-limit
REQUEST_TIMEOUT = _env_int("AI_REQUEST_TIMEOUT", 25)
MAX_ATTEMPTS = _env_int("AI_MAX_ATTEMPTS", 2)

QUOTA_MARKERS = (
    "resource_exhausted",
    "exceeded your current quota",
    "quota",
    "rate limit",
    "rate_limit",
    "too many requests",
    "429",
    "billing",
)


class AIError(Exception):
    """Base class for AI failures that should be shown to the user."""


class AIUserLimit(AIError):
    """The invoking user hit their personal AI limit."""

    def __init__(self, scope: str, retry_after: float, limit: int) -> None:
        self.scope = scope  # "minute" | "daily"
        self.retry_after = max(1.0, float(retry_after))
        self.limit = limit
        super().__init__(f"User {scope} limit reached ({limit})")


class AIQuotaExceeded(AIError):
    """Gemini quota / rate limit was hit and the API is cooling down."""

    def __init__(self, retry_after: float, detail: str = "") -> None:
        self.retry_after = max(1.0, float(retry_after))
        self.detail = detail
        super().__init__("Gemini quota/rate limit reached")


class AIUnavailable(AIError):
    """Gemini could not produce an answer (network, timeout, empty reply...)."""

    def __init__(self, detail: str = "") -> None:
        self.detail = detail
        super().__init__(detail or "Gemini is unavailable")


def _is_quota_error(exc: Exception) -> bool:
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(marker in text for marker in QUOTA_MARKERS)


def _seconds_until_utc_midnight(now: float | None = None) -> float:
    now = time.time() if now is None else now
    day = int(now // 86400)
    return max(1.0, (day + 1) * 86400 - now)


class AIService:
    """Async facade around google-genai with endpoint rotation and limits."""

    def __init__(self, api_key: str) -> None:
        self.api_key = (api_key or "").strip()
        self.endpoints = load_ai_endpoints()
        # Flatten (endpoint url, key) pairs; fall back to the env/file key.
        self._pairs: list[tuple[str, str]] = [
            (ep["url"], key) for ep in self.endpoints for key in ep["keys"]
        ]
        if not self._pairs and self.api_key:
            self._pairs = [(DEFAULT_ENDPOINT, self.api_key)]
        self._clients: dict[int, genai.Client] = {}
        self._pair_index = 0
        self._pair_down: dict[int, float] = {}
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        self._windows: dict[int, deque[float]] = {}
        self._daily: dict[int, list[Any]] = {}  # user_id -> [utc_day, count]
        self._down_until: float = 0.0
        self._last_users: dict[int, float] = {}
        self.stats: dict[str, Any] = {
            "model": MODEL,
            "requests": 0,
            "success": 0,
            "failures": 0,
            "user_limit_hits": 0,
            "quota_hits": 0,
            "unavailable": 0,
            "last_latency_ms": None,
            "last_error": None,
            "user_limit": USER_LIMIT,
            "user_window": USER_WINDOW,
            "user_daily_limit": USER_DAILY_LIMIT,
            "quota_cooldown": API_COOLDOWN,
            "endpoints": len(self.endpoints),
            "keys": len(self._pairs),
        }

    # ---- endpoint rotation -------------------------------------------------
    @property
    def system_prompt(self) -> str:
        return load_system_prompt()

    def _client(self, index: int) -> genai.Client:
        client = self._clients.get(index)
        if client is None:
            url, key = self._pairs[index]
            client = genai.Client(api_key=key, http_options=types.HttpOptions(base_url=url))
            self._clients[index] = client
        return client

    def _next_pair(self) -> int | None:
        """Round-robin the next (endpoint, key) pair that is not cooling down."""
        now = time.time()
        total = len(self._pairs)
        for offset in range(total):
            index = (self._pair_index + offset) % total
            if self._pair_down.get(index, 0.0) <= now:
                self._pair_index = (index + 1) % total
                return index
        return None

    def _cooldown_all(self) -> None:
        now = time.time()
        self._down_until = now + API_COOLDOWN
        for index in range(len(self._pairs)):
            self._pair_down[index] = max(self._pair_down.get(index, 0.0), now + API_COOLDOWN)

    # ---- limits --------------------------------------------------------------
    def _prune(self, now: float) -> None:
        cutoff = now - USER_WINDOW
        for uid in list(self._windows):
            dq = self._windows[uid]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if not dq:
                self._windows.pop(uid, None)
        day = int(now // 86400)
        for uid in list(self._daily):
            if self._daily[uid][0] != day:
                self._daily.pop(uid, None)
        for uid, seen in list(self._last_users.items()):
            if seen <= cutoff:
                self._last_users.pop(uid, None)

    def check_limit(self, user_id: int) -> None:
        """Raise AIUserLimit / AIQuotaExceeded before doing any API work."""
        now = time.time()
        self._prune(now)

        if now < self._down_until:
            self.stats["quota_hits"] += 1
            raise AIQuotaExceeded(self._down_until - now, self.stats.get("last_error") or "")

        window = self._windows.setdefault(user_id, deque())
        if len(window) >= USER_LIMIT:
            retry = window[0] + USER_WINDOW - now
            self.stats["user_limit_hits"] += 1
            raise AIUserLimit("minute", retry, USER_LIMIT)

        day = int(now // 86400)
        entry = self._daily.setdefault(user_id, [day, 0])
        if entry[0] != day:
            entry[0], entry[1] = day, 0
        if entry[1] >= USER_DAILY_LIMIT:
            self.stats["user_limit_hits"] += 1
            raise AIUserLimit("daily", _seconds_until_utc_midnight(now), USER_DAILY_LIMIT)

    def _consume(self, user_id: int) -> None:
        now = time.time()
        self._windows.setdefault(user_id, deque()).append(now)
        entry = self._daily.setdefault(user_id, [int(now // 86400), 0])
        entry[1] += 1
        self._last_users[user_id] = now
        self.stats["requests"] += 1

    # ---- generation -------------------------------------------------------
    async def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        user_id: int | None = None,
        json_mode: bool = False,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> str:
        """Generate text from Gemini with rotation, limits and retries."""
        if user_id is not None:
            self.check_limit(user_id)
        else:
            now = time.time()
            if now < self._down_until:
                self.stats["quota_hits"] += 1
                raise AIQuotaExceeded(self._down_until - now, self.stats.get("last_error") or "")

        if not self._pairs:
            raise AIUnavailable(
                "No Gemini API key configured — add keys to ai.txt or set GEMINI_API_KEY."
            )
        if user_id is not None:
            self._consume(user_id)

        config_kwargs: dict[str, Any] = {"system_instruction": system or self.system_prompt or DEFAULT_SYSTEM}
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
        if temperature is not None:
            config_kwargs["temperature"] = temperature
        if max_output_tokens is not None:
            config_kwargs["max_output_tokens"] = max_output_tokens
        config = types.GenerateContentConfig(**config_kwargs)

        last_error: Exception | None = None
        budget = min(len(self._pairs) * MAX_ATTEMPTS, 8)
        for _ in range(budget):
            index = self._next_pair()
            if index is None:
                self._cooldown_all()
                self.stats["quota_hits"] += 1
                self.stats["failures"] += 1
                raise AIQuotaExceeded(
                    API_COOLDOWN, self.stats.get("last_error") or "All AI endpoints are cooling down"
                )
            started = time.perf_counter()
            try:
                async with self._semaphore:
                    response = await asyncio.wait_for(
                        self._client(index).aio.models.generate_content(
                            model=MODEL,
                            contents=prompt,
                            config=config,
                        ),
                        timeout=REQUEST_TIMEOUT,
                    )
                answer = (response.text or "").strip()
                if not answer:
                    raise AIUnavailable("Gemini returned an empty answer")
                self.stats["success"] += 1
                self.stats["last_latency_ms"] = round((time.perf_counter() - started) * 1000)
                self.stats["last_error"] = None
                return answer
            except AIError:
                raise
            except Exception as exc:  # noqa: BLE001 - we classify the provider error
                last_error = exc
                text = f"{type(exc).__name__}: {exc}"
                print(f"{MODEL} key #{index} failed: {text[:240]}", flush=True)
                self.stats["last_error"] = text[:240]
                if _is_quota_error(exc):
                    # This key/endpoint is exhausted — cool it down, rotate.
                    self._pair_down[index] = time.time() + API_COOLDOWN
                    self.stats["quota_hits"] += 1
                    continue
                if _is_transient(exc):
                    await asyncio.sleep(1.0)
                continue

        if last_error is not None and _is_quota_error(last_error):
            self._cooldown_all()
            self.stats["quota_hits"] += 1
            self.stats["failures"] += 1
            raise AIQuotaExceeded(API_COOLDOWN, str(last_error)[:240]) from last_error
        self.stats["failures"] += 1
        self.stats["unavailable"] += 1
        raise AIUnavailable(str(last_error or "unknown error")) from last_error

    async def generate_json(
        self,
        prompt: str,
        *,
        system: str | None = None,
        user_id: int | None = None,
    ) -> Any:
        """Generate and parse a JSON object (tolerant of code fences)."""
        raw = await self.generate(prompt, system=system, user_id=user_id, json_mode=True)
        return parse_json_object(raw)

    def snapshot(self) -> dict[str, Any]:
        now = time.time()
        self._prune(now)
        data = dict(self.stats)
        data["active_users"] = len(self._last_users)
        data["down_for_s"] = max(0, int(self._down_until - now))
        return data


def _is_transient(exc: Exception) -> bool:
    text = f"{type(exc).__name__}".lower()
    return any(
        marker in text
        for marker in ("timeout", "connection", "oserror", "servererror", "serviceunavailable", "badgateway")
    )


def parse_json_object(raw: str) -> Any:
    """Extract a JSON value from a model response that may include fences/prose."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        raise AIUnavailable("AI returned invalid JSON")
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    if end <= start:
        raise AIUnavailable("AI returned invalid JSON")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AIUnavailable(f"AI returned invalid JSON: {exc}") from exc


# ---- user-facing error pings ------------------------------------------------
def _limit_embed(exc: AIError) -> tuple[discord.Embed, str]:
    """Return (embed, plain_summary) for an AI failure."""
    if isinstance(exc, AIUserLimit):
        secs = int(exc.retry_after)
        if exc.scope == "daily":
            desc = (
                f"You've reached today's limit of **{exc.limit}** AI requests.\n"
                f"The AI API is not working for you right now — it resets in **{_human_time(secs)}**."
            )
            title = "AI API limit reached (daily)"
        else:
            desc = (
                f"You've used **{exc.limit}** AI requests in a short time.\n"
                f"The AI API is not working for you right now — try again in **{secs}s**."
            )
            title = "AI API limit reached (rate limit)"
        return (
            error_embed(title, desc, footer="Ally AI • Made by Neel Madanlal"),
            "The AI API is not working for you right now — limit reached.",
        )
    if isinstance(exc, AIQuotaExceeded):
        secs = int(exc.retry_after)
        return (
            error_embed(
                "AI API is not working",
                "Every configured API key/endpoint hit its limit, so the AI API is temporarily not working.\n"
                f"Please try again in **{_human_time(secs)}**.",
                footer="Ally AI • Made by Neel Madanlal",
            ),
            "The AI API is not working right now — the API limit was hit.",
        )
    return (
        error_embed(
            "AI API is not working",
            "The AI API couldn't answer right now. Please try again in a little while.",
            footer="Ally AI • Made by Neel Madanlal",
        ),
        "The AI API is not working right now.",
    )


def _human_time(seconds: int) -> str:
    seconds = max(1, int(seconds))
    if seconds >= 3600:
        return f"{seconds // 3600}h {(seconds % 3600) // 60}m"
    if seconds >= 60:
        return f"{seconds // 60}m {seconds % 60}s"
    return f"{seconds}s"


async def send_ai_error(target: Any, exc: AIError) -> None:
    """Ping the invoking user and explain that the AI API is not working.

    `target` can be a commands.Context or a discord.Message.
    """
    embed, summary = _limit_embed(exc)
    author = getattr(target, "author", None)
    mention = author.mention if author is not None else "Hey"
    content = f"{E.WARN} {mention} **{summary}**"
    try:
        if isinstance(target, discord.Message):
            await target.reply(content=content, embed=embed, mention_author=False)
        else:
            await target.send(content=content, embed=embed)
    except discord.HTTPException:
        pass