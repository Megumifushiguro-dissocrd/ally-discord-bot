"""Per-server playback queue with loop modes, shuffle and paging."""

from __future__ import annotations

from collections import deque
from typing import Iterable

from music.models import QueueItem, Track

LOOP_MODES = ("off", "track", "queue")


class ServerQueue:
    """FIFO queue + history, loop-aware `next()` and helpers for the UI."""

    def __init__(self) -> None:
        self.items: deque[QueueItem] = deque()
        self.history: deque[Track] = deque(maxlen=25)
        self.loop: str = "off"
        self._cycle_snapshot: list[Track] = []

    # ---- mutation -------------------------------------------------------------
    def add(self, track: Track, position: int = -1) -> QueueItem:
        item = QueueItem(track=track, index=len(self.items))
        if position is None or position < 0 or position >= len(self.items):
            self.items.append(item)
        else:
            self.items.insert(position, item)
        self._refresh_indices()
        return item

    def add_many(self, tracks: Iterable[Track]) -> int:
        count = 0
        for track in tracks:
            self.add(track)
            count += 1
        return count

    def remove(self, index: int) -> Track | None:
        if not 0 <= index < len(self.items):
            return None
        item = self.items[index]
        del self.items[index]
        self._refresh_indices()
        return item.track

    def clear(self) -> int:
        count = len(self.items)
        self.items.clear()
        self._cycle_snapshot = []
        return count

    def shuffle(self) -> int:
        import random

        tracks = [item.track for item in self.items]
        random.shuffle(tracks)
        self.items.clear()
        for track in tracks:
            self.add(track)
        return len(tracks)

    def _refresh_indices(self) -> None:
        for index, item in enumerate(self.items):
            item.index = index

    # ---- playback ---------------------------------------------------------------
    def next(self) -> Track | None:
        """Pop the next track, honouring loop modes. Returns None when empty."""
        if not self.items:
            if self.loop == "queue" and self._cycle_snapshot:
                for track in self._cycle_snapshot:
                    self.add(track)
                item = self.items.popleft() if self.items else None
                self._refresh_indices()
                return item.track if item else None
            return None
        item = self.items.popleft()
        self._refresh_indices()
        self.history.appendleft(item.track)
        if self.loop == "track":
            self.items.appendleft(QueueItem(track=item.track, index=0))
            self._refresh_indices()
        elif self.loop == "queue" and not self._cycle_snapshot:
            # Snapshot for when the queue drains (only the first pass).
            self._cycle_snapshot = [i.track for i in self.items]
        return item.track

    def snapshot_cycle(self) -> None:
        """Call when playback starts on an empty-ish queue to arm loop-queue."""
        if self.loop == "queue" and not self._cycle_snapshot:
            self._cycle_snapshot = [item.track for item in self.items]

    def set_loop(self, mode: str) -> str:
        mode = (mode or "").strip().lower()
        if mode not in LOOP_MODES:
            return self.loop
        self.loop = mode
        if mode != "queue":
            self._cycle_snapshot = []
        return self.loop

    # ---- inspection ---------------------------------------------------------------
    def __len__(self) -> int:
        return len(self.items)

    @property
    def total_duration(self) -> int:
        return sum(item.track.duration for item in self.items)

    def pages(self, per_page: int = 8) -> list[list[QueueItem]]:
        items = list(self.items)
        return [items[i : i + per_page] for i in range(0, len(items), per_page)] or [[]]

    def at(self, index: int) -> QueueItem | None:
        if 0 <= index < len(self.items):
            return self.items[index]
        return None