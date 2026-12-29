"""Ally Music — YouTube → .opus streaming at voice-channel bitrate, with enhancement.

Pipeline (per the project spec):
  1. Request the song from YouTube with yt-dlp (bestaudio, opus preferred)
  2. Set the encode kbps according to the voice channel's bitrate
  3. Enhance it (loudnorm / bass / nightcore / vapor presets via ffmpeg filters)
  4. Play it through discord.py 2.7 voice (FFmpegOpusAudio, davey-encrypted)

Modules: errors, models, ffmpeg, downloader, enhance, encoder, queue,
autoplay, state, history, radio, notes, controls, player, views.
"""

from music.errors import MusicError, MusicPermission, MusicUnavailable
from music.models import Track

__all__ = ["MusicError", "MusicPermission", "MusicUnavailable", "Track"]