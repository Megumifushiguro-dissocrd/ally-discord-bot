"""Autoplay: when the queue drains, keep the music going with related tracks.

Strategy: ask YouTube for the radio/mix of the last played video
(`watch?v=ID&list=RDID`), fall back to a title search. Best-effort — any
failure simply stops autoplay for that track.
"""

from __future__ import annotations

import re

from music import downloader
from music.models import Track

_VIDEO_ID_RE = re.compile(r"(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{6,})")


def video_id(url: str) -> str:
    match = _VIDEO_ID_RE.search(url or "")
    return match.group(1) if match else ""


def mix_url_for(track: Track) -> str:
    vid = video_id(track.url)
    if vid:
        return f"https://www.youtube.com/watch?v={vid}&list=RD{vid}"
    return ""


async def related_tracks(track: Track, limit: int = 3) -> list[Track]:
    """Related tracks for `track` (radio mix first, search fallback)."""
    if not track.url or track.source == "radio":
        return []
    mix = mix_url_for(track)
    if mix:
        entries = await downloader.radio_entries(mix, limit=max(limit, 5))
        played = {t.url for t in (track,)}
        picks = [t for t in entries if t.url and t.url not in played and t.duration > 0]
        if picks:
            return picks[:limit]
    query = f"{track.title} {track.uploader}".strip() or track.title
    try:
        results = await downloader.search(query, limit=max(limit + 1, 3))
    except Exception:  # noqa: BLE001 - autoplay is best-effort
        return []
    picks = [t for t in results if t.url and t.url != track.url and t.duration > 0]
    return picks[:limit]