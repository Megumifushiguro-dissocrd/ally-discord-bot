"""Giveaways: button-based giveaways with automatic winners."""

import asyncio
import json
import os
import random
import time
from datetime import datetime, timezone

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, format_duration, make_embed, parse_duration, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "giveaways.json")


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


def _giveaway_embed(gw: dict) -> discord.Embed:
    end_time = datetime.fromtimestamp(gw["ends_at"], tz=timezone.utc)
    embed = make_embed(
        f"{E.GIFT} {gw['prize']}",
        f"Click the button below to enter!\nEnds {discord.utils.format_dt(end_time, 'R')}",
        color=BRAND,
        fields=[
            (f"{E.PARTY} Winners", str(gw["winners"]), True),
            (f"{E.USERS} Entries", str(len(gw.get("entries", []))), True),
            (f"{E.CROWN} Hosted by", f"<@{gw['host_id']}>", True),
        ],
        footer="Ally Giveaways • click Join to enter",
    )
    if gw.get("ended"):
        embed.color = 0x95A5A6
        embed.set_footer(text="Giveaway ended")
    return embed


class GiveawayView(discord.ui.View):
    def __init__(self, cog: "Giveaways", message_id: int) -> None:
        super().__init__(timeout=None)
        self.cog = cog
        self.message_id = message_id
        button = discord.ui.Button(
            label="Join giveaway",
            emoji=E.PARTY,
            style=discord.ButtonStyle.success,
            custom_id=f"gw_join_{message_id}",
        )
        button.callback = self.join
        self.add_item(button)

    async def join(self, interaction: discord.Interaction) -> None:
        await self.cog.handle_join(interaction, self.message_id)


class Giveaways(commands.Cog, name="Giveaways"):
    """Host giveaways with join buttons."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.tasks: dict[int, asyncio.Task] = {}

    async def cog_load(self) -> None:
        for gw in _load():
            if not gw.get("ended") and gw.get("message_id"):
                self.bot.add_view(GiveawayView(self, gw["message_id"]), message_id=gw["message_id"])
                self._schedule(gw)

    async def cog_unload(self) -> None:
        for task in self.tasks.values():
            task.cancel()
        self.tasks.clear()

    def _find(self, message_id: int) -> dict | None:
        return next((g for g in _load() if g.get("message_id") == message_id), None)

    def _update(self, gw: dict) -> None:
        data = _load()
        for i, item in enumerate(data):
            if item.get("message_id") == gw.get("message_id"):
                data[i] = gw
                break
        _save(data)

    def _schedule(self, gw: dict) -> None:
        message_id = gw.get("message_id")
        if message_id is None or message_id in self.tasks:
            return
        delay = max(0.0, gw["ends_at"] - time.time())
        self.tasks[message_id] = asyncio.create_task(self._end_later(message_id, delay))

    async def _end_later(self, message_id: int, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
            await self.end_giveaway(message_id)
        except asyncio.CancelledError:
            return
        except Exception as exc:
            print(f"Giveaway error: {exc}", flush=True)
        finally:
            self.tasks.pop(message_id, None)

    async def handle_join(self, interaction: discord.Interaction, message_id: int) -> None:
        gw = self._find(message_id)
        if gw is None:
            return await interaction.response.send_message("This giveaway no longer exists.", ephemeral=True)
        if gw.get("ended"):
            return await interaction.response.send_message("This giveaway has already ended.", ephemeral=True)
        entries = gw.setdefault("entries", [])
        if interaction.user.id in entries:
            entries.remove(interaction.user.id)
            self._update(gw)
            await interaction.response.send_message("You have left the giveaway.", ephemeral=True)
        else:
            entries.append(interaction.user.id)
            self._update(gw)
            await interaction.response.send_message(
                f"{E.PARTY} You're in! ({len(entries)} entr{'y' if len(entries) == 1 else 'ies'})", ephemeral=True
            )

    async def end_giveaway(self, message_id: int) -> dict | None:
        gw = self._find(message_id)
        if gw is None or gw.get("ended"):
            return None
        gw["ended"] = True
        entries = gw.get("entries", [])
        winners = random.sample(entries, min(gw["winners"], len(entries))) if entries else []
        gw["winner_ids"] = winners
        self._update(gw)

        channel = self.bot.get_channel(gw["channel_id"])
        if channel is not None:
            try:
                message = await channel.fetch_message(message_id)
                await message.edit(embed=_giveaway_embed(gw), view=None)
            except (discord.NotFound, discord.HTTPException):
                pass
            winner_text = ", ".join(f"<@{w}>" for w in winners) if winners else "No valid entries."
            try:
                await channel.send(
                    embed=make_embed(
                        f"{E.PARTY} Giveaway ended — {gw['prize']}",
                        f"**Winner(s):** {winner_text}",
                        color=BRAND,
                        footer="Ally Giveaways",
                    )
                )
            except discord.HTTPException:
                pass
        return gw

    @commands.command(name="giveaway", help="Start a giveaway.", usage="giveaway <duration> <winners> <prize>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def giveaway(self, ctx: commands.Context, duration: str, winners: int, *, prize: str) -> None:
        delta = parse_duration(duration)
        if delta is None:
            return await ctx.send(embed=error_embed("Invalid duration", "Use formats like `10m`, `2h`, `1d`."))
        if not 1 <= winners <= 20:
            return await ctx.send(embed=error_embed("Invalid winner count", "Choose between **1** and **20** winners."))

        gw = {
            "message_id": None,
            "channel_id": ctx.channel.id,
            "guild_id": ctx.guild.id,
            "prize": prize[:200],
            "winners": winners,
            "ends_at": time.time() + delta.total_seconds(),
            "entries": [],
            "ended": False,
            "host_id": ctx.author.id,
        }
        message = await ctx.send(embed=_giveaway_embed(gw))
        gw["message_id"] = message.id
        view = GiveawayView(self, message.id)
        self.bot.add_view(view, message_id=message.id)
        await message.edit(embed=_giveaway_embed(gw), view=view)
        data = _load()
        data.append(gw)
        _save(data)
        self._schedule(gw)
        await ctx.send(
            embed=success_embed(
                "Giveaway started",
                f"Prize: **{gw['prize']}** • ends in **{format_duration(delta)}** • {winners} winner(s).",
            )
        )

    @commands.command(name="giveawayend", help="End a giveaway early.", usage="giveawayend <message_id>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def giveawayend(self, ctx: commands.Context, message_id: int) -> None:
        gw = await self.end_giveaway(message_id)
        if gw is None:
            return await ctx.send(embed=error_embed("Not found", "No active giveaway with that message ID."))
        await ctx.send(embed=success_embed("Giveaway ended", f"Ended **{gw['prize']}** early."))

    @commands.command(name="reroll", help="Reroll a giveaway winner.", usage="reroll <message_id>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def reroll(self, ctx: commands.Context, message_id: int) -> None:
        gw = self._find(message_id)
        if gw is None:
            return await ctx.send(embed=error_embed("Not found", "No giveaway with that message ID."))
        if not gw.get("ended"):
            return await ctx.send(embed=error_embed("Still running", "End the giveaway before rerolling."))
        entries = gw.get("entries", [])
        if not entries:
            return await ctx.send(embed=error_embed("No entries", "Nobody entered this giveaway."))
        winner = random.choice(entries)
        gw["winner_ids"] = [winner]
        self._update(gw)
        await ctx.send(
            embed=make_embed(
                f"{E.PARTY} New winner — {gw['prize']}",
                f"{E.PARTY} <@{winner}> won the reroll!",
                color=BRAND,
                footer="Ally Giveaways",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Giveaways(bot))
