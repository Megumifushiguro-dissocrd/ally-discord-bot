"""Per-provider usage statistics for the brain."""

from __future__ import annotations

import time
from typing import Any


class BrainStats:
    """Collects request/success/failure/quota/latency counters per provider."""

    def __init__(self) -> None:
        self._providers: dict[str, dict[str, Any]] = {}
        self.started_at = time.time()

    def _entry(self, name: str) -> dict[str, Any]:
        return self._providers.setdefault(
            name,
            {
                "requests": 0,
                "success": 0,
                "failures": 0,
                "quota_hits": 0,
                "last_latency_ms": None,
                "last_error": None,
                "last_success_at": None,
            },
        )

    def request(self, name: str) -> None:
        self._entry(name)["requests"] += 1

    def success(self, name: str, latency_ms: int) -> None:
        entry = self._entry(name)
        entry["success"] += 1
        entry["last_latency_ms"] = latency_ms
        entry["last_error"] = None
        entry["last_success_at"] = int(time.time())

    def failure(self, name: str, error: str, quota: bool = False) -> None:
        entry = self._entry(name)
        entry["failures"] += 1
        entry["last_error"] = str(error)[:240]
        if quota:
            entry["quota_hits"] += 1

    def snapshot(self) -> dict[str, Any]:
        now = time.time()
        providers = {name: dict(entry) for name, entry in self._providers.items()}
        totals = {
            "requests": sum(e["requests"] for e in providers.values()),
            "success": sum(e["success"] for e in providers.values()),
            "failures": sum(e["failures"] for e in providers.values()),
            "quota_hits": sum(e["quota_hits"] for e in providers.values()),
        }
        latencies = [e["last_latency_ms"] for e in providers.values() if e["last_latency_ms"] is not None]
        return {
            "uptime_s": int(now - self.started_at),
            "totals": totals,
            "providers": providers,
            "last_latency_ms": max(latencies) if latencies else None,
        }