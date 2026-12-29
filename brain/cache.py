"""Short-lived response cache — repeated questions never burn API quota twice."""

from __future__ import annotations

import hashlib
import os
import time
from collections import OrderedDict
from typing import Any

TTL = float(os.getenv("BRAIN_CACHE_TTL", "300") or 300)
MAX_ENTRIES = 256


class ResponseCache:
    """Tiny LRU+TTL cache keyed by (system, prompt, json_mode, temperature)."""

    def __init__(self, ttl: float = TTL, max_entries: int = MAX_ENTRIES) -> None:
        self.ttl = max(0.0, ttl)
        self.max_entries = max(1, max_entries)
        self._data: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def make_key(system: str | None, prompt: str, json_mode: bool, temperature: float | None) -> str:
        raw = f"{system or ''}|{prompt}|{int(json_mode)}|{temperature}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    def get(self, key: str) -> str | None:
        entry = self._data.get(key)
        if entry is None:
            self.misses += 1
            return None
        stored_at, value = entry
        if self.ttl and time.time() - stored_at > self.ttl:
            self._data.pop(key, None)
            self.misses += 1
            return None
        self._data.move_to_end(key)
        self.hits += 1
        return value

    def set(self, key: str, value: str) -> None:
        self._data[key] = (time.time(), value)
        self._data.move_to_end(key)
        while len(self._data) > self.max_entries:
            self._data.popitem(last=False)

    def clear(self) -> int:
        count = len(self._data)
        self._data.clear()
        return count

    def snapshot(self) -> dict[str, Any]:
        return {"entries": len(self._data), "hits": self.hits, "misses": self.misses, "ttl_s": self.ttl}