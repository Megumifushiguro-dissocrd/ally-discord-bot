"""Components v2 helpers (top-level module) — shared builders for LayoutView UI.

discord.py 2.7 "v2 components" (Container / Section / TextDisplay / Thumbnail /
MediaGallery / Separator) give the bot Discord's modern message UI. Every helper
here returns plain items so cogs can compose them, and `safe_send` falls back to
a classic embed + View when a channel or client rejects v2 payloads.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Sequence

import discord

from utils import BRAND, truncate

ACCENT = BRAND
BUTTON_STYLE = discord.ButtonStyle


def text(content: str, limit: int = 3800) -> discord.ui.TextDisplay:
    return discord.ui.TextDisplay(truncate(content, limit))


def heading(content: str) -> discord.ui.TextDisplay:
    return discord.ui.TextDisplay(f"## {truncate(content, 200)}")


def section(body: str, image_url: str | None = None, *, accent: bool = True) -> discord.ui.Section:
    """Text block with an optional thumbnail accessory."""
    display = discord.ui.TextDisplay(truncate(body, 3800))
    if image_url:
        accessory: Any = discord.ui.Thumbnail(media=str(image_url), description="thumbnail")
        return discord.ui.Section(display, accessory=accessory)
    return discord.ui.Section(display)


def separator(*, spacing: str = "small") -> discord.ui.Separator:
    spacing_map = {
        "small": discord.SeparatorSpacing.small,
        "large": discord.SeparatorSpacing.large,
    }
    return discord.ui.Separator(spacing=spacing_map.get(spacing, discord.SeparatorSpacing.small))


def button(
    label: str,
    *,
    emoji: str | None = None,
    style: discord.ButtonStyle = discord.ButtonStyle.secondary,
    row: int = 0,
    disabled: bool = False,
    callback: Callable[[discord.Interaction], Awaitable[None]] | None = None,
    custom_id: str | None = None,
) -> discord.ui.Button:
    btn = discord.ui.Button(
        label=truncate(label, 72),
        emoji=emoji,
        style=style,
        row=row,
        disabled=disabled,
        custom_id=custom_id,
    )
    if callback is not None:
        btn.callback = callback
    return btn


def action_row(*buttons: discord.ui.Item, row: int | None = None) -> discord.ui.ActionRow:
    if row is not None:
        for index, btn in enumerate(buttons):
            if isinstance(btn, discord.ui.Button):
                btn.row = row
    return discord.ui.ActionRow(*buttons)


def container(*children: discord.ui.Item, accent: int = ACCENT) -> discord.ui.Container:
    return discord.ui.Container(*children, accent_color=accent)


def card(
    title: str,
    body: str,
    *,
    image_url: str | None = None,
    accent: int = ACCENT,
    rows: Sequence[discord.ui.ActionRow] = (),
) -> discord.ui.Container:
    """A v2 'card': heading + body (with thumbnail) + optional button rows."""
    children: list[Any] = [heading(title)]
    if image_url:
        children.append(section(body, image_url))
    else:
        children.append(discord.ui.TextDisplay(truncate(body, 3800)))
    for sep_row in rows:
        children.append(separator())
        children.append(sep_row)
    return container(*children, accent=accent)


async def safe_send(
    channel: Any,
    view: discord.ui.LayoutView | discord.ui.View,
    *,
    embed: discord.Embed | None = None,
    content: str | None = None,
    **kwargs: Any,
) -> discord.Message:
    """Send a (possibly v2) view; fall back to a plain embed send on failure.

    Returns the sent message so callers can later `message.edit(view=...)`.
    """
    try:
        return await channel.send(content=content, embed=embed, view=view, **kwargs)
    except discord.HTTPException:
        if embed is None:
            raise
        return await channel.send(content=content, embed=embed, **kwargs)


async def safe_edit(
    message: discord.Message,
    view: discord.ui.LayoutView | discord.ui.View | None = None,
    *,
    embed: discord.Embed | None = None,
    content: str | None = None,
) -> None:
    """Edit a message with a (possibly v2) view, falling back gracefully."""
    try:
        await message.edit(content=content, embed=embed, view=view)
    except discord.HTTPException:
        try:
            await message.edit(content=content, embed=embed, view=None)
        except discord.HTTPException:
            pass