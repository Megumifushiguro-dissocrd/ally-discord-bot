"""YouTube fetching via yt-dlp: search, metadata and .opus downloads.

yt-dlp is synchronous, so every entry point here runs it in a worker thread.
The format selector prefers opus-in-webm so the common case is a straight
passthrough (no re-encode) when enhancement is off.
"""

from __future__ import annotations

import asyncio
import os
import re
import uuid
from typing import Any

from music.errors import DownloadFailed
from music.models import Track

# bestaudio, opus first: webm/opus → webm/any → any audio → anything
FORMAT_SELECTOR = "bestaudio[ext=webm][acodec=opus]/bestaudio[ext=webm]/bestaudio/best"

_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def yt_dlp_available() -> bool:
    try:
        import yt_dlp  # noqa: F401

        return True
    except ImportError:
        return False


def is_url(query: str) -> bool:
    return bool(_URL_RE.match((query or "").strip()))


def _clean_opts() -> dict[str, Any]:
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": FORMAT_SELECTOR,
        "user_agent": "NeoSearchEngine1.0/MozillaAndroind+11.9",
        "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
    }


def _track_from_info(info: dict[str, Any], source: str = "youtube") -> Track:
    formats = info.get("formats") or []
    is_opus = any(
        (fmt.get("acodec") or "") == "opus" and fmt.get("vcodec") in (None, "none")
        for fmt in formats
        if isinstance(fmt, dict)
    )
    return Track(
        title=(info.get("title") or "Untitled").strip(),
        url=info.get("webpage_url") or info.get("url") or "",
        duration=int(info.get("duration") or 0),
        uploader=(info.get("uploader") or info.get("channel") or "").strip(),
        thumbnail=info.get("thumbnail") or "",
        is_opus=is_opus,
        source=source,
    )


async def search(query: str, limit: int = 5) -> list[Track]:
    """YouTube search → up to `limit` tracks (flat extraction, no download)."""
    if not yt_dlp_available():
        raise DownloadFailed("yt-dlp is not installed")

    def _run() -> list[Track]:
        import yt_dlp

        opts = _clean_opts()
        opts.update({"extract_flat": "in_playlist", "default_search": f"ytsearch{max(1, limit)}"})
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{max(1, limit)}:{query}", download=False)
        entries = (info or {}).get("entries") or []
        tracks: list[Track] = []
        for entry in entries:
            if not entry:
                continue
            video_id = entry.get("id")
            tracks.append(
                Track(
                    title=(entry.get("title") or "Untitled").strip(),
                    url=entry.get("url") or (f"https://www.youtube.com/watch?v={video_id}" if video_id else ""),
                    duration=int(entry.get("duration") or 0),
                    uploader=(entry.get("uploader") or entry.get("channel") or "").strip(),
                    thumbnail=entry.get("thumbnail") or (f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg" if video_id else ""),
                    is_opus=False,
                    source="youtube",
                )
            )
        return tracks[:limit]

    try:
        return await asyncio.to_thread(_run)
    except Exception as exc:  # noqa: BLE001 - yt-dlp raises broadly
        raise DownloadFailed(f"search failed: {str(exc)[:160]}") from exc


async def fetch_track(url: str, source: str = "url") -> Track:
    """Resolve a direct URL (video or playlist item) to a single Track."""
    if not yt_dlp_available():
        raise DownloadFailed("yt-dlp is not installed")

    def _run() -> Track:
        import yt_dlp

        opts = _clean_opts()
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get("_type") == "playlist":
            entries = [e for e in (info.get("entries") or []) if e]
            if not entries:
                raise DownloadFailed("playlist is empty")
            return _track_from_info(entries[0], source)
        return _track_from_info(info or {}, source)

    try:
        return await asyncio.to_thread(_run)
    except DownloadFailed:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DownloadFailed(f"could not fetch URL: {str(exc)[:160]}") from exc


async def download(track: Track, dest_dir: str) -> str:
    """Download audio for `track` into dest_dir; returns the local filepath."""
    if not yt_dlp_available():
        raise DownloadFailed("yt-dlp is not installed")
    if not track.url:
        raise DownloadFailed("track has no URL")
    os.makedirs(dest_dir, exist_ok=True)
    file_id = uuid.uuid4().hex[:12]
    outtmpl = os.path.join(dest_dir, f"{file_id}.%(ext)s")

    def _run() -> str:
        import yt_dlp

        opts = _clean_opts()
        opts.update({"outtmpl": outtmpl, "paths": None})
        opts.pop("paths", None)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(track.url, download=True)
            requested = ydl.prepare_filename(info or {})
        # The final file may have a different extension than prepare_filename guesses.
        stem = os.path.join(dest_dir, file_id)
        for ext in (".opus", ".webm", ".m4a", ".mp3", ".ogg", ".wav", ".mkv", ".mp4", ".weba", ".f140", ".f251"):
            candidate = stem + ext
            if os.path.isfile(candidate):
                return candidate
        if requested and os.path.isfile(requested):
            return requested
        # Last resort: newest file we created in dest_dir.
        best = ""
        best_time = 0.0
        for name in os.listdir(dest_dir):
            path = os.path.join(dest_dir, name)
            if name.startswith(file_id) and os.path.isfile(path):
                mtime = os.path.getmtime(path)
                if mtime > best_time:
                    best, best_time = path, mtime
        if not best:
            raise DownloadFailed("download produced no file")
        return best

    try:
        filepath = await asyncio.to_thread(_run)
    except DownloadFailed:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DownloadFailed(f"download failed: {str(exc)[:160]}") from exc
    track.filepath = filepath
    return filepath


async def radio_entries(mix_url: str, limit: int = 5) -> list[Track]:
    """Flat-extract a YouTube radio/mix playlist (used by autoplay)."""
    if not yt_dlp_available():
        return []

    def _run() -> list[Track]:
        import yt_dlp

        opts = _clean_opts()
        opts.update({"extract_flat": "in_playlist", "noplaylist": False})
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(mix_url, download=False)
        entries = (info or {}).get("entries") or []
        tracks = [_track_from_info(entry, "autoplay") for entry in entries if entry]
        return tracks[:limit]

    try:
        return await asyncio.to_thread(_run)
    except Exception:  # noqa: BLE001 - autoplay is best-effort
        return []