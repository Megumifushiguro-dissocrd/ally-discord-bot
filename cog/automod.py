"""Auto moderation: filter Discord invites and blocked words."""

import json
import os
import re

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "automod.json")

INVITE_RE = re.compile(r"(discord\.gg/|discord\.com/invite/|discordapp\.com/invite/)", re.IGNORECASE)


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


class AutoMod(commands.Cog, name="AutoMod"):
    """Basic automatic moderation for invites and blocked words."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _config(self, guild_id: int) -> dict:
        return _load().get(str(guild_id), {"invites": True, "badwords": []})

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None or not message.content:
            return
        me = message.guild.me
        if me is None or not message.channel.permissions_for(me).manage_messages:
            return
        if message.author.guild_permissions.manage_messages:
            return  # staff are exempt

        config = self._config(message.guild.id)
        reason = None
        if config.get("invites", True) and INVITE_RE.search(message.content):
            reason = "Discord invites are not allowed here."
        else:
            lowered = message.content.lower()
            for word in config.get("badwords", []):
                if word and word.lower() in lowered:
                    reason = "That word is not allowed here."
                    break
        if reason is None:
            return

        try:
            await message.delete()
        except discord.HTTPException:
            return
        try:
            await message.channel.send(
                embed=make_embed(
                    f"{E.SHIELD} AutoMod",
                    f"{message.author.mention} — {reason}",
                    color=BRAND,
                    footer="Ally AutoMod",
                ),
                delete_after=5,
            )
        except discord.HTTPException:
            pass

    @commands.group(name="automod", help="Configure auto moderation.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def automod(self, ctx: commands.Context) -> None:
        config = self._config(ctx.guild.id)
        words = config.get("badwords", [])
        embed = make_embed(
            f"{E.SHIELD} AutoMod settings",
            f"**Invite filter:** {'On' if config.get('invites', True) else 'Off'}\n"
            f"**Blocked words ({len(words)}):** {', '.join(f'`{w}`' for w in words) or 'None'}",
            color=BRAND,
            fields=[
                ("Commands", "`automod invites on|off`\n`automod addword <word>`\n`automod removeword <word>`", False),
            ],
            footer="Ally AutoMod",
        )
        await ctx.send(embed=embed)

    @automod.command(name="invites", help="Turn the invite filter on or off.", usage="automod invites <on|off>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def automod_invites(self, ctx: commands.Context, mode: str) -> None:
        mode = mode.lower()
        if mode not in {"on", "off"}:
            return await ctx.send(embed=error_embed("Invalid mode", "Use `on` or `off`."))
        data = _load()
        config = data.setdefault(str(ctx.guild.id), {"badwords": []})
        config["invites"] = mode == "on"
        _save(data)
        await ctx.send(embed=success_embed("AutoMod updated", f"Invite filter is now **{mode}**."))

    @automod.command(name="addword", help="Block a word in chat.", usage="automod addword <word>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def automod_addword(self, ctx: commands.Context, *, word: str) -> None:
        word = word.strip().lower()
        if not word:
            return await ctx.send(embed=error_embed("Empty word", "Give me a word to block."))
        data = _load()
        config = data.setdefault(str(ctx.guild.id), {"invites": True, "badwords": []})
        if word in config.setdefault("badwords", []):
            return await ctx.send(embed=error_embed("Already blocked", f"`{word}` is already on the list."))
        config["badwords"].append(word)
        _save(data)
        await ctx.send(embed=success_embed("Word blocked", f"Messages containing `{word}` will now be removed."))

    @automod.command(name="removeword", help="Unblock a word.", usage="automod removeword <word>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def automod_removeword(self, ctx: commands.Context, *, word: str) -> None:
        word = word.strip().lower()
        data = _load()
        config = data.setdefault(str(ctx.guild.id), {"invites": True, "badwords": []})
        if word not in config.get("badwords", []):
            return await ctx.send(embed=error_embed("Not blocked", f"`{word}` is not on the list."))
        config["badwords"].remove(word)
        _save(data)
        await ctx.send(embed=success_embed("Word unblocked", f"`{word}` can be used again."))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AutoMod(bot))
