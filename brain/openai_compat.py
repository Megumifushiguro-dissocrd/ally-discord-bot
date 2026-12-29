"""Shared OpenAI-compatible chat/completions client (ChatGPT, Groq, OpenRouter, Kimi).

Uses aiohttp directly (no heavyweight SDK) so every compatible provider shares
one well-tested implementation: retries classification, JSON mode, timeouts.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import aiohttp

from brain.base import BaseProvider
from brain.errors import BrainKeyError, BrainQuota, BrainTimeout, BrainUnavailable

DEFAULT_TIMEOUT = 30.0
JSON_INSTRUCTION = "Respond with a single valid JSON object only. No prose, no markdown fences."


class OpenAICompatProvider(BaseProvider):
    """Base for providers speaking the OpenAI /v1/chat/completions shape."""

    name = ""
    extra_headers: dict[str, str] = {}

    def _url(self) -> str:
        base = (self.endpoint or "").rstrip("/")
        if not base:
            raise BrainUnavailable(f"{self.name} has no endpoint configured")
        return f"{base}/chat/completions"

    def _headers(self, key: str) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "NeoSearchEngine1.0/MozillaAndroind+11.9",
        }
        headers.update(self.extra_headers)
        return headers

    async def complete(
        self,
        key_index: int,
        prompt: str,
        *,
        system: str | None = None,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
        session: Any = None,
    ) -> str:
        keys = self.keys
        if not keys:
            raise BrainUnavailable(f"No {self.name} keys configured")
        if not 0 <= key_index < len(keys):
            raise BrainKeyError(f"key index {key_index} out of range", self.name)
        key = keys[key_index]

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        user_prompt = f"{prompt}\n\n{JSON_INSTRUCTION}" if json_mode else prompt
        messages.append({"role": "user", "content": user_prompt})

        payload: dict[str, Any] = {"model": self.model, "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = int(max_tokens)
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        owns_session = session is None
        if owns_session:
            session = aiohttp.ClientSession()
        try:
            started = time.perf_counter()
            async with session.post(
                self._url(),
                json=payload,
                headers=self._headers(key),
                timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT),
            ) as response:
                body = await response.text()
                latency_ms = int((time.perf_counter() - started) * 1000)
                if response.status == 429 or response.status in (402, 403):
                    retry_after = float(response.headers.get("Retry-After", "60") or 60)
                    raise BrainQuota(retry_after, f"HTTP {response.status}: {body[:200]}", self.name)
                if response.status >= 500:
                    raise BrainKeyError(f"HTTP {response.status}: {body[:200]}", self.name, response.status)
                if response.status >= 400:
                    raise BrainKeyError(f"HTTP {response.status}: {body[:200]}", self.name, response.status)
                try:
                    data = await response.json(content_type=None)
                except Exception as exc:  # noqa: BLE001
                    raise BrainKeyError(f"invalid JSON response: {exc}", self.name) from exc
                choices = data.get("choices") or []
                if not choices:
                    raise BrainKeyError("empty choices in response", self.name)
                message = choices[0].get("message") or {}
                text = (message.get("content") or "").strip()
                if not text:
                    raise BrainKeyError("empty completion", self.name)
                if self.stats is not None and hasattr(self.stats, "latency"):
                    self.stats.latency(self.name, latency_ms)
                return text
        except asyncio.TimeoutError as exc:
            raise BrainTimeout(f"{self.name} request timed out", self.name) from exc
        except aiohttp.ClientError as exc:
            raise BrainKeyError(f"{self.name} connection error: {exc}", self.name) from exc
        finally:
            if owns_session and session is not None:
                await session.close()