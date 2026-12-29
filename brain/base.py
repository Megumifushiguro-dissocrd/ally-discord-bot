"""Base provider interface shared by every AI backend."""

from __future__ import annotations

import abc
from typing import Any

from brain.config import ProviderConfig
from brain.registry import PINNED_MODELS, base_url, default_model


class BaseProvider(abc.ABC):
    """One AI provider (Gemini, ChatGPT, Anthropic, Groq, OpenRouter, Kimi).

    Subclasses implement `complete()` for a single key index and expose
    health/stats hooks used by the router.
    """

    name: str = ""

    def __init__(self, cfg: ProviderConfig, health: Any = None, stats: Any = None) -> None:
        self.cfg = cfg
        self.health = health
        self.stats = stats
        pinned = PINNED_MODELS.get(self.name)
        self.model = pinned or (cfg.model.strip() if cfg.model else default_model(self.name))
        self.endpoint = base_url(self.name, cfg.endpoint)

    @property
    def keys(self) -> list[str]:
        return list(self.cfg.keys)

    @property
    def key_count(self) -> int:
        return len(self.cfg.keys)

    def key_health_id(self, key_index: int) -> str:
        return f"{self.name}:{key_index}"

    @abc.abstractmethod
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
        """Run one completion with the given key. Raises brain errors on failure."""