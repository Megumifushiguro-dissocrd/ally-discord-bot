"""Per-key health tracking: quota cooldowns and failure windows."""

from __future__ import annotations

import time


class KeyHealth:
    """Tracks which (provider, key) pairs are cooling down after quota errors."""

    def __init__(self, default_cooldown: float = 60.0) -> None:
        self.default_cooldown = max(1.0, float(default_cooldown))
        self._down_until: dict[str, float] = {}
        self._failures: dict[str, int] = {}

    def mark_down(self, key_id: str, seconds: float | None = None) -> None:
        until = time.time() + (seconds if seconds else self.default_cooldown)
        current = self._down_until.get(key_id, 0.0)
        if until > current:
            self._down_until[key_id] = until

    def mark_error(self, key_id: str) -> None:
        self._failures[key_id] = self._failures.get(key_id, 0) + 1
        # Repeated non-quota errors also cool the key briefly.
        if self._failures[key_id] >= 3:
            self.mark_down(key_id, 30.0)
            self._failures[key_id] = 0

    def mark_success(self, key_id: str) -> None:
        self._failures.pop(key_id, None)

    def is_down(self, key_id: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        return self._down_until.get(key_id, 0.0) > now

    def down_for(self, key_id: str, now: float | None = None) -> float:
        now = time.time() if now is None else now
        return max(0.0, self._down_until.get(key_id, 0.0) - now)

    def down_seconds(self, key_id: str) -> float:
        """Longest cooldown currently active (used for user-facing retry hints)."""
        now = time.time()
        return max((self.down_for(k, now) for k in self._down_until), default=0.0)

    def prune(self) -> None:
        now = time.time()
        for key_id in [k for k, until in self._down_until.items() if until <= now]:
            self._down_until.pop(key_id, None)

    def status(self) -> dict[str, dict]:
        now = time.time()
        result: dict[str, dict] = {}
        for key_id in set(self._down_until) | set(self._failures):
            result[key_id] = {
                "down_for_s": round(self.down_for(key_id, now), 1),
                "failures": self._failures.get(key_id, 0),
            }
        return result