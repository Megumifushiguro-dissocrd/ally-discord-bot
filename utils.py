"""Shared helpers: styled embeds, formatting, durations and moderation checks."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Sequence

import discord

import emoji as E

# Brand colours
BRAND = 0x5865F2
SUCCESS = 0x2ECC71
ERROR = 0xED4245
WARNING = 0xF1C40F
INFO = 0x3498DB
DARK = 0x2B2D31

# Extra palette used for "insane" embeds across the new cogs.
VIOLET = 0x9B6BFF
CYAN = 0x36C9FF
EMERALD = 0x2ECC71
AMBER = 0xF5A623
ROSE = 0xFF5C8A
CRIMSON = 0xED4245
GOLD = 0xFFD166
OCEAN = 0x1ABC9C
SUNSET = 0xFF7A45
NEON_PINK = 0xFF66CC
AURORA = 0x7CF5D5
MIDNIGHT = 0x111827

PALETTE = [BRAND, VIOLET, CYAN, EMERALD, AMBER, ROSE, OCEAN, SUNSET, NEON_PINK, GOLD]
GRADIENT_BLURPLE = [0x5865F2, 0x6577F5, 0x7489F7, 0x8B9BFA, 0x9B6BFF, 0xB07BFF]
GRADIENT_AURORA = [0x7CF5D5, 0x36C9FF, 0x5865F2, 0x9B6BFF, 0xFF66CC]
GRADIENT_SUNSET = [0xFFD166, 0xFF9F43, 0xFF7A45, 0xFF5C8A, 0xED4245]

FOOTER_BRAND = "Ally • Made by Neel Madanlal"
MAX_FIELD_VALUE = 1024
MAX_FIELDS = 25
MAX_TITLE = 256
MAX_DESCRIPTION = 4096
MAX_FOOTER = 2048
MAX_AUTHOR = 256


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def truncate(text: Any, limit: int = 1024, suffix: str = "…") -> str:
    """Clip text to a maximum length (Discord limits)."""
    value = str(text)
    if limit <= 0:
        return ""
    if len(value) <= limit:
        return value
    if limit <= len(suffix):
        return value[:limit]
    return value[: limit - len(suffix)] + suffix


def humanize_number(value: float | int | None) -> str:
    """Format numbers compactly: 950 -> 950, 1234 -> 1.2k, 2500000 -> 2.5M."""
    if value is None:
        return "–"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    sign = "-" if number < 0 else ""
    number = abs(number)
    for suffix, size in (("B", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)):
        if number >= size:
            trimmed = f"{number / size:.1f}".rstrip("0").rstrip(".")
            return f"{sign}{trimmed}{suffix}"
    if number == int(number):
        return f"{sign}{int(number):,}"
    return f"{sign}{number:.2f}".rstrip("0").rstrip(".")


def progress_bar(value: float, maximum: float, length: int = 12, filled: str = "█", empty: str = "░") -> str:
    """Text progress bar like `██████░░░░░░ 50%`."""
    length = max(1, min(int(length), 30))
    maximum = max(float(maximum), 0.0001)
    ratio = max(0.0, min(1.0, float(value) / maximum))
    count = int(round(ratio * length))
    return f"{filled * count}{empty * (length - count)} {int(round(ratio * 100))}%"


def format_uptime(seconds: float | int) -> str:
    """Human readable uptime like `2d 5h 7m 9s`."""
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)


def bullet_list(items: Iterable[Any], limit: int = 15, bullet: str = "•") -> str:
    lines = [f"{bullet} {item}" for item in list(items)[:limit]]
    return "\n".join(lines) or "None"


def code_block(text: Any, language: str = "") -> str:
    body = str(text).replace("```", "``\u200b`")
    return f"```{language}\n{body}\n```"


def quote_text(text: Any) -> str:
    return "\n".join(f"> {line}" for line in str(text).splitlines() or [""])


def relative(dt: datetime | None) -> str:
    if dt is None:
        return "Unknown"
    return discord.utils.format_dt(dt, "R")


def short_date(dt: datetime | None) -> str:
    if dt is None:
        return "Unknown"
    return discord.utils.format_dt(dt, "d")


def full_date(dt: datetime | None) -> str:
    if dt is None:
        return "Unknown"
    return discord.utils.format_dt(dt, "F")


def parse_color(value: str) -> int | None:
    """Parse #rgb, #rrggbb, 0xrrggbb or bare hex into an int colour."""
    text = (value or "").strip().lower()
    if text.startswith("0x"):
        text = text[2:]
    text = text.lstrip("#")
    if len(text) == 3 and all(c in "0123456789abcdef" for c in text):
        text = "".join(c * 2 for c in text)
    if len(text) != 6 or any(c not in "0123456789abcdef" for c in text):
        return None
    return int(text, 16)


def gradient_color(seed: str | int | None = None) -> int:
    """Deterministic palette colour from a seed (for rank, profile, etc.)."""
    if seed is None:
        return BRAND
    digest = hashlib.sha256(str(seed).encode("utf-8")).digest()
    return PALETTE[digest[0] % len(PALETTE)]


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Embed builders
# ---------------------------------------------------------------------------
def make_embed(
    title: str | None = None,
    description: str | None = None,
    *,
    color: int = BRAND,
    footer: str | None = None,
    footer_icon: str | discord.Asset | None = None,
    author: discord.abc.User | str | None = None,
    author_icon: str | discord.Asset | None = None,
    thumbnail: str | discord.Asset | None = None,
    image: str | discord.Asset | None = None,
    fields: Sequence[Any] | None = None,
    timestamp: bool = True,
    url: str | None = None,
) -> discord.Embed:
    """Build a rich, safely clipped embed with Ally's consistent look.

    Fields may be `(name, value, inline)` or `(name, value)` tuples. Discord's
    hard limits (title 256, description 4096, fields 25/1024/256, footer 2048)
    are enforced so big dynamic embeds never fail to send.
    """
    embed = discord.Embed(
        title=truncate(title, MAX_TITLE) if title is not None else None,
        description=truncate(description, MAX_DESCRIPTION) if description is not None else None,
        color=color,
        timestamp=discord.utils.utcnow() if timestamp else None,
        url=url,
    )
    icon: str | None = None
    if author is not None:
        if isinstance(author, str):
            embed.set_author(name=truncate(author, MAX_AUTHOR), icon_url=author_icon)
            icon = str(author_icon) if author_icon else None
        else:
            avatar = getattr(author, "display_avatar", None)
            embed.set_author(name=truncate(str(author), MAX_AUTHOR), icon_url=avatar)
            icon = str(avatar) if avatar else None
    elif author_icon:
        icon = str(author_icon)

    if fields:
        for entry in list(fields)[:MAX_FIELDS]:
            if len(entry) == 3:
                name, value, inline = entry
            else:
                name, value = entry
                inline = False
            value = str(value) if value not in (None, "") else "-"
            embed.add_field(
                name=truncate(name or "-", MAX_TITLE),
                value=truncate(value, MAX_FIELD_VALUE),
                inline=bool(inline),
            )
    if thumbnail is not None:
        embed.set_thumbnail(url=str(thumbnail))
    if image is not None:
        embed.set_image(url=str(image))
    footer_text = footer or FOOTER_BRAND
    footer_icon_url = str(footer_icon) if footer_icon else icon
    embed.set_footer(text=truncate(footer_text, MAX_FOOTER), icon_url=footer_icon_url)
    return embed


def success_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.TICK} {title}", description, color=SUCCESS, **kwargs)


def error_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.CROSS} {title}", description, color=ERROR, **kwargs)


def warn_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.WARN} {title}", description, color=WARNING, **kwargs)


def info_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    return make_embed(f"{E.INFO} {title}", description, color=INFO, **kwargs)


def fancy_embed(
    title: str,
    description: str = "",
    *,
    color: int | None = None,
    seed: str | int | None = None,
    author: discord.abc.User | str | None = None,
    target: discord.abc.User | None = None,
    footer: str = FOOTER_BRAND,
    badge: str = "",
    fields: Sequence[Any] | None = None,
    image: str | discord.Asset | None = None,
    thumbnail: str | discord.Asset | None = None,
    timestamp: bool = True,
) -> discord.Embed:
    """Hero-style embed with author header, gradient palette colour and optional target avatar."""
    heading = f"{badge} {title}".strip()
    thumb = thumbnail if thumbnail is not None else (getattr(target, "display_avatar", None) if target is not None else None)
    return make_embed(
        heading,
        description,
        color=color if color is not None else gradient_color(seed if seed is not None else (title + str(seed or ""))),
        author=author,
        thumbnail=thumb,
        image=image,
        fields=fields,
        footer=footer,
        timestamp=timestamp,
    )


def stat_fields(pairs: Sequence[tuple[str, Any]], inline: bool = True) -> list[tuple[str, str, bool]]:
    """Build bold value fields from `(label, value)` pairs."""
    return [(label, f"**{value}**", inline) for label, value in pairs]


def mod_embed(
    action: str,
    icon: str,
    target: discord.abc.User,
    moderator: discord.abc.User,
    reason: str,
    *,
    extra: list[tuple[str, str, bool]] | None = None,
    color: int = BRAND,
) -> discord.Embed:
    """Consistent moderation log embed (ban, kick, timeout, warn...)."""
    fields = [
        (f"{E.MEMBER} Target", f"{target.mention}\n`{target}` ({target.id})", True),
        (f"{E.SHIELD} Moderator", f"{moderator.mention}\n`{moderator}` ({moderator.id})", True),
        (f"{E.LIST} Reason", reason or "No reason provided", False),
    ]
    if extra:
        fields.extend(extra)
    return make_embed(
        f"{icon} {action}",
        color=color,
        author=moderator,
        thumbnail=getattr(target, "display_avatar", None),
        fields=fields,
        footer=f"Ally Moderation • {action}",
    )


# ---------------------------------------------------------------------------
# Duration helpers
# ---------------------------------------------------------------------------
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


def format_duration_left(seconds: float | int) -> str:
    return format_duration(timedelta(seconds=max(0, int(seconds))))


# ---------------------------------------------------------------------------
# Moderation checks
# ---------------------------------------------------------------------------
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


def role_problem(ctx: Any, member: discord.Member, role: discord.Role) -> str | None:
    """Shared role hierarchy / assignability check (used by roles & role tasks)."""
    author = ctx.author
    guild = ctx.guild
    if role.is_default():
        return "You can't assign the `@everyone` role."
    if role.managed:
        return "That role is managed by an integration and can't be given manually."
    if role >= guild.me.top_role:
        return f"My highest role is not above **{role.name}**."
    if isinstance(author, discord.Member) and author.id != guild.owner_id and author.top_role <= role:
        return f"Your highest role is not above **{role.name}**."
    if isinstance(author, discord.Member) and author.id != guild.owner_id:
        if member.id == guild.owner_id:
            return "You can't change the server owner's roles."
        if author.top_role <= member.top_role and author.id != member.id:
            return f"Your highest role is not above **{member.top_role.name}**."
    return None


def paginate(items: Sequence[Any], per_page: int = 10) -> list[list[Any]]:
    if per_page <= 0:
        return [list(items)]
    return [list(items[i : i + per_page]) for i in range(0, len(items), per_page)] or [[]]
