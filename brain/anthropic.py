"""Anthropic (Claude) provider — /v1/messages API via aiohttp."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import aiohttp

from brain.base import BaseProvider
from brain.errors import BrainKeyError, BrainQuota, BrainTimeout, BrainUnavailable

API_VERSION = "2023-06-01"
DEFAULT_MAX_TOKENS = 1024
JSON_INSTRUCTION = "Respond with a single valid JSON object only. No prose, no markdown fences."


class AnthropicProvider(BaseProvider):
    name = "anthropic"

    def _url(self) -> str:
        base = (self.endpoint or "https://api.anthropic.com").rstrip("/")
        return f"{base}/v1/messages"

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
            raise BrainUnavailable("No anthropic keys configured")
        if not 0 <= key_index < len(keys):
            raise BrainKeyError(f"key index {key_index} out of range", self.name)
        key = keys[key_index]

        user_prompt = f"{prompt}\n\n{JSON_INSTRUCTION}" if json_mode else prompt
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": int(max_tokens or DEFAULT_MAX_TOKENS),
            "messages": [{"role": "user", "content": user_prompt}],
        }
        if system:
            payload["system"] = system
        if temperature is not None:
            payload["temperature"] = temperature

        owns_session = session is None
        if owns_session:
            session = aiohttp.ClientSession()
        try:
            started = time.perf_counter()
            headers = {
                "x-api-key": key,
                "anthropic-version": API_VERSION,
                "Content-Type": "application/json",
                "User-Agent": "NeoSearchEngine1.0/MozillaAndroind+11.9",
            }
            async with session.post(
                self._url(), json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=45.0)
            ) as response:
                body = await response.text()
                latency_ms = int((time.perf_counter() - started) * 1000)
                if response.status == 429 or response.status in (402, 403):
                    retry_after = float(response.headers.get("Retry-After", "60") or 60)
                    raise BrainQuota(retry_after, f"HTTP {response.status}: {body[:200]}", self.name)
                if response.status >= 400:
                    raise BrainKeyError(f"HTTP {response.status}: {body[:200]}", self.name, response.status)
                try:
                    data = await response.json(content_type=None)
                except Exception as exc:  # noqa: BLE001
                    raise BrainKeyError(f"invalid JSON response: {exc}", self.name) from exc
                blocks = data.get("content") or []
                text = "".join(block.get("text", "") for block in blocks if isinstance(block, dict)).strip()
                if not text:
                    raise BrainKeyError("empty completion", self.name)
                return text
        except asyncio.TimeoutError as exc:
            raise BrainTimeout(f"{self.name} request timed out", self.name) from exc
        except aiohttp.ClientError as exc:
            raise BrainKeyError(f"{self.name} connection error: {exc}", self.name) from exc
        finally:
            if owns_session and session is not None:
                await session.close()