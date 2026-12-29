"""Shared helpers: styled embeds, duration parsing and moderation checks."""

from __future__ import annotations

import re
from datetime import timedelta

import discord

import emoji as E

# Brand colours
BRAND = 0x5865F2
SUCCESS = 0x2ECC71
ERROR = 0xED4245
WARNING = 0xF1C40F
INFO = 0x3498DB
DARK = 0x2B2D31

FOOTER_BRAND = "Ally"
MAX_FIELD_VALUE = 1024


def make_embed(
    title: str | None = None,
    description: str | None = None,
    *,
    color: int = BRAND,
    footer: str | None = None,
    author: discord.abc.User | None = None,
    thumbnail: str | discord.Asset | None = None,
    image: str | discord.Asset | None = None,
    fields: list[tuple[str, str, bool]] | None = None,
    timestamp: bool = True,
) -> discord.Embed:
    """Build a rich embed with Ally's consistent look."""
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=discord.utils.utcnow() if timestamp else None,
    )
    if author is not None:
        embed.set_author(name=str(author), icon_url=getattr(author, "display_avatar", None))
    if fields:
        for name, value, inline in fields:
            embed.add_field(name=name, value=str(value)[:MAX_FIELD_VALUE] or "-", inline=inline)
    if thumbnail is not None:
        embed.set_thumbnail(url=str(thumbnail))
    if image is not None:
        embed.set_image(url=str(image))
    embed.set_footer(text=footer or FOOTER_BRAND, icon_url=getattr(author, "display_avatar", None) if author is not None else None)
    return embed


def success_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.TICK} {title}", description, color=SUCCESS, **kwargs)


def error_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.CROSS} {title}", description, color=ERROR, **kwargs)


def warn_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.WARN} {title}", description, color=WARNING, **kwargs)


def info_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.INFO} {title}", description, color=INFO, **kwargs)


def mod_embed(
    action: str,
    icon: str,
    target: discord.abc.User,
    moderator: discord.abc.User,
    reason: str,
    *,
    extra: list[tuple[str, str, bool]] | None = None,
) -> discord.Embed:
    """Consistent moderation log embed (ban, kick, timeout, warn...)."""
    fields = [
        (f"{E.MEMBER} Target", f"{target.mention}\n`{target}` ({target.id})", False),
        (f"{E.SHIELD} Moderator", f"{moderator.mention}\n`{moderator}` ({moderator.id})", False),
        (f"{E.LIST} Reason", reason or "No reason provided", False),
    ]
    if extra:
        fields.extend(extra)
    return make_embed(
        f"{icon} {action}",
        color=BRAND,
        author=moderator,
        thumbnail=getattr(target, "display_avatar", None),
        fields=fields,
        footer=f"Ally Moderation • {action}",
    )


_DURATION_RE = re.compile(r"(\d+)\s*([smhdw])", re.IGNORECASE)
_DURATION_UNITS = {
    "s": "seconds",
    "m": "minutes",
    "h": "hours",
    "d": "days",
    "w": "weeks",
}


def parse_duration(text: str) -> timedelta | None:
    """Parse durations like '30s', '10m', '2h', '1d 12h'."""
    if not text:
        return None
    total = timedelta()
    matched = False
    for amount, unit in _DURATION_RE.findall(text):
        total += timedelta(**{_DURATION_UNITS[unit.lower()]: int(amount)})
        matched = True
    if not matched or total.total_seconds() <= 0:
        return None
    return total


def format_duration(delta: timedelta) -> str:
    """Human readable duration like '1h 3m 9s'."""
    seconds = int(delta.total_seconds())
    parts = []
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        if seconds >= size:
            amount, seconds = divmod(seconds, size)
            parts.append(f"{amount}{unit}")
    return " ".join(parts) or "0s"


def hierarchy_problem(author: discord.Member, target: discord.Member, me: discord.Member) -> str | None:
    """Return a reason the author can't moderate target, or None if allowed."""
    if author.id == target.id:
        return "You can't moderate yourself."
    if target.id == me.id:
        return "I can't moderate myself."
    if author.id != author.guild.owner_id and author.top_role <= target.top_role:
        return f"Your highest role is not above **{target.top_role.name}**."
    if target.top_role >= me.top_role and target.id != target.guild.owner_id:
        return f"My highest role is not above **{target.top_role.name}**."
    if author.id != author.guild.owner_id and target.id == target.guild.owner_id:
        return "You can't moderate the server owner."
    return None
