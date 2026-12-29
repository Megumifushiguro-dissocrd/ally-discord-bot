"""Gemini provider — the pinned `gemini-3.1-flash-lite` model.

Keys come from BOTH sources and are merged (deduplicated):
  * ai.txt endpoint blocks (Endpoint/2Endpoint/3Endpoint/4Endpoint × 11 slots)
  * brains.txt `Gemini:` section keys
Clients are created per (endpoint, key) pair and cached.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from google import genai
from google.genai import types

from brain.base import BaseProvider
from brain.config import DEFAULT_ENDPOINT, load_ai_endpoints
from brain.errors import BrainKeyError, BrainQuota, BrainTimeout, BrainUnavailable
from brain.registry import PINNED_MODELS

MODEL = PINNED_MODELS["gemini"]  # pinned project-wide — never overridden
REQUEST_TIMEOUT = 30.0


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(self, cfg: Any, health: Any = None, stats: Any = None, fallback_key: str = "") -> None:
        super().__init__(cfg, health=health, stats=stats)
        # Merge ai.txt pairs + brains.txt keys (model override intentionally ignored).
        self.model = MODEL
        pairs: list[tuple[str, str]] = []
        seen: set[str] = set()
        for endpoint in load_ai_endpoints():
            for key in endpoint.get("keys", []):
                if key not in seen:
                    seen.add(key)
                    pairs.append((endpoint.get("url") or DEFAULT_ENDPOINT, key))
        if cfg.endpoint:
            override = cfg.endpoint.rstrip("/")
            for key in cfg.keys:
                if key not in seen:
                    seen.add(key)
                    pairs.append((override, key))
        elif cfg.keys:
            for key in cfg.keys:
                if key not in seen:
                    seen.add(key)
                    pairs.append((DEFAULT_ENDPOINT, key))
        if fallback_key and fallback_key not in seen:
            pairs.append((DEFAULT_ENDPOINT, fallback_key))
        self._pairs = pairs
        self._clients: dict[int, genai.Client] = {}

    @property
    def key_count(self) -> int:
        return len(self._pairs)

    @property
    def keys(self) -> list[str]:
        """Merged key list: ai.txt endpoints + brains.txt + env fallback."""
        return [key for _, key in self._pairs]

    def _client(self, key_index: int) -> genai.Client:
        client = self._clients.get(key_index)
        if client is None:
            url, key = self._pairs[key_index]
            client = genai.Client(api_key=key, http_options=types.HttpOptions(base_url=url))
            self._clients[key_index] = client
        return client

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
        if not self._pairs:
            raise BrainUnavailable("No Gemini API key configured — add keys to ai.txt or brains.txt")
        if not 0 <= key_index < len(self._pairs):
            raise BrainKeyError(f"key index {key_index} out of range", self.name)

        config_kwargs: dict[str, Any] = {}
        if system:
            config_kwargs["system_instruction"] = system
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
        if temperature is not None:
            config_kwargs["temperature"] = temperature
        if max_tokens is not None:
            config_kwargs["max_output_tokens"] = int(max_tokens)
        config = types.GenerateContentConfig(**config_kwargs) if config_kwargs else None

        started = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                self._client(key_index).aio.models.generate_content(
                    model=MODEL,
                    contents=prompt,
                    **({"config": config} if config is not None else {}),
                ),
                timeout=REQUEST_TIMEOUT,
            )
        except asyncio.TimeoutError as exc:
            raise BrainTimeout("gemini request timed out", self.name) from exc
        except Exception as exc:  # noqa: BLE001 - classify provider errors
            text = f"{type(exc).__name__}: {exc}"
            if "resource_exhausted" in text.lower() or "429" in text or "quota" in text.lower():
                raise BrainQuota(60.0, text[:200], self.name) from exc
            raise BrainKeyError(text[:200], self.name) from exc

        answer = (getattr(response, "text", None) or "").strip()
        if not answer:
            raise BrainKeyError("gemini returned an empty answer", self.name)
        return answer