"""Music error hierarchy — user-explainable failures only."""

from __future__ import annotations


class MusicError(Exception):
    """Base class for music failures."""


class MusicPermission(MusicError):
    """The user may not control playback (wrong VC, no DJ role, ...)."""


class MusicUnavailable(MusicError):
    """Playback cannot start (no voice channel, missing perms, download failed...)."""

    def __init__(self, detail: str = "") -> None:
        self.detail = detail
        super().__init__(detail or "Music is unavailable")


class QueueEmpty(MusicError):
    """The queue has nothing to play."""


class NoActivePlayer(MusicError):
    """Ally is not connected / has no player in this server."""


class DownloadFailed(MusicError):
    """yt-dlp could not fetch the track."""

    def __init__(self, detail: str = "") -> None:
        self.detail = detail
        super().__init__(detail or "Download failed")


class EncodeFailed(MusicError):
    """ffmpeg could not convert/enhance the track."""

    def __init__(self, detail: str = "") -> None:
        self.detail = detail
        super().__init__(detail or "Audio conversion failed")


class NoFFmpeg(MusicError):
    """Neither imageio-ffmpeg nor a system ffmpeg binary is available."""