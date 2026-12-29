"""Auto responders: custom trigger words with automatic replies."""

import json
import os

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "autoresponders.json")


def _load() -> dict:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


class AutoResponder(commands.Cog, name="AutoResponder"):
    """Reply automatically when a trigger word is mentioned."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None or not message.content:
            return
        if message.content.startswith(self.bot.prefix):
            return
        lowered = message.content.lower()
        responses = _load().get(str(message.guild.id), {})
        for trigger, response in responses.items():
            if trigger and trigger in lowered:
                try:
                    await message.reply(
                        embed=make_embed(
                            f"{E.SPARKLE} {trigger}",
                            response[:4000],
                            color=BRAND,
                            footer="Ally AutoResponder",
                        ),
                        mention_author=False,
                    )
                except discord.HTTPException:
                    pass
                break

    @commands.group(name="autoresponder", aliases=["ar"], help="Manage automatic replies.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def autoresponder(self, ctx: commands.Context) -> None:
        responses = _load().get(str(ctx.guild.id), {})
        if not responses:
            description = "No auto responders yet."
        else:
            description = "\n".join(f"`{k}` → {v[:60]}" for k, v in list(responses.items())[:15])
        await ctx.send(
            embed=make_embed(
                f"{E.SPARKLE} Auto responders ({len(responses)})",
                description,
                color=BRAND,
                footer="Ally AutoResponder",
            )
        )

    @autoresponder.command(name="add", help="Add a trigger and its reply.", usage="autoresponder add <trigger> | <response>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def add(self, ctx: commands.Context, *, text: str) -> None:
        if "|" not in text:
            return await ctx.send(embed=error_embed("Format", "Use: `autoresponder add <trigger> | <response>`"))
        trigger, response = (part.strip() for part in text.split("|", 1))
        if not trigger or not response:
            return await ctx.send(embed=error_embed("Format", "Both trigger and response are required."))
        data = _load()
        guild_data = data.setdefault(str(ctx.guild.id), {})
        guild_data[trigger.lower()] = response[:1500]
        _save(data)
        await ctx.send(
            embed=success_embed(
                "Auto responder saved",
                f"When someone says `{trigger}`, I'll reply.",
                fields=[(f"{E.DM} Response", response, False)],
            )
        )

    @autoresponder.command(name="remove", help="Remove a trigger.", usage="autoresponder remove <trigger>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def remove(self, ctx: commands.Context, *, trigger: str) -> None:
        data = _load()
        guild_data = data.get(str(ctx.guild.id), {})
        key = trigger.strip().lower()
        if key not in guild_data:
            return await ctx.send(embed=error_embed("Not found", f"No auto responder for `{trigger}`."))
        guild_data.pop(key)
        _save(data)
        await ctx.send(embed=success_embed("Auto responder removed", f"`{trigger}` will no longer get a reply."))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AutoResponder(bot))
