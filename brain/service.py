"""BrainService — the facade that ties providers, routing, cache, memory and safety together."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any

from brain import cache as cache_mod
from brain import memory, safety
from brain.cache import ResponseCache
from brain.config import BrainConfig, load_brain_config, load_system_prompt
from brain.errors import BrainError, BrainKeyError, BrainQuota, BrainTimeout, BrainUnavailable, classify
from brain.health import KeyHealth
from brain.registry import PROVIDER_LABELS, build_provider, default_model
from brain.router import BrainRouter
from brain.stats import BrainStats

DEFAULT_COOLDOWN = 60.0
MAX_PROVIDER_ATTEMPTS = 12  # hard cap so a huge key list can't loop forever


@dataclass
class BrainResult:
    text: str
    provider: str
    model: str
    latency_ms: int
    cached: bool = False
    blocked: str | None = None


class BrainService:
    """Multi-provider AI brain with priority routing and graceful degradation."""

    def __init__(self, fallback_key: str = "", cooldown: float = DEFAULT_COOLDOWN) -> None:
        self.config: BrainConfig = load_brain_config()
        self.health = KeyHealth(cooldown)
        self.stats = BrainStats()
        self.cache = ResponseCache()
        self.router = BrainRouter(self.config, self.health)
        self.fallback_key = (fallback_key or "").strip()
        self._providers: dict[str, Any] = {}
        self._session: Any = None
        self._build_providers()

    # ---- setup ---------------------------------------------------------------
    def _build_providers(self) -> None:
        for name in self.config.configured():
            cfg = self.config.providers[name]
            if name == "gemini":
                self._providers[name] = build_provider(name, cfg, health=self.health, stats=self.stats, fallback_key=self.fallback_key)
            elif cfg.keys:
                self._providers[name] = build_provider(name, cfg, health=self.health, stats=self.stats)
        # A plain GEMINI_API_KEY (env/token file) still works even when brains.txt
        # has no Gemini keys — GeminiProvider merges the fallback internally.
        if "gemini" not in self._providers and self.fallback_key:
            from brain.config import ProviderConfig

            cfg = self.config.providers.get("gemini") or ProviderConfig(name="gemini")
            self._providers["gemini"] = build_provider(
                "gemini", cfg, health=self.health, stats=self.stats, fallback_key=self.fallback_key
            )

    @property
    def has_brain(self) -> bool:
        return bool(self._providers)

    @property
    def providers(self) -> dict[str, Any]:
        return dict(self._providers)

    @property
    def session(self) -> Any:
        """Shared aiohttp session (created lazily, closed with the bot)."""
        return self._session

    async def ensure_session(self) -> Any:
        if self._session is None or self._session.closed:
            import aiohttp

            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
        self._session = None

    # ---- generation ------------------------------------------------------------
    async def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        user_id: int | None = None,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
        use_memory: bool = False,
        session: Any = None,
    ) -> BrainResult:
        """Run one completion through the healthiest provider/key available."""
        if not self.has_brain:
            raise BrainUnavailable("No AI API keys configured — fill ai.txt or brains.txt")

        if session is None:
            session = await self.ensure_session()

        # Memory + system prompt assembly.
        effective_system = system if system is not None else load_system_prompt()
        if use_memory and user_id is not None:
            context = memory.recall(user_id)
            if context:
                effective_system = f"{effective_system}\n\n{context}" if effective_system else context

        # Cache lookup (exact matches skip the API entirely).
        cache_key = ResponseCache.make_key(effective_system, prompt, json_mode, temperature)
        if not json_mode:  # cached creative/JSON answers must not leak between contexts
            cached = self.cache.get(cache_key)
            if cached is not None:
                self.stats.success("cache", 0)
                return BrainResult(text=cached, provider="cache", model="-", latency_ms=0, cached=True)

        last_error: BrainError | None = None
        attempts = 0
        while attempts < MAX_PROVIDER_ATTEMPTS:
            candidate = self.router.next()
            if candidate is None:
                if last_error is not None:
                    raise last_error
                raise BrainQuota(self.health.down_seconds() or DEFAULT_COOLDOWN, "All AI keys are cooling down")
            provider_name, key_index = candidate
            provider = self._providers.get(provider_name)
            if provider is None:
                attempts += 1
                continue
            attempts += 1
            self.stats.request(provider_name)
            started = time.perf_counter()
            try:
                text = await provider.complete(
                    key_index,
                    prompt,
                    system=effective_system,
                    json_mode=json_mode,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    session=session,
                )
            except BrainError as exc:
                classified = classify(exc, provider_name)
                latency_ms = int((time.perf_counter() - started) * 1000)
                if isinstance(classified, BrainQuota):
                    self.health.mark_down(provider.key_health_id(key_index), classified.retry_after)
                    self.stats.failure(provider_name, classified.detail, quota=True)
                    last_error = classified
                    continue
                if isinstance(classified, (BrainKeyError, BrainTimeout)):
                    self.health.mark_error(provider.key_health_id(key_index))
                    self.stats.failure(provider_name, classified.detail)
                    last_error = classified
                    if "timeout" not in type(classified).__name__.lower():
                        await asyncio.sleep(0.4)
                    continue
                last_error = classified
                continue

            latency_ms = int((time.perf_counter() - started) * 1000)
            self.health.mark_success(provider.key_health_id(key_index))
            self.router.report_success(provider_name)
            self.stats.success(provider_name, latency_ms)

            # Safety pass: redact secrets, honour blocklists.
            safe_text, blocked_word = safety.apply(text)
            if blocked_word:
                self.stats.failure(provider_name, f"blocked word: {blocked_word}")
                raise BrainUnavailable(f"Response blocked by the server safety filter ({blocked_word})")

            if user_id is not None:
                memory.remember(user_id, "user", prompt)
                memory.remember(user_id, "model", safe_text)
            if not json_mode:
                self.cache.set(cache_key, safe_text)
            return BrainResult(
                text=safe_text,
                provider=provider_name,
                model=provider.model,
                latency_ms=latency_ms,
            )

        raise last_error or BrainUnavailable("The AI brain could not complete the request")

    # ---- provider management ---------------------------------------------------
    async def probe(self, name: str) -> list[dict[str, Any]]:
        """Live-test every key of one provider with a tiny request."""
        provider = self._providers.get(name)
        if provider is None:
            cfg = self.config.providers.get(name)
            count = len(cfg.keys) if cfg else 0
            return [{"key": index, "ok": False, "detail": "provider not configured"} for index in range(count)]
        session = await self.ensure_session()
        results: list[dict[str, Any]] = []
        for index in range(provider.key_count):
            started = time.perf_counter()
            try:
                text = await provider.complete(index, "Reply with the single word: OK", max_tokens=10, session=session)
                results.append({"key": index, "ok": True, "detail": text.strip()[:20], "latency_ms": int((time.perf_counter() - started) * 1000)})
                self.health.mark_success(provider.key_health_id(index))
            except BrainError as exc:
                results.append({"key": index, "ok": False, "detail": str(exc)[:160]})
        return results

    def snapshot(self) -> dict[str, Any]:
        data = self.stats.snapshot()
        data["configured"] = {
            name: {
                "keys": len(self.config.providers[name].keys),
                "model": self._providers[name].model if name in self._providers else default_model(name),
                "label": PROVIDER_LABELS.get(name, name),
                "priority": self.config.configured().index(name) + 1 if name in self.config.configured() else None,
            }
            for name in self.config.providers
        }
        data["active_providers"] = sorted(self._providers)
        data["down"] = self.router.down_summary()
        data["cache"] = self.cache.snapshot()
        data["memory_users"] = memory.active_users()
        data["safety_enabled"] = safety.enabled()
        return data