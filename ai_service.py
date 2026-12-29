"""Shared Gemini service: one model, usage limits, retries and live stats.

Every AI feature (chat, tasks, AI tools) goes through AIService so that:
  * only gemini-3.1-flash-lite is used,
  * each user has minute + daily limits,
  * Gemini quota/rate-limit failures put the API in a short cooldown,
  * users are pinged with a clear "AI API is not working" message on limits/errors,
  * the dashboard can read live counters from snapshot().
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
DEFAULT_SYSTEM = (
    "You are Ally, a friendly and helpful Discord bot. "
    "Answer clearly and accurately, keep it reasonably concise, and use short paragraphs or bullet points."
)

USER_AGENT = "NeoSearchEngine1.0/MozillaAndroind+11.9"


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
    """Async facade around google-genai with limits and statistics."""

    def __init__(self, api_key: str) -> None:
        self.api_key = (api_key or "").strip()
        self._client: genai.Client | None = None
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
        }

    # ---- client / limits --------------------------------------------------
    @property
    def client(self) -> genai.Client:
        if self._client is None:
            if not self.api_key:
                raise AIUnavailable("No Gemini API key configured.")
            self._client = genai.Client(api_key=self.api_key)
        return self._client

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
        """Generate text from Gemini with limits, a semaphore and retries."""
        if user_id is not None:
            self.check_limit(user_id)
        else:
            now = time.time()
            if now < self._down_until:
                self.stats["quota_hits"] += 1
                raise AIQuotaExceeded(self._down_until - now, self.stats.get("last_error") or "")

        client = self.client  # raises AIUnavailable when no key
        if user_id is not None:
            self._consume(user_id)

        config_kwargs: dict[str, Any] = {"system_instruction": system or DEFAULT_SYSTEM}
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
        if temperature is not None:
            config_kwargs["temperature"] = temperature
        if max_output_tokens is not None:
            config_kwargs["max_output_tokens"] = max_output_tokens
        config = types.GenerateContentConfig(**config_kwargs)

        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            started = time.perf_counter()
            try:
                async with self._semaphore:
                    response = await asyncio.wait_for(
                        client.aio.models.generate_content(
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
                print(f"{MODEL} attempt {attempt} failed: {text[:240]}", flush=True)
                self.stats["last_error"] = text[:240]
                if _is_quota_error(exc):
                    self._down_until = time.time() + API_COOLDOWN
                    self.stats["quota_hits"] += 1
                    self.stats["failures"] += 1
                    raise AIQuotaExceeded(API_COOLDOWN, text[:240]) from exc
                if attempt < MAX_ATTEMPTS:
                    await asyncio.sleep(min(1.5 * attempt, 3.0))
                    continue
                self.stats["failures"] += 1
                self.stats["unavailable"] += 1
                raise AIUnavailable(text[:240]) from exc

        self.stats["failures"] += 1
        self.stats["unavailable"] += 1
        raise AIUnavailable(str(last_error or "unknown error"))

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
            error_embed(title, desc, footer=f"Ally AI • {MODEL}"),
            "The AI API is not working for you right now — limit reached.",
        )
    if isinstance(exc, AIQuotaExceeded):
        secs = int(exc.retry_after)
        return (
            error_embed(
                "AI API is not working",
                "Gemini's API limit was reached, so the AI API is temporarily not working.\n"
                f"Please try again in **{_human_time(secs)}**.",
                footer=f"Ally AI • {MODEL}",
            ),
            "The AI API is not working right now — the API limit was hit.",
        )
    return (
        error_embed(
            "AI API is not working",
            "The AI API couldn't answer right now. Please try again in a little while.",
            footer=f"Ally AI • {MODEL}",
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
