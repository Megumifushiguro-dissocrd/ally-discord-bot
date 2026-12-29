"""Reaction roles: assign roles when members react to a message."""

import json
import os

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "reactionroles.json")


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


class ReactionRoles(commands.Cog, name="ReactionRoles"):
    """Give roles based on reactions to messages."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def _handle(self, payload: discord.RawReactionActionEvent, add: bool) -> None:
        if payload.guild_id is None or self.bot.user is None or payload.user_id == self.bot.user.id:
            return
        mapping = _load().get(str(payload.guild_id), {}).get(str(payload.message_id), {})
        role_id = mapping.get(str(payload.emoji))
        if role_id is None:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return
        member = payload.member or guild.get_member(payload.user_id)
        role = guild.get_role(int(role_id))
        if member is None or role is None:
            return
        try:
            if add:
                await member.add_roles(role, reason="Reaction role")
            else:
                await member.remove_roles(role, reason="Reaction role removed")
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        await self._handle(payload, True)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent) -> None:
        await self._handle(payload, False)

    @commands.group(name="reactionrole", aliases=["rr"], help="Manage reaction roles.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def reactionrole(self, ctx: commands.Context) -> None:
        mapping = _load().get(str(ctx.guild.id), {})
        if not mapping:
            return await ctx.send(
                embed=make_embed(
                    f"{E.SMILE} Reaction roles",
                    "No reaction roles configured yet.",
                    color=BRAND,
                    fields=[("Commands", "`reactionrole add <message_id> <emoji> <role>`\n`reactionrole remove <message_id> <emoji>`\n`reactionrole list`", False)],
                )
            )
        lines = []
        for message_id, emojis in list(mapping.items())[:15]:
            for emoji_key, role_id in emojis.items():
                role = ctx.guild.get_role(int(role_id))
                lines.append(f"`{message_id}` {emoji_key} → {role.mention if role else f'deleted role ({role_id})'}")
        await ctx.send(
            embed=make_embed(
                f"{E.SMILE} Reaction roles ({len(mapping)} message(s))",
                "\n".join(lines),
                color=BRAND,
                footer="Ally ReactionRoles",
            )
        )

    @reactionrole.command(name="add", help="Add a reaction role.", usage="reactionrole add <message_id> <emoji> <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def add(self, ctx: commands.Context, message_id: int, emoji: str, role: discord.Role) -> None:
        if role.position >= ctx.guild.me.top_role.position:
            return await ctx.send(embed=error_embed("Role too high", "That role is above my highest role."))
        if role.is_default() or role.managed:
            return await ctx.send(embed=error_embed("Invalid role", "Choose a normal role I can assign."))

        data = _load()
        guild_data = data.setdefault(str(ctx.guild.id), {})
        message_data = guild_data.setdefault(str(message_id), {})
        message_data[emoji.strip()] = role.id
        _save(data)

        # Add the reaction to the target message when it's in this channel.
        try:
            target = await ctx.channel.fetch_message(message_id)
            await target.add_reaction(emoji.strip())
        except (discord.NotFound, discord.HTTPException, ValueError):
            pass

        await ctx.send(
            embed=success_embed(
                "Reaction role added",
                f"Reacting with {emoji} on message `{message_id}` now gives {role.mention}.",
            )
        )

    @reactionrole.command(name="remove", help="Remove a reaction role.", usage="reactionrole remove <message_id> <emoji>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def remove(self, ctx: commands.Context, message_id: int, emoji: str) -> None:
        data = _load()
        message_data = data.get(str(ctx.guild.id), {}).get(str(message_id), {})
        if emoji.strip() not in message_data:
            return await ctx.send(embed=error_embed("Not found", "That reaction role doesn't exist."))
        message_data.pop(emoji.strip())
        if not message_data:
            data[str(ctx.guild.id)].pop(str(message_id), None)
        _save(data)
        await ctx.send(embed=success_embed("Reaction role removed", f"{emoji} on `{message_id}` no longer gives a role."))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReactionRoles(bot))
