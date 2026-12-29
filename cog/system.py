"""System cog: host + bot vitals via psutil, shown in a Components v2 card."""

from __future__ import annotations

import platform
import sys
import time
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from utils import (
    BRAND,
    CYAN,
    EMERALD,
    VIOLET,
    fancy_embed,
    info_embed,
    make_embed,
    progress_bar,
    truncate,
    warn_embed,
)
from components import safe_send

try:
    import psutil

    HAS_PSUTIL = True
except ImportError:  # pragma: no cover - psutil is a hard requirement now
    psutil = None  # type: ignore[assignment]
    HAS_PSUTIL = False


def _fmt_bytes(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024.0:
            return f"{num:,.1f} {unit}"
        num /= 1024.0
    return f"{num:,.1f} PB"


def _fmt_uptime(seconds: float) -> str:
    seconds = int(max(0, seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m {secs}s"


class SystemCardView(discord.ui.LayoutView):
    """v2 card: bot vitals on the left, host vitals on the right."""

    def __init__(self, bot: commands.Bot, host_lines: list[str] | None = None) -> None:
        super().__init__(timeout=120)
        uptime = _fmt_uptime(time.time() - getattr(bot, "started_at", time.time()))
        latency = bot.latency
        latency_text = f"{latency * 1000:.0f} ms" if latency and latency == latency and latency > 0 else "—"
        bot_lines = [
            f"{E.ROBOT if hasattr(E, 'ROBOT') else '🤖'} **Ally** v{getattr(bot, 'version', '?')}",
            f"{E.CLOCK} Uptime: **{uptime}** • Gateway: **{latency_text}**",
            f"{E.SERVERS} Servers: **{len(bot.guilds)}** • Users: **{sum(g.member_count or 0 for g in bot.guilds):,}**",
            f"{E.BOX} Cogs: **{len(bot.cogs)}** • Commands: **{len(bot.all_commands_flat()) if hasattr(bot, 'all_commands_flat') else len(bot.commands)}**",
            f"{E.BRAIN} AI: **{getattr(bot, 'model', 'gemini-3.1-flash-lite')}**",
        ]
        host = host_lines or ["*psutil not available — install requirements.txt*"]

        refresh = discord.ui.Button(label="Refresh", emoji=E.REFRESH, style=discord.ButtonStyle.secondary)

        async def _refresh(interaction: discord.Interaction) -> None:
            fresh = SystemCardView(bot, _host_lines())
            await interaction.response.edit_message(view=fresh)

        refresh.callback = _refresh
        children: list[Any] = [
            discord.ui.TextDisplay(f"## {E.SETTINGS} Ally system status"),
            discord.ui.TextDisplay("\n".join(bot_lines)),
            discord.ui.Separator(),
            discord.ui.TextDisplay(f"### {E.CPU} Host"),
            discord.ui.TextDisplay("\n".join(host)),
            discord.ui.Separator(),
            discord.ui.ActionRow(refresh),
            discord.ui.TextDisplay(
                f"{E.PYTHON if hasattr(E, 'PYTHON') else '🐍'} Python {platform.python_version()} • "
                f"discord.py {discord.__version__} • {E.HEART if hasattr(E, 'HEART') else '💖'} Made by Neel Madanlal"
            ),
        ]
        self.add_item(discord.ui.Container(*children, accent_color=VIOLET))


def _host_lines() -> list[str]:
    if not HAS_PSUTIL:
        return ["*psutil not available*"]
    lines: list[str] = []
    try:
        cpu = psutil.cpu_percent(interval=0.2)
        lines.append(f"{E.CPU if hasattr(E, 'CPU') else '🖥️'} CPU: {progress_bar(cpu, 100, 10)} **{cpu:.0f}%** ({psutil.cpu_count()} cores)")
    except Exception:  # noqa: BLE001
        lines.append(f"{E.CPU if hasattr(E, 'CPU') else '🖥️'} CPU: —")
    try:
        mem = psutil.virtual_memory()
        lines.append(
            f"{E.MEMORY if hasattr(E, 'MEMORY') else '🧠'} RAM: {progress_bar(mem.percent, 100, 10)} **{mem.percent:.0f}%** "
            f"({_fmt_bytes(mem.used)} / {_fmt_bytes(mem.total)})"
        )
    except Exception:  # noqa: BLE001
        lines.append(f"{E.MEMORY if hasattr(E, 'MEMORY') else '🧠'} RAM: —")
    try:
        disk = psutil.disk_usage("/")
        lines.append(
            f"{E.DISK if hasattr(E, 'DISK') else '💽'} Disk: {progress_bar(disk.percent, 100, 10)} **{disk.percent:.0f}%** "
            f"({_fmt_bytes(disk.free)} free)"
        )
    except Exception:  # noqa: BLE001
        lines.append(f"{E.DISK if hasattr(E, 'DISK') else '💽'} Disk: —")
    try:
        boot = time.time() - psutil.boot_time()
        lines.append(f"{E.CLOCK if hasattr(E, 'CLOCK') else '🕒'} Host up: **{_fmt_uptime(boot)}** • {platform.system()} {platform.release()}")
    except Exception:  # noqa: BLE001
        pass
    return lines


class System(commands.Cog, name="System"):
    """Host and bot vitals in one rich card."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="allyinfo", help="Full system card: bot stats + host CPU/RAM/disk.", usage="allyinfo", aliases=["sysinfo", "systems", "hostinfo"])
    async def allyinfo(self, ctx: commands.Context) -> None:
        view = SystemCardView(self.bot, _host_lines())
        fallback = fancy_embed(
            f"{E.SETTINGS} Ally system status",
            "Bot and host vitals.",
            color=VIOLET,
            badge=E.ROBOT if hasattr(E, "ROBOT") else "🤖",
            footer="Made by Neel Madanlal",
        )
        await safe_send(ctx, view, embed=fallback)

    @commands.command(name="latency", help="Gateway + host latency check.", usage="latency")
    async def latency(self, ctx: commands.Context) -> None:
        started = time.perf_counter()
        message = await ctx.send(embed=info_embed("Pinging…", "Measuring round-trip time.", footer="Ally System"))
        round_trip = (time.perf_counter() - started) * 1000
        gateway = self.bot.latency * 1000 if self.bot.latency else 0
        host_line = ""
        if HAS_PSUTIL:
            try:
                host_line = f"{E.CPU if hasattr(E, 'CPU') else '🖥️'} Host CPU: **{psutil.cpu_percent(interval=0.1):.0f}%**"
            except Exception:  # noqa: BLE001
                host_line = ""
        await message.edit(
            embed=fancy_embed(
                "Pong!",
                f"{E.PING} Round trip: **{round_trip:.0f} ms**\n{E.CHART if hasattr(E, 'CHART') else '📊'} Gateway: **{gateway:.0f} ms**"
                + (f"\n{host_line}" if host_line else ""),
                color=EMERALD if gateway < 150 else BRAND,
                badge=E.PING,
                footer="Ally System • Made by Neel Madanlal",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(System(bot))