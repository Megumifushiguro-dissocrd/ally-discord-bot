"""Shared AI service facade: per-user limits + the multi-provider Brain.

Every AI feature (chat, tasks, AI tools) goes through AIService so that:
  * only gemini-3.1-flash-lite is used for Gemini,
  * credentials rotate from ai.txt (endpoints) and brains.txt (six providers:
    Gemini, ChatGPT, Anthropic, Groq, OpenRouter, Kimi) with per-key quota
    cooldowns and automatic failover,
  * the bot personality comes from systemprompt.txt (editable without restart),
  * each user has minute + daily limits,
  * users are pinged with a clear "AI API is not working" message on limits/errors,
  * responses are safety-sanitized (secrets redacted, blocklists applied).

The heavy lifting lives in the `brain/` package; this module keeps the stable
public API the cogs and tests use.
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

import emoji as E
from brain import memory as brain_memory
from brain import safety as brain_safety
from brain.config import (
    AI_CONFIG_FILE,
    BRAINS_CONFIG_FILE,
    DEFAULT_ENDPOINT,
    DEFAULT_SYSTEM,
    SYSTEM_PROMPT_FILE,
    ai_keys_configured,
    load_ai_endpoints,
    load_brain_config,
    load_system_prompt,
)
from brain.errors import BrainError, BrainQuota, BrainUnavailable
from brain.service import BrainService, BrainResult
from utils import error_embed

MODEL = "gemini-3.1-flash-lite"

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


def _seconds_until_utc_midnight(now: float | None = None) -> float:
    now = time.time() if now is None else now
    day = int(now // 86400)
    return max(1.0, (day + 1) * 86400 - now)


class AIService:
    """Async facade: per-user limits in front of the multi-provider brain."""

    def __init__(self, api_key: str) -> None:
        self.api_key = (api_key or "").strip()
        self.brain = BrainService(fallback_key=self.api_key, cooldown=API_COOLDOWN)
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
            "endpoints": len(load_ai_endpoints()),
            "keys": self.brain.config.total_keys() + (1 if self.api_key and not ai_keys_configured() else 0),
        }

    # ---- convenience passthroughs (kept for cogs/tests) ----------------------
    @property
    def system_prompt(self) -> str:
        return load_system_prompt()

    @property
    def has_brain(self) -> bool:
        return self.brain.has_brain

    # ---- limits ----------------------------------------------------------------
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

    # ---- generation -------------------------------------------------------------
    async def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        user_id: int | None = None,
        json_mode: bool = False,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        use_memory: bool = False,
    ) -> str:
        """Generate text through the brain with limits, failover and safety."""
        if user_id is not None:
            self.check_limit(user_id)
        else:
            now = time.time()
            if now < self._down_until:
                self.stats["quota_hits"] += 1
                raise AIQuotaExceeded(self._down_until - now, self.stats.get("last_error") or "")

        if not self.brain.has_brain:
            raise AIUnavailable(
                "No AI API key configured — add keys to ai.txt/brains.txt or set GEMINI_API_KEY."
            )
        if user_id is not None:
            self._consume(user_id)

        try:
            async with self._semaphore:
                result: BrainResult = await self.brain.complete(
                    prompt,
                    system=system,
                    user_id=user_id,
                    json_mode=json_mode,
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                    use_memory=use_memory,
                )
        except BrainQuota as exc:
            self._down_until = time.time() + max(exc.retry_after, 1.0)
            self.stats["quota_hits"] += 1
            self.stats["failures"] += 1
            self.stats["last_error"] = exc.detail or str(exc)
            raise AIQuotaExceeded(exc.retry_after, exc.detail) from exc
        except BrainError as exc:
            self.stats["failures"] += 1
            self.stats["unavailable"] += 1
            self.stats["last_error"] = str(exc)[:240]
            raise AIUnavailable(str(exc)) from exc

        self.stats["success"] += 1
        self.stats["last_latency_ms"] = result.latency_ms
        self.stats["last_error"] = None
        return result.text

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

    async def close(self) -> None:
        await self.brain.close()

    def snapshot(self) -> dict[str, Any]:
        now = time.time()
        self._prune(now)
        data = dict(self.stats)
        data["active_users"] = len(self._last_users)
        data["down_for_s"] = max(0, int(self._down_until - now))
        try:
            data["brain"] = self.brain.snapshot()
        except Exception:  # noqa: BLE001 - snapshot must never break status
            data["brain"] = {}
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


# ---- user-facing error pings ----------------------------------------------------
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