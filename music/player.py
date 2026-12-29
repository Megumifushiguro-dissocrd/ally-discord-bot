"""GuildPlayer — one per server: voice connection, queue, playback loop, np card."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Callable

import discord

from music import autoplay, encoder, enhance, history, queue as queue_mod
from music.errors import MusicUnavailable, NoActivePlayer
from music.models import Track
from music.queue import ServerQueue
from music.state import GuildMusicState, load_state

IDLE_DISCONNECT_SECONDS = 300  # leave after 5 min idle unless 24/7 is on


class GuildPlayer:
    """Owns playback for one guild. Created lazily by the music cog."""

    def __init__(self, cog: Any, guild: discord.Guild) -> None:
        self.cog = cog
        self.guild = guild
        self.queue = ServerQueue()
        self.current: Track | None = None
        self.started_at: float = 0.0
        self.np_message: discord.Message | None = None
        self._idle_task: asyncio.Task | None = None
        self._stopping = False

    # ---- state ------------------------------------------------------------------
    @property
    def state(self) -> GuildMusicState:
        return load_state(self.guild.id)

    @property
    def voice(self) -> discord.VoiceClient | None:
        vc = getattr(self.guild, "voice_client", None)
        if vc is not None and vc.is_connected():
            return vc
        return None

    @property
    def is_active(self) -> bool:
        return self.voice is not None

    def is_playing(self) -> bool:
        voice = self.voice
        return bool(voice and voice.is_playing())

    def is_paused(self) -> bool:
        voice = self.voice
        return bool(voice and voice.is_playing() and voice.is_paused())

    # ---- connection ---------------------------------------------------------------
    async def connect(self, channel: discord.VoiceChannel) -> discord.VoiceClient:
        existing = self.voice
        if existing is not None:
            if existing.channel is not None and existing.channel.id != channel.id:
                await existing.move_to(channel)
            return existing
        return await channel.connect(timeout=30.0, reconnect=True, self_deaf=True)

    async def disconnect(self, *, destroy_np: bool = True) -> None:
        self._stopping = True
        self._cancel_idle()
        voice = self.voice
        if voice is not None:
            try:
                voice.stop()
            except Exception:  # noqa: BLE001
                pass
            await voice.disconnect()
        self.current = None
        self.queue.clear()
        if destroy_np and self.np_message is not None:
            try:
                await self.np_message.edit(view=None)
            except discord.HTTPException:
                pass
            self.np_message = None
        self._stopping = False

    # ---- playback -------------------------------------------------------------------
    async def enqueue_and_maybe_play(self, track: Track, start_immediately: bool = False) -> bool:
        """Add a track; start playback if nothing is playing (and allowed)."""
        self.queue.add(track)
        voice = self.voice
        if voice is None:
            return False
        if not self.is_playing() and not self.is_paused():
            await self.play_next()
            return True
        return False

    async def play_next(self) -> Track | None:
        """Encode + play the next queued track. Returns what started (or None)."""
        voice = self.voice
        if voice is None:
            raise NoActivePlayer("I'm not connected to a voice channel.")
        self._cancel_idle()
        self.queue.snapshot_cycle()
        track = self.queue.next()
        if track is None:
            # Queue drained — autoplay?
            state = self.state
            if state.autoplay and self.current is not None:
                picks = await autoplay.related_tracks(self.current, limit=2)
                for pick in picks:
                    self.queue.add(pick)
                if len(self.queue):
                    track = self.queue.next()
            if track is None:
                await self._schedule_idle_disconnect()
                return None

        prepared = await self._prepare(track)
        self.current = track
        self.started_at = time.time()
        history.record(self.guild.id, track)
        self._stopping = False
        voice.play(prepared, after=self._after, bitrate=_play_bitrate(track))
        await self.cog.refresh_np_card(self)
        return track

    async def _prepare(self, track: Track) -> discord.FFmpegOpusAudio:
        """Build the FFmpegOpusAudio source: stream URL, pre-encoded file or converted."""
        state = self.state
        channel = self.voice.channel if self.voice else None
        kbps_override = state.kbps if state.kbps else None
        if track.source == "radio" and track.url:
            from music.ffmpeg import ffmpeg_exe

            kbps = kbps_override or (encoder.vc_bitrate_kbps(channel) if channel else 64)
            return discord.FFmpegOpusAudio(
                source=track.url,
                bitrate=kbps,
                executable=ffmpeg_exe(),
                before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
            )
        prepared = await encoder.prepare(
            track,
            channel,
            preset=state.enhance if state.enhance in enhance.preset_names() else "none",
            kbps_override=kbps_override,
            volume_pct=state.volume,
        )
        kwargs: dict[str, Any] = {"source": prepared.path, "executable": encoder.ffmpeg.ffmpeg_exe()}
        if prepared.codec == "copy":
            kwargs["codec"] = "copy"
        else:
            kwargs["bitrate"] = prepared.kbps
        return discord.FFmpegOpusAudio(**kwargs)

    async def _after(self, error: Exception | None) -> None:
        """discord.py `after` callback: advance the queue or handle failure."""
        if self._stopping:
            return
        if error is not None:
            print(f"Music playback error in {self.guild.name}: {error!r}", flush=True)
            await self.cog.send_playback_error(self.guild, error)
        try:
            await self.play_next()
        except MusicUnavailable as exc:
            await self.cog.send_playback_error(self.guild, exc)
        except Exception as exc:  # noqa: BLE001 - never let playback die silently
            print(f"Music advance failed in {self.guild.name}: {exc!r}", flush=True)
            await self._schedule_idle_disconnect()

    # ---- controls -------------------------------------------------------------------
    def pause(self) -> None:
        voice = self.voice
        if voice and voice.is_playing() and not voice.is_paused():
            voice.pause()

    def resume(self) -> None:
        voice = self.voice
        if voice and voice.is_playing() and voice.is_paused():
            voice.resume()

    async def skip(self) -> Track | None:
        voice = self.voice
        if voice is None:
            raise NoActivePlayer("I'm not connected to a voice channel.")
        if voice.is_playing():
            voice.stop()  # triggers _after → next track
            return self.current
        return await self.play_next()

    async def stop(self, *, clear_queue: bool = True) -> None:
        voice = self.voice
        if clear_queue:
            self.queue.clear()
        if voice is not None and voice.is_playing():
            self._stopping = True
            voice.stop()
        await self._schedule_idle_disconnect()

    def set_loop(self, mode: str) -> str:
        return self.queue.set_loop(mode)

    def shuffle(self) -> int:
        return self.queue.shuffle()

    def remove(self, index: int) -> Track | None:
        return self.queue.remove(index)

    def clear(self) -> int:
        return self.queue.clear()

    # ---- idle management ---------------------------------------------------------------
    def _cancel_idle(self) -> None:
        if self._idle_task is not None and not self._idle_task.done():
            self._idle_task.cancel()
        self._idle_task = None

    async def _schedule_idle_disconnect(self) -> None:
        self._cancel_idle()
        state = self.state
        if state.twentyfour_seven:
            return
        self._idle_task = asyncio.create_task(self._idle_wait())

    async def _idle_wait(self) -> None:
        try:
            await asyncio.sleep(IDLE_DISCONNECT_SECONDS)
            voice = self.voice
            if voice is None:
                return
            # Leave only when nobody is listening.
            channel = voice.channel
            listeners = [m for m in (channel.members if channel else []) if not m.bot]
            if not listeners:
                await self.disconnect()
                await self.cog.send_idle_disconnect(self.guild)
        except asyncio.CancelledError:
            pass
        except Exception:  # noqa: BLE001
            pass


def _play_bitrate(track: Track) -> int:
    """play() bitrate hint — 128 is discord.py's default and fine for opus sources."""
    del track
    return 128