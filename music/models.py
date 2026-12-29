"""Data models shared across the music package."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Track:
    """One playable item: a YouTube song, a radio stream or a chiptune."""

    title: str
    url: str = ""
    duration: int = 0  # seconds
    uploader: str = ""
    thumbnail: str = ""
    filepath: str = ""  # set after download
    is_opus: bool = False  # source is already opus-encoded (passthrough candidate)
    source: str = "youtube"  # youtube | url | radio | notes | autoplay
    requested_by: int = 0
    requested_name: str = ""
    added_at: float = field(default_factory=time.time)

    @property
    def duration_text(self) -> str:
        if self.duration <= 0:
            return "LIVE" if self.source == "radio" else "—"
        minutes, seconds = divmod(int(self.duration), 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "duration": self.duration,
            "uploader": self.uploader,
            "thumbnail": self.thumbnail,
            "source": self.source,
            "requested_by": self.requested_by,
            "requested_name": self.requested_name,
        }


@dataclass
class QueueItem:
    track: Track
    index: int = 0