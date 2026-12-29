"""The .opus pipeline: VC-matched bitrate + enhancement, one ffmpeg pass.

Spec compliance:
  * yt-dlp requests the song from YouTube (opus-preferred bestaudio)
  * the encode kbps is set according to the voice channel's bitrate
  * the enhancement preset filters run in the same pass
  * already-opus sources with no enhancement/volume change are stream-copied
    (codec="copy") — zero quality loss, minimal CPU
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from music import enhance, ffmpeg
from music.errors import EncodeFailed
from music.models import Track

OPUS_MIN_KBPS = 24
OPUS_MAX_KBPS = 384
DEFAULT_SAMPLE_RATE = 48000


@dataclass
class PreparedAudio:
    path: str  # local .opus file (or the original downloaded file for copy mode)
    codec: str  # "copy" (already opus) or "libopus" (encoded now)
    kbps: int
    enhanced: bool = False


def vc_bitrate_kbps(channel) -> int:
    """Kbps to encode at, taken from the voice channel's configured bitrate."""
    try:
        raw = int(getattr(channel, "bitrate", 0) or 0)
    except (TypeError, ValueError):
        raw = 0
    kbps = raw // 1000 if raw else 64
    return max(OPUS_MIN_KBPS, min(OPUS_MAX_KBPS, kbps))


def cache_dir(guild_id: int) -> str:
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "music_cache")
    path = os.path.join(base, str(guild_id))
    os.makedirs(path, exist_ok=True)
    return path


def cleanup_file(path: str | None) -> None:
    """Delete a cached file, ignoring anything unexpected."""
    if not path or not os.path.isfile(path):
        return
    try:
        os.unlink(path)
    except OSError:
        pass


async def prepare(
    track: Track,
    channel,
    *,
    preset: str = enhance.DEFAULT_PRESET,
    kbps_override: int | None = None,
    volume_pct: int = 100,
) -> PreparedAudio:
    """Produce a playable .opus for `track` at the VC-matched bitrate."""
    kbps = int(kbps_override) if kbps_override else vc_bitrate_kbps(channel)
    kbps = max(OPUS_MIN_KBPS, min(OPUS_MAX_KBPS, kbps))
    volume_pct = max(0, min(200, int(volume_pct)))
    preset = enhance.normalize(preset)

    # Passthrough: already opus, nothing to change → let discord.py stream-copy.
    if track.is_opus and preset == "none" and volume_pct == 100 and not kbps_override and track.filepath:
        return PreparedAudio(path=track.filepath, codec="copy", kbps=kbps, enhanced=False)
    if not track.filepath:
        raise EncodeFailed("track has no downloaded file")

    filters = enhance.filter_chain(preset, volume_pct)
    out_path = os.path.join(cache_dir(_guild_of(channel)), f"{os.getpid()}-{abs(hash(track.url + track.title)) % 10**10}.opus")
    args = ["-y", "-i", track.filepath, "-vn", "-sn", "-dn"]
    if filters:
        args += ["-af", filters]
    args += [
        "-c:a", "libopus",
        "-b:a", f"{kbps}k",
        "-ar", str(DEFAULT_SAMPLE_RATE),
        "-ac", "2",
        "-f", "opus",
        out_path,
    ]
    code, stderr = await ffmpeg.run_ffmpeg(args, timeout=600.0)
    if code != 0 or not os.path.isfile(out_path):
        raise EncodeFailed(f"ffmpeg exited {code}: {stderr[-200:]}")
    return PreparedAudio(path=out_path, codec="libopus", kbps=kbps, enhanced=preset != "none")


def _guild_of(channel) -> int:
    guild = getattr(channel, "guild", None)
    return int(getattr(guild, "id", 0) or 0)


def stream_audio_source(url: str, kbps: int):
    """Build an FFmpegOpusAudio source for a live stream (radio) URL."""
    import discord

    return discord.FFmpegOpusAudio(
        source=url,
        codec=None,
        bitrate=kbps,
        executable=ffmpeg.ffmpeg_exe(),
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    )