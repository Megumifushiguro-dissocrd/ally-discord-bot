"""Reminders: set a reminder and get pinged when it's due."""

import asyncio
import json
import os
import time

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, format_duration, make_embed, parse_duration, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "reminders.json")


def _load() -> list[dict]:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(data: list[dict]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


class Reminders(commands.Cog, name="Reminders"):
    """Personal reminders with natural durations."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.tasks: dict[int, asyncio.Task] = {}

    async def cog_load(self) -> None:
        for reminder in _load():
            self._schedule(reminder)

    async def cog_unload(self) -> None:
        for task in self.tasks.values():
            task.cancel()
        self.tasks.clear()

    def _remove(self, reminder_id: int) -> None:
        data = [r for r in _load() if r.get("id") != reminder_id]
        _save(data)

    def _schedule(self, reminder: dict) -> None:
        reminder_id = reminder.get("id")
        if reminder_id is None:
            return
        delay = max(0.0, reminder.get("due", 0) - time.time())
        self.tasks[reminder_id] = asyncio.create_task(self._deliver(reminder, delay))

    async def _deliver(self, reminder: dict, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
            channel = self.bot.get_channel(reminder["channel_id"])
            if channel is None:
                try:
                    channel = await self.bot.fetch_channel(reminder["channel_id"])
                except Exception:
                    channel = None
            if channel is not None:
                embed = make_embed(
                    f"{E.CLOCK} Reminder",
                    f"<@{reminder['user_id']}> {reminder['message']}",
                    color=BRAND,
                    footer="Ally Reminders",
                )
                await channel.send(embed=embed)
        except asyncio.CancelledError:
            return
        except Exception as exc:
            print(f"Reminder failed: {exc}", flush=True)
        finally:
            self.tasks.pop(reminder.get("id"), None)
            self._remove(reminder.get("id"))

    @commands.command(name="remind", help="Set a reminder (e.g. remind 10m drink water).", usage="remind <duration> <message>")
    @commands.guild_only()
    async def remind(self, ctx: commands.Context, duration: str, *, message: str) -> None:
        delta = parse_duration(duration)
        if delta is None:
            return await ctx.send(
                embed=error_embed("Invalid duration", "Use formats like `10m`, `2h`, `1d` or `1d 12h`.")
            )
        if delta.total_seconds() > 60 * 60 * 24 * 30:
            return await ctx.send(embed=error_embed("Too far away", "Reminders can be at most 30 days ahead."))

        data = _load()
        reminder_id = max((r.get("id", 0) for r in data), default=0) + 1
        reminder = {
            "id": reminder_id,
            "user_id": ctx.author.id,
            "channel_id": ctx.channel.id,
            "message": message[:500],
            "due": time.time() + delta.total_seconds(),
        }
        data.append(reminder)
        _save(data)
        self._schedule(reminder)
        await ctx.send(
            embed=success_embed(
                "Reminder set",
                f"I'll remind you in **{format_duration(delta)}**.",
                fields=[(f"{E.CLOCK} Message", message, False)],
            )
        )

    @commands.command(name="reminders", help="List your active reminders.", usage="reminders")
    async def reminders(self, ctx: commands.Context) -> None:
        mine = [r for r in _load() if r.get("user_id") == ctx.author.id]
        if not mine:
            return await ctx.send(embed=success_embed("No reminders", "You have no active reminders."))
        lines = []
        for r in mine[:15]:
            left = max(0, int(r.get("due", 0) - time.time()))
            lines.append(f"{E.CLOCK} **#{r['id']}** — in `{format_duration_left(left)}` • {r['message']}")
        await ctx.send(
            embed=make_embed(
                f"{E.CLOCK} Your reminders ({len(mine)})",
                "\n".join(lines),
                color=BRAND,
                footer="Ally Reminders",
            )
        )


def format_duration_left(seconds: int) -> str:
    parts = []
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        if seconds >= size:
            amount, seconds = divmod(seconds, size)
            parts.append(f"{amount}{unit}")
    return " ".join(parts) or "0s"


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Reminders(bot))
