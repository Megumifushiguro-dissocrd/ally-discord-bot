"""Components v2 views for music: now-playing card, search picker, queue pager, confirm.

Every view is a `discord.ui.LayoutView` (v2 components: Container/Section/
TextDisplay/Thumbnail) with real buttons, per the 1.6.0 "component v2" spec.
Buttons check DJ permissions before acting and answer ephemerally when denied.
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

import discord

import emoji as E
from music import controls
from music.state import load_state
from utils import AMBER, BRAND, EMERALD, ROSE, VIOLET, truncate

PICK_LIMIT = 5
CARD_TIMEOUT = 3600  # music card lives an hour of inactivity (views get GC'd after)


async def _denied(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        f"{E.LOCK} Only the DJ, a moderator or someone in my voice channel can do that.",
        ephemeral=True,
    )


def _progress_line(player: Any) -> str:
    track = player.current
    if track is None:
        return f"{E.SPEAKER} *Nothing playing — add songs with* `play`"
    loop = player.queue.loop
    loop_text = {"off": "", "track": f" {E.LOOP_ONE}", "queue": f" {E.LOOP}"}[loop]
    elapsed = int(max(0, time.time() - player.started_at)) if player.started_at else 0
    progress = ""
    if track.duration > 0:
        pct = min(100, int(elapsed / track.duration * 100))
        filled = max(0, min(10, pct // 10))
        bar = "▬" * filled + "🔘" + "▬" * (9 - filled)
        progress = f"\n{bar} `{track.duration_text}`"
    return (
        f"{E.NOTE} **{truncate(track.title, 70)}**{loop_text}\n"
        f"{E.CLOCK} `{track.duration_text}` • {E.MEMBER} {truncate(track.requested_name or 'unknown', 24)}"
        f"{progress}"
    )


class MusicCardView(discord.ui.LayoutView):
    """Now-playing card with playback buttons (v2 components)."""

    def __init__(self, cog: Any, player: Any) -> None:
        super().__init__(timeout=CARD_TIMEOUT)
        self.cog = cog
        self.player = player

        state = load_state(player.guild.id)
        paused = player.is_paused()
        playing = player.is_playing()
        accent = EMERALD if (playing and not paused) else (AMBER if paused else BRAND)

        pause_btn = discord.ui.Button(
            label="Resume" if paused else ("Pause" if playing else "Play"),
            emoji=E.PLAY if (paused or not playing) else "⏸️",
            style=discord.ButtonStyle.success if (paused or not playing) else discord.ButtonStyle.secondary,
        )
        pause_btn.callback = self._pause_toggle
        skip_btn = discord.ui.Button(label="Skip", emoji=E.SKIP_NEXT, style=discord.ButtonStyle.primary)
        skip_btn.callback = self._skip
        loop_btn = discord.ui.Button(
            label=f"Loop: {player.queue.loop}",
            emoji=E.LOOP_ONE if player.queue.loop == "track" else E.LOOP,
            style=discord.ButtonStyle.secondary,
        )
        loop_btn.callback = self._loop
        shuffle_btn = discord.ui.Button(label="Shuffle", emoji=E.SHUFFLE, style=discord.ButtonStyle.secondary)
        shuffle_btn.callback = self._shuffle
        queue_btn = discord.ui.Button(label="Queue", emoji=E.QUEUE, style=discord.ButtonStyle.secondary)
        queue_btn.callback = self._queue
        stop_btn = discord.ui.Button(label="Stop", emoji=E.STOP, style=discord.ButtonStyle.danger)
        stop_btn.callback = self._stop

        body = discord.ui.TextDisplay(_progress_line(player))
        children: list[Any] = [discord.ui.TextDisplay(f"## {E.MUSIC} Now Playing — {player.guild.name}")]
        thumbnail = getattr(player.current, "thumbnail", "") if player.current else ""
        if thumbnail:
            children.append(
                discord.ui.Section(body, accessory=discord.ui.Thumbnail(media=str(thumbnail), description="album art"))
            )
        else:
            children.append(body)
        children.append(discord.ui.Separator())
        # Discord caps every ActionRow at 5 children — split into two rows.
        children.append(discord.ui.ActionRow(pause_btn, skip_btn, loop_btn))
        children.append(discord.ui.ActionRow(shuffle_btn, queue_btn, stop_btn))
        children.append(
            discord.ui.TextDisplay(
                f"{E.ENHANCE} `{state.enhance}` • {E.BITRATE} `{state.kbps or 'auto (VC)'}` kbps • "
                f"{E.SPEAKER} vol `{state.volume}%` • 24/7 `{'on' if state.twentyfour_seven else 'off'}` • "
                f"autoplay `{ 'on' if state.autoplay else 'off'}`"
            )
        )
        self.add_item(discord.ui.Container(*children, accent_color=accent))

    # ---- button plumbing -----------------------------------------------------------
    async def _guard(self, interaction: discord.Interaction) -> bool:
        state = load_state(self.player.guild.id)
        if controls.can_control(interaction.user, state, current_track=self.player.current):
            return True
        await _denied(interaction)
        return False

    async def _refresh(self) -> None:
        await self.cog.refresh_np_card(self.player)

    async def _pause_toggle(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        if self.player.is_playing() and not self.player.is_paused():
            self.player.pause()
        else:
            self.player.resume()
        await interaction.response.defer()
        await self._refresh()

    async def _skip(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        await interaction.response.defer()
        try:
            await self.player.skip()
        except Exception:  # noqa: BLE001
            await self._refresh()

    async def _loop(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        modes = ["off", "track", "queue"]
        current = self.player.queue.loop
        nxt = modes[(modes.index(current) + 1) % len(modes)] if current in modes else "off"
        self.player.set_loop(nxt)
        await interaction.response.defer()
        await self._refresh()

    async def _shuffle(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        count = self.player.shuffle()
        await interaction.response.send_message(f"{E.SHUFFLE} Shuffled {count} queued track(s).", ephemeral=True)

    async def _queue(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        view = QueuePagerView(self.cog, self.player, page=0)
        await interaction.response.send_message(view=view, ephemeral=True)

    async def _stop(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        await interaction.response.defer()
        await self.player.stop()
        await self._refresh()


class SearchPickerView(discord.ui.LayoutView):
    """Numbered buttons for picking among search results (v2 components)."""

    def __init__(self, cog: Any, tracks: list, on_pick: Callable[[int, discord.Interaction], Awaitable[None]]) -> None:
        super().__init__(timeout=120)
        self.cog = cog
        self.tracks = tracks[:PICK_LIMIT]
        self.on_pick = on_pick
        self.picked = -1

        lines = [f"**{i + 1}.** {truncate(t.title, 60)} `{t.duration_text}`" for i, t in enumerate(self.tracks)]
        buttons: list[discord.ui.Item] = []
        for index in range(len(self.tracks)):
            btn = discord.ui.Button(label=str(index + 1), style=discord.ButtonStyle.primary)
            btn.callback = self._make_callback(index)
            buttons.append(btn)
        cancel = discord.ui.Button(label="Cancel", emoji=E.CROSS_MARK, style=discord.ButtonStyle.danger)
        cancel.callback = self._cancel

        children: list[Any] = [
            discord.ui.TextDisplay(f"## {E.SEARCH_MUSIC} Pick a result"),
            discord.ui.TextDisplay("\n".join(lines)),
            discord.ui.Separator(),
            # Max 5 buttons per row: cancel gets its own row.
            discord.ui.ActionRow(*buttons),
            discord.ui.ActionRow(cancel),
        ]
        self.add_item(discord.ui.Container(*children, accent_color=VIOLET))

    def _make_callback(self, index: int):
        async def callback(interaction: discord.Interaction) -> None:
            if self.picked != -1:
                await interaction.response.send_message("Already picked — see the chosen result.", ephemeral=True)
                return
            self.picked = index
            await self.on_pick(index, interaction)
            await interaction.followup.send(
                f"{E.TICK} Added: **{truncate(self.tracks[index].title, 70)}**", ephemeral=True
            )

        return callback

    async def _cancel(self, interaction: discord.Interaction) -> None:
        self.picked = -2
        await interaction.response.edit_message(content=f"{E.CROSS_MARK} Search cancelled.", view=None)


class QueuePagerView(discord.ui.LayoutView):
    """Paginated queue list with ◀ ▶ buttons (v2 components)."""

    def __init__(self, cog: Any, player: Any, page: int = 0) -> None:
        super().__init__(timeout=180)
        self.cog = cog
        self.player = player
        self.page = page
        self._render()

    def _render(self) -> None:
        self.clear_items()
        pages = self.player.queue.pages(per_page=8)
        self.page = max(0, min(self.page, len(pages) - 1))
        page_items = pages[self.page]
        header = f"## {E.QUEUE} Queue — {len(self.player.queue)} track(s)"
        current = self.player.current
        if current is not None:
            header += f"\n**Now:** {truncate(current.title, 50)}"
        if not page_items:
            body_text = "*The queue is empty — add songs with* `play`"
        else:
            lines = []
            for offset, item in enumerate(page_items):
                index = self.page * 8 + offset + 1
                track = item.track
                lines.append(f"`{index}.` {truncate(track.title, 48)} `{track.duration_text}` — {truncate(track.requested_name or '?', 16)}")
            body_text = "\n".join(lines)

        prev_btn = discord.ui.Button(label="◀ Prev", style=discord.ButtonStyle.secondary, disabled=self.page == 0)
        next_btn = discord.ui.Button(label="Next ▶", style=discord.ButtonStyle.secondary, disabled=self.page >= len(pages) - 1)
        close_btn = discord.ui.Button(label="Close", emoji=E.CROSS_MARK, style=discord.ButtonStyle.danger)
        prev_btn.callback = self._prev
        next_btn.callback = self._next
        close_btn.callback = self._close

        children: list[Any] = [
            discord.ui.TextDisplay(header),
            discord.ui.TextDisplay(body_text),
            discord.ui.Separator(),
            discord.ui.ActionRow(prev_btn, next_btn, close_btn),
            discord.ui.TextDisplay(f"Page {self.page + 1}/{len(pages)}"),
        ]
        self.add_item(discord.ui.Container(*children, accent_color=BRAND))

    async def _guard(self, interaction: discord.Interaction) -> bool:
        state = load_state(self.player.guild.id)
        if controls.can_control(interaction.user, state, current_track=self.player.current):
            return True
        await _denied(interaction)
        return False

    async def _prev(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        self.page -= 1
        self._render()
        await interaction.response.edit_message(view=self)

    async def _next(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        self.page += 1
        self._render()
        await interaction.response.edit_message(view=self)

    async def _close(self, interaction: discord.Interaction) -> None:
        await interaction.response.edit_message(content=f"{E.TICK} Queue closed.", view=None)


class ConfirmView(discord.ui.LayoutView):
    """Generic ✅/❌ confirmation (used for stop/clear)."""

    def __init__(
        self,
        text: str,
        on_yes: Callable[[discord.Interaction], Awaitable[None]],
        on_no: Callable[[discord.Interaction], Awaitable[None]] | None = None,
    ) -> None:
        super().__init__(timeout=60)
        self.answered = False
        yes = discord.ui.Button(label="Yes", emoji=E.TICK, style=discord.ButtonStyle.success)
        no = discord.ui.Button(label="No", emoji=E.CROSS_MARK, style=discord.ButtonStyle.secondary)

        async def _yes(interaction: discord.Interaction) -> None:
            if self.answered:
                return
            self.answered = True
            await on_yes(interaction)

        async def _no(interaction: discord.Interaction) -> None:
            if self.answered:
                return
            self.answered = True
            if on_no is not None:
                await on_no(interaction)
            else:
                await interaction.response.edit_message(content=f"{E.CROSS_MARK} Cancelled.", view=None)

        yes.callback = _yes
        no.callback = _no
        self.add_item(
            discord.ui.Container(
                discord.ui.TextDisplay(text),
                discord.ui.Separator(),
                discord.ui.ActionRow(yes, no),
                accent_color=ROSE,
            )
        )