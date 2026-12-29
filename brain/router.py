"""The brain router: picks the next healthy (provider, key) using priority + rotation."""

from __future__ import annotations

import time
from typing import Any

from brain.config import BrainConfig


class BrainRouter:
    """Round-robin over providers (in priority order) and their keys.

    `next()` always returns the highest-priority healthy candidate; keys and
    providers that are cooling down are skipped until they recover.
    """

    def __init__(self, config: BrainConfig, health: Any) -> None:
        self.config = config
        self.health = health
        self._cursors: dict[str, int] = {}
        self._last_provider = ""

    def candidates(self) -> list[tuple[str, int]]:
        """All healthy (provider, key) pairs in priority order."""
        now = time.time()
        pairs: list[tuple[str, int]] = []
        for name in self.config.configured():
            provider = self.config.providers[name]
            for index in range(len(provider.keys)):
                if not self.health.is_down(f"{name}:{index}", now):
                    pairs.append((name, index))
        return pairs

    def next(self) -> tuple[str, int] | None:
        """Next candidate, rotating the cursor within each provider."""
        pairs = self.candidates()
        if not pairs:
            return None
        # Prefer continuing with the last provider (keeps one key warm), but
        # honour priority when that provider has nothing healthy left.
        preferred = [pair for pair in pairs if pair[0] == self._last_provider]
        pool = preferred or pairs
        # Among the pool, respect config priority order.
        order = {name: i for i, name in enumerate(self.config.configured())}
        pool.sort(key=lambda pair: order.get(pair[0], 99))
        provider, index = pool[0]
        self._cursors[provider] = (index + 1) % max(1, len(self.config.providers[provider].keys))
        self._last_provider = provider
        return provider, index

    def rotate_within(self, provider: str) -> tuple[str, int] | None:
        """Pick the next healthy key *inside* one provider (rotation on quota hits)."""
        cfg = self.config.providers.get(provider)
        if cfg is None or not cfg.keys:
            return None
        now = time.time()
        start = self._cursors.get(provider, 0)
        for offset in range(len(cfg.keys)):
            index = (start + offset) % len(cfg.keys)
            if not self.health.is_down(f"{provider}:{index}", now):
                self._cursors[provider] = (index + 1) % len(cfg.keys)
                self._last_provider = provider
                return provider, index
        return None

    def report_success(self, provider: str) -> None:
        self._last_provider = provider

    def down_summary(self) -> dict[str, float]:
        """provider → longest remaining cooldown among its keys."""
        summary: dict[str, float] = {}
        for name in self.config.providers:
            worst = 0.0
            for index in range(len(self.config.providers[name].keys)):
                worst = max(worst, self.health.down_for(f"{name}:{index}"))
            if worst > 0:
                summary[name] = round(worst, 1)
        return summary