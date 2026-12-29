"""Music cog: YouTube → .opus at VC bitrate, enhancement presets, radio, chiptune.

All interactive surfaces use Components v2 (LayoutView) buttons: the now-playing
card, the search picker and the queue pager. Bets are coins; songs are vibes.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from music import controls, downloader, encoder, enhance, ffmpeg, history, notes, radio
from music.errors import DownloadFailed, EncodeFailed, MusicError, MusicPermission, MusicUnavailable, NoActivePlayer
from music.models import Track
from music.player import GuildPlayer
from music.state import load_state, update as update_state
from music.views import ConfirmView, MusicCardView, QueuePagerView, SearchPickerView
from utils import (
    BRAND,
    CYAN,
    EMERALD,
    ROSE,
    VIOLET,
    error_embed,
    fancy_embed,
    info_embed,
    success_embed,
    truncate,
    warn_embed,
)

MUSIC_CACHE_NOTE = "cached files live in data/music_cache/ and are cleaned per track"


class Music(commands.Cog, name="Music"):
    """Full music playback: search, queue, buttons, enhancement, radio, chiptune."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.players: dict[int, GuildPlayer] = {}

    # ---- player registry ---------------------------------------------------------
    def player(self, guild: discord.Guild) -> GuildPlayer:
        player = self.players.get(guild.id)
        if player is None:
            player = GuildPlayer(self, guild)
            self.players[guild.id] = player
        return player

    @property
    def prefix(self) -> str:
        return getattr(self.bot, "prefix", "!")

    async def cog_unload(self) -> None:
        for player in list(self.players.values()):
            try:
                await player.disconnect(destroy_np=False)
            except Exception:  # noqa: BLE001
                pass

    # ---- shared helpers -----------------------------------------------------------
    async def refresh_np_card(self, player: GuildPlayer) -> None:
        """(Re)send or edit the now-playing v2 card for a guild."""
        message = player.np_message
        view = MusicCardView(self, player)
        try:
            if message is not None:
                await message.edit(view=view)
                return
            channel = self._np_channel(player.guild)
            if channel is not None:
                message = await channel.send(view=view)
                player.np_message = message
        except discord.HTTPException:
            player.np_message = None

    def _np_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        state = load_state(guild.id)
        if state.text_channel_id:
            channel = guild.get_channel(state.text_channel_id)
            if isinstance(channel, discord.TextChannel):
                return channel
        return guild.text_channels[0] if guild.text_channels else None

    async def send_playback_error(self, guild: discord.Guild, error: Exception) -> None:
        channel = self._np_channel(guild)
        if channel is None:
            return
        text = str(error)
        if isinstance(error, (DownloadFailed, EncodeFailed)):
            text = error.detail
        try:
            await channel.send(
                embed=error_embed(
                    "Playback problem",
                    f"{truncate(text, 300)}\nSkipping to the next track…",
                    footer="Ally Music • Made by Neel Madanlal",
                )
            )
        except discord.HTTPException:
            pass

    async def send_idle_disconnect(self, guild: discord.Guild) -> None:
        channel = self._np_channel(guild)
        if channel is None:
            return
        try:
            await channel.send(
                embed=info_embed(
                    "Left the voice channel",
                    "Nobody was listening, so I headed out. Use `247 on` to keep me around.",
                    footer="Ally Music",
                )
            )
        except discord.HTTPException:
            pass

    # ---- connection ------------------------------------------------------------------
    @commands.command(name="join", help="Make Ally join your voice channel.", usage="join", aliases=["summon", "stay"])
    @commands.guild_only()
    async def join(self, ctx: commands.Context) -> None:
        try:
            channel = controls.can_join(ctx)
        except MusicUnavailable as exc:
            return await ctx.send(embed=error_embed("Can't join", exc.detail, footer="Ally Music"))
        player = self.player(ctx.guild)
        try:
            await player.connect(channel)
        except discord.ClientException as exc:
            return await ctx.send(embed=error_embed("Voice error", str(exc)[:200], footer="Ally Music"))
        update_state(ctx.guild.id, text_channel_id=ctx.channel.id)
        await ctx.send(
            embed=success_embed(
                "Connected",
                f"{E.HEADPHONES} Joined **{channel.name}** — queue up with `{self.prefix}play <song>`.",
                footer="Ally Music • Made by Neel Madanlal",
            )
        )

    @commands.command(name="leave", help="Disconnect and clear the queue.", usage="leave", aliases=["dc", "exitvc"])
    @commands.guild_only()
    async def leave(self, ctx: commands.Context) -> None:
        player = self.players.get(ctx.guild.id)
        if player is None or not player.is_active:
            return await ctx.send(embed=warn_embed("Not connected", "I'm not in a voice channel here.", footer="Ally Music"))
        controls.require_control(ctx, load_state(ctx.guild.id))
        await player.disconnect()
        await ctx.send(embed=success_embed("Disconnected", "Queue cleared and voice channel left. 👋", footer="Ally Music"))

    # ---- playing ------------------------------------------------------------------------
    @commands.command(name="play", help="Play a song: YouTube link, search terms, radio station or stream URL.", usage="play <query|url|station>", aliases=["p"])
    @commands.guild_only()
    async def play(self, ctx: commands.Context, *, query: str) -> None:
        query = (query or "").strip()
        if not query:
            return await ctx.send(embed=error_embed("Nothing to play", f"Usage: `{self.prefix}play <song|url|station>`", footer="Ally Music"))
        try:
            channel = controls.can_join(ctx)
        except MusicUnavailable as exc:
            return await ctx.send(embed=error_embed("Can't play", exc.detail, footer="Ally Music"))
        player = self.player(ctx.guild)
        if not player.is_active:
            try:
                await player.connect(channel)
            except discord.ClientException as exc:
                return await ctx.send(embed=error_embed("Voice error", str(exc)[:200], footer="Ally Music"))
        update_state(ctx.guild.id, text_channel_id=ctx.channel.id)
        state = load_state(ctx.guild.id)

        # Radio station or stream URL → play live immediately.
        station = radio.resolve(query)
        if station is not None:
            station.requested_by = ctx.author.id
            station.requested_name = str(ctx.author)
            await player.enqueue_and_maybe_play(station)
            return await ctx.send(
                embed=success_embed("Tuning in", f"{E.RADIO} **{station.title}** — live radio at VC bitrate.", footer="Ally Music")
            )

        try:
            if downloader.is_url(query):
                track = await downloader.fetch_track(query)
                track.requested_by = ctx.author.id
                track.requested_name = str(ctx.author)
                await self._start_or_queue(ctx, player, track, state)
                return
            with_search = await downloader.search(query, limit=5)
        except DownloadFailed as exc:
            return await ctx.send(embed=error_embed("Search failed", exc.detail, footer="Ally Music"))

        if not with_search:
            return await ctx.send(embed=warn_embed("No results", f"Nothing found for `{truncate(query, 60)}`.", footer="Ally Music"))
        if len(with_search) == 1:
            track = with_search[0]
            track.requested_by = ctx.author.id
            track.requested_name = str(ctx.author)
            await self._start_or_queue(ctx, player, track, state)
            return

        async def on_pick(index: int, interaction: discord.Interaction) -> None:
            track = with_search[index]
            track.requested_by = ctx.author.id
            track.requested_name = str(ctx.author)
            await self._start_or_queue_ctx(ctx, player, track, state)

        view = SearchPickerView(self, with_search, on_pick)
        await ctx.send(view=view)

    async def _start_or_queue(self, ctx: commands.Context, player: GuildPlayer, track: Track, state: Any) -> None:
        await self._start_or_queue_ctx(ctx, player, track, state)

    async def _start_or_queue_ctx(self, ctx: commands.Context, player: GuildPlayer, track: Track, state: Any) -> None:
        nothing_playing = not player.is_playing() and not player.is_paused() and player.current is None and not len(player.queue)
        player.queue.add(track)
        if nothing_playing and not player.is_playing():
            try:
                started = await player.play_next()
            except (DownloadFailed, EncodeFailed, NoActivePlayer) as exc:
                detail = getattr(exc, "detail", str(exc))
                return await ctx.send(embed=error_embed("Can't start playback", truncate(detail, 300), footer="Ally Music"))
            if started is None:
                return await ctx.send(embed=warn_embed("Playback failed", "Could not start that track — see the error above.", footer="Ally Music"))
            await ctx.send(
                embed=fancy_embed(
                    "Now playing",
                    f"{E.NOTE} **{truncate(track.title, 80)}**\n"
                    f"{E.CLOCK} `{track.duration_text}` • requested by {ctx.author.mention}\n"
                    f"{E.ENHANCE} enhance: `{state.enhance}` • {E.BITRATE} kbps: auto (VC-matched)",
                    color=EMERALD,
                    badge=E.MUSIC,
                    author=ctx.author,
                    footer=f"Ally Music • cache: {MUSIC_CACHE_NOTE}",
                )
            )
            return
        await ctx.send(
            embed=success_embed(
                "Added to queue",
                f"{E.QUEUE} **{truncate(track.title, 80)}** `{track.duration_text}` — position **{len(player.queue)}**",
                footer="Ally Music",
            )
        )

    @commands.command(name="pause", help="Pause playback.", usage="pause")
    @commands.guild_only()
    async def pause(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        if not player.is_playing():
            return await ctx.send(embed=warn_embed("Nothing playing", "There's nothing to pause.", footer="Ally Music"))
        player.pause()
        await ctx.send(embed=info_embed("Paused", f"{E.PLAY} Use `resume` or the ▶ button on the card.", footer="Ally Music"))
        await self.refresh_np_card(player)

    @commands.command(name="resume", help="Resume playback.", usage="resume", aliases=["unpause", "continue"])
    @commands.guild_only()
    async def resume(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        if not player.is_paused():
            return await ctx.send(embed=warn_embed("Not paused", "Playback is already running.", footer="Ally Music"))
        player.resume()
        await ctx.send(embed=success_embed("Resumed", f"{E.PLAY} Back to the music.", footer="Ally Music"))
        await self.refresh_np_card(player)

    @commands.command(name="skip", help="Skip the current track.", usage="skip", aliases=["s", "next"])
    @commands.guild_only()
    async def skip(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        if not player.is_playing() and not len(player.queue):
            return await ctx.send(embed=warn_embed("Nothing to skip", "The queue is empty.", footer="Ally Music"))
        skipped = player.current.title if player.current else "the track"
        try:
            await player.skip()
        except NoActivePlayer as exc:
            return await ctx.send(embed=error_embed("Not connected", exc.detail, footer="Ally Music"))
        await ctx.send(embed=success_embed("Skipped", f"{E.SKIP_NEXT} Skipped **{truncate(skipped, 60)}**.", footer="Ally Music"))

    @commands.command(name="stop", help="Stop playback and clear the queue (asks first).", usage="stop")
    @commands.guild_only()
    async def stop(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)

        async def on_yes(interaction: discord.Interaction) -> None:
            await player.stop()
            await interaction.response.edit_message(
                content=f"{E.STOP} Stopped and cleared. Join again with `play`.", view=None
            )

        view = ConfirmView(f"{E.STOP} Stop playback **and clear the whole queue**?", on_yes)
        await ctx.send(view=view)

    @commands.command(name="queue", help="Show the queue with pager buttons.", usage="queue", aliases=["q", "list"])
    @commands.guild_only()
    async def queue(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        view = QueuePagerView(self, player, page=0)
        await ctx.send(view=view)

    @commands.command(name="np", help="Show the now-playing card with controls.", usage="np", aliases=["nowplaying"])
    @commands.guild_only()
    async def np(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        view = MusicCardView(self, player)
        message = await ctx.send(view=view)
        player.np_message = message  # future updates edit this card

    @commands.command(name="volume", help="Set playback volume (applies from the next track — opus encoding gain).", usage="volume <0-200>", aliases=["vol"])
    @commands.guild_only()
    async def volume(self, ctx: commands.Context, percent: int) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        percent = max(0, min(200, percent))
        update_state(ctx.guild.id, volume=percent)
        await ctx.send(
            embed=success_embed(
                "Volume set",
                f"{E.SPEAKER} **{percent}%** — applied when encoding the next track (pure-opus passthrough keeps original volume).",
                footer="Ally Music",
            )
        )

    @commands.command(name="loop", help="Loop mode: off, track or queue.", usage="loop <off|track|queue>", aliases=["repeat"])
    @commands.guild_only()
    async def loop(self, ctx: commands.Context, mode: str = "off") -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        mode = (mode or "off").lower()
        if mode not in ("off", "track", "queue"):
            return await ctx.send(embed=error_embed("Invalid mode", "Choose `off`, `track` or `queue`.", footer="Ally Music"))
        applied = player.set_loop(mode)
        icon = {"off": E.STOP, "track": E.LOOP_ONE, "queue": E.LOOP}[applied]
        await ctx.send(embed=success_embed("Loop updated", f"{icon} Loop mode: **{applied}**", footer="Ally Music"))
        await self.refresh_np_card(player)

    @commands.command(name="shuffle", help="Shuffle the queue.", usage="shuffle")
    @commands.guild_only()
    async def shuffle(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        count = player.shuffle()
        await ctx.send(embed=success_embed("Shuffled", f"{E.SHUFFLE} Mixed up {count} track(s).", footer="Ally Music"))

    @commands.command(name="remove", help="Remove a track from the queue by position.", usage="remove <position>")
    @commands.guild_only()
    async def remove(self, ctx: commands.Context, position: int) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)
        track = player.remove(position - 1)
        if track is None:
            return await ctx.send(embed=error_embed("Bad position", f"The queue has {len(player.queue)} track(s).", footer="Ally Music"))
        await ctx.send(embed=success_embed("Removed", f"{E.TRASH if hasattr(E, 'TRASH') else '🗑️'} **{truncate(track.title, 60)}** is out of the queue.", footer="Ally Music"))

    @commands.command(name="clear", help="Clear the whole queue (asks first).", usage="clear")
    @commands.guild_only()
    async def clear(self, ctx: commands.Context) -> None:
        player = self._require_player(ctx)
        if player is None:
            return
        controls.require_control(ctx, load_state(ctx.guild.id), current_track=player.current)

        async def on_yes(interaction: discord.Interaction) -> None:
            count = player.clear()
            await interaction.response.edit_message(content=f"{E.TRASH if hasattr(E, 'TRASH') else '🗑️'} Cleared {count} track(s). Current song keeps playing.", view=None)

        view = ConfirmView(f"{E.QUEUE} Clear all **{len(player.queue)}** queued track(s)?", on_yes)
        await ctx.send(view=view)

    @commands.command(name="history", help="Show recently played tracks.", usage="history", aliases=["recent"])
    @commands.guild_only()
    async def history(self, ctx: commands.Context) -> None:
        recent = history.recent(ctx.guild.id, limit=10)
        if not recent:
            return await ctx.send(embed=info_embed("No history", "Nothing has played in this server yet.", footer="Ally Music"))
        lines = [f"`{i}.` {truncate(t.title, 55)} — {truncate(t.requested_name or '?', 18)}" for i, t in enumerate(recent, 1)]
        await ctx.send(
            embed=fancy_embed(
                f"{E.CLOCK} Recently played",
                "\n".join(lines),
                color=CYAN,
                badge=E.HISTORY if hasattr(E, "HISTORY") else E.CLOCK,
                footer="Ally Music • history",
            )
        )

    # ---- settings ------------------------------------------------------------------------
    @commands.command(name="dj", help="Set (or clear) the DJ role that can control music.", usage="dj <role|off>", aliases=["djrole"])
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def dj(self, ctx: commands.Context, role: discord.Role | None = None) -> None:
        if role is None or role.name.lower() in ("off", "clear", "none"):
            update_state(ctx.guild.id, dj_role_id=0)
            return await ctx.send(embed=success_embed("DJ role cleared", "Only mods/owner/same-VC can control music now.", footer="Ally Music"))
        if role >= ctx.guild.me.top_role:
            return await ctx.send(embed=error_embed("Role too high", "Pick a role below mine.", footer="Ally Music"))
        update_state(ctx.guild.id, dj_role_id=role.id)
        await ctx.send(embed=success_embed("DJ role set", f"{role.mention} can now control the music.", footer="Ally Music"))

    @commands.command(name="247", help="Keep Ally in the voice channel 24/7.", usage="247 <on|off>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def twentyfour(self, ctx: commands.Context, enabled: str) -> None:
        value = (enabled or "").lower() in ("on", "yes", "true", "enable")
        update_state(ctx.guild.id, twentyfour_seven=value)
        await ctx.send(
            embed=success_embed(
                "24/7 mode",
                f"I'll {'stay connected forever' if value else 'leave after 5 idle minutes'}.",
                footer="Ally Music",
            )
        )

    @commands.command(name="autoplay", help="Auto-play related tracks when the queue ends.", usage="autoplay <on|off>", aliases=["ap"])
    @commands.guild_only()
    async def autoplay(self, ctx: commands.Context, enabled: str) -> None:
        value = (enabled or "").lower() in ("on", "yes", "true", "enable")
        update_state(ctx.guild.id, autoplay=value)
        await ctx.send(
            embed=success_embed(
                "Autoplay",
                f"Related-track autoplay is now **{'on' if value else 'off'}**.",
                footer="Ally Music",
            )
        )

    @commands.command(name="enhance", help="Audio enhancement preset applied before encoding.", usage="enhance <preset|list>", aliases=["fx"])
    @commands.guild_only()
    async def enhance_cmd(self, ctx: commands.Context, preset: str = "list") -> None:
        player = self.players.get(ctx.guild.id)
        state = load_state(ctx.guild.id)
        if (preset or "").lower() == "list":
            lines = [f"`{name}` — {describe}" for name, describe in ((n, enhance.describe(n)) for n in enhance.preset_names())]
            return await ctx.send(
                embed=info_embed(
                    f"{E.ENHANCE} Enhancement presets",
                    "\n".join(lines) + f"\n\nCurrent: **{state.enhance}**",
                    footer="Ally Music • enhance",
                )
            )
        if not enhance.is_valid(preset):
            return await ctx.send(embed=error_embed("Unknown preset", f"Try `enhance list`. Current: **{state.enhance}**", footer="Ally Music"))
        if player is not None:
            controls.require_control(ctx, state, current_track=player.current)
        preset = enhance.normalize(preset)
        update_state(ctx.guild.id, enhance=preset)
        await ctx.send(
            embed=success_embed(
                "Enhancement set",
                f"{E.ENHANCE} **{preset}** — {enhance.describe(preset)}\nApplies from the next encoded track.",
                footer="Ally Music",
            )
        )

    @commands.command(name="kbps", help="Encoding bitrate: auto (follow the VC) or a fixed 24-384.", usage="kbps <auto|24-384>", aliases=["bitrate"])
    @commands.guild_only()
    async def kbps_cmd(self, ctx: commands.Context, value: str) -> None:
        player = self.players.get(ctx.guild.id)
        state = load_state(ctx.guild.id)
        if player is not None:
            controls.require_control(ctx, state, current_track=player.current)
        value = (value or "auto").lower()
        if value in ("auto", "vc", "default"):
            update_state(ctx.guild.id, kbps=0)
            return await ctx.send(embed=success_embed("Bitrate: auto", "Encoding follows the voice channel's bitrate.", footer="Ally Music"))
        if not value.isdigit() or not 24 <= int(value) <= 384:
            return await ctx.send(embed=error_embed("Invalid kbps", "Use `auto` or a number between 24 and 384.", footer="Ally Music"))
        update_state(ctx.guild.id, kbps=int(value))
        await ctx.send(embed=success_embed("Bitrate locked", f"Encoding at **{value} kbps** until changed.", footer="Ally Music"))

    @commands.command(name="musicconfig", help="Show this server's music configuration.", usage="musicconfig", aliases=["music", "musicstatus"])
    @commands.guild_only()
    async def musicconfig(self, ctx: commands.Context) -> None:
        state = load_state(ctx.guild.id)
        player = self.players.get(ctx.guild.id)
        vc = player.voice if player else None
        channel_line = f"**{vc.channel.name}**" if vc and vc.channel else "*not connected*"
        dj_role = ctx.guild.get_role(state.dj_role_id) if state.dj_role_id else None
        lines = [
            f"{E.HEADPHONES} Voice: {channel_line}",
            f"{E.QUEUE} Queued: **{len(player.queue) if player else 0}** track(s)",
            f"{E.ENHANCE} Enhance: **{state.enhance}**",
            f"{E.BITRATE} kbps: **{state.kbps or 'auto (VC)'}**",
            f"{E.SPEAKER} Volume: **{state.volume}%**",
            f"{E.LOOP} Loop: **{player.queue.loop if player else 'off'}**",
            f"{E.ROBOT if hasattr(E, 'ROBOT') else '🤖'} 24/7: **{'on' if state.twentyfour_seven else 'off'}** • autoplay: **{'on' if state.autoplay else 'off'}**",
            f"{E.DEVIL if hasattr(E, 'DEVIL') else '😈'} DJ role: {dj_role.mention if dj_role else '*none*'}",
        ]
        await ctx.send(
            embed=fancy_embed(
                f"{E.MUSIC} Music configuration",
                "\n".join(lines),
                color=VIOLET,
                badge=E.SETTINGS,
                footer="Ally Music • Made by Neel Madanlal",
            )
        )

    # ---- extras ------------------------------------------------------------------------------
    @commands.command(name="radio", help="Play internet radio: a station name, list, or any stream URL.", usage="radio <station|list|url>")
    @commands.guild_only()
    async def radio_cmd(self, ctx: commands.Context, *, query: str = "list") -> None:
        if (query or "").lower() == "list":
            stations = ", ".join(f"`{name}`" for name in radio.station_names())
            return await ctx.send(
                embed=info_embed(
                    f"{E.RADIO} Radio stations",
                    f"{stations}\n\nOr play any stream: `{self.prefix}radio https://example.com/stream.mp3`",
                    footer="Ally Music • radio",
                )
            )
        try:
            channel = controls.can_join(ctx)
        except MusicUnavailable as exc:
            return await ctx.send(embed=error_embed("Can't play", exc.detail, footer="Ally Music"))
        station = radio.resolve(query)
        if station is None:
            return await ctx.send(embed=error_embed("Unknown station", f"Try `radio list`, or paste a stream URL.", footer="Ally Music"))
        player = self.player(ctx.guild)
        if not player.is_active:
            await player.connect(channel)
        station.requested_by = ctx.author.id
        station.requested_name = str(ctx.author)
        await player.enqueue_and_maybe_play(station)
        await ctx.send(embed=success_embed("Tuning in", f"{E.RADIO} **{station.title}**", footer="Ally Music"))

    @commands.command(name="notes", help="Play a chiptune melody: notes C4 D#5 F3:2 and rests.", usage="notes <melody>", aliases=["chiptune"])
    @commands.guild_only()
    async def notes_cmd(self, ctx: commands.Context, *, melody: str) -> None:
        try:
            channel = controls.can_join(ctx)
            parsed = notes.parse_melody(melody)
        except MusicUnavailable as exc:
            return await ctx.send(embed=error_embed("Bad melody", exc.detail, footer="Ally Music"))
        player = self.player(ctx.guild)
        if not player.is_active:
            try:
                await player.connect(channel)
            except discord.ClientException as exc:
                return await ctx.send(embed=error_embed("Voice error", str(exc)[:200], footer="Ally Music"))
        length = notes.melody_length_seconds(parsed)
        track = Track(
            title=f"🎹 Chiptune ({len(parsed)} notes)",
            duration=int(length),
            uploader=str(ctx.author),
            source="notes",
            requested_by=ctx.author.id,
            requested_name=str(ctx.author),
        )
        # Synthesize the WAV, then route through the normal encoder pipeline.
        cache = encoder.cache_dir(ctx.guild.id)
        wav_path = os.path.join(cache, f"notes-{ctx.author.id}-{abs(hash(melody)) % 10**8}.wav")
        try:
            notes.synthesize_wav(parsed, wav_path)
        except OSError as exc:
            return await ctx.send(embed=error_embed("Synth failed", str(exc)[:200], footer="Ally Music"))
        track.filepath = wav_path
        track.is_opus = False
        player.queue.add(track)
        if not player.is_playing() and not player.is_paused():
            try:
                await player.play_next()
            except (EncodeFailed, NoActivePlayer) as exc:
                detail = getattr(exc, "detail", str(exc))
                return await ctx.send(embed=error_embed("Can't play melody", truncate(detail, 250), footer="Ally Music"))
        await ctx.send(
            embed=success_embed(
                "Chiptune queued",
                f"{E.MUSIC if hasattr(E, 'MUSIC') else E.NOTE} **{truncate(melody, 120)}**\n{E.CLOCK} ~{length:.1f}s • try `enhance nightcore` for maximum 8-bit chaos",
                footer="Ally Music • notes",
            )
        )

    # ---- utilities -------------------------------------------------------------------------
    def _require_player(self, ctx: commands.Context) -> GuildPlayer | None:
        player = self.players.get(ctx.guild.id)
        if player is None or not player.is_active:
            ctx.send(
                embed=warn_embed("Not connected", f"I'm not in a voice channel here. Use `{self.prefix}join` or `{self.prefix}play`.", footer="Ally Music")
            )
            return None
        return player

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState) -> None:
        """Leave when the last human leaves a non-24/7 channel."""
        if member.bot or member.guild is None:
            return
        player = self.players.get(member.guild.id)
        if player is None or not player.is_active:
            return
        vc = player.voice
        if vc is None or vc.channel is None:
            return
        if before.channel is None or before.channel.id != vc.channel.id:
            return
        listeners = [m for m in vc.channel.members if not m.bot]
        if listeners:
            return
        state = load_state(member.guild.id)
        if state.twentyfour_seven:
            return
        # Give people a moment to rejoin before vanishing.
        await asyncio.sleep(45)
        vc = player.voice
        if vc is not None and vc.channel is not None:
            if not [m for m in vc.channel.members if not m.bot]:
                await player.disconnect()
                await self.send_idle_disconnect(member.guild)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Music(bot))