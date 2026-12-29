"""Recently played tracks per server (in-memory, capped)."""

from __future__ import annotations

from collections import deque

from music.models import Track

_histories: dict[int, deque[Track]] = {}
MAX_HISTORY = 20


def record(guild_id: int, track: Track) -> None:
    history = _histories.setdefault(guild_id, deque(maxlen=MAX_HISTORY))
    history.appendleft(track)


def recent(guild_id: int, limit: int = 10) -> list[Track]:
    return list(_histories.get(guild_id, deque()))[:limit]


def clear(guild_id: int) -> None:
    _histories.pop(guild_id, None)