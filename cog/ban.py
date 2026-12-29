"""Ban system: ban, unban and ban list."""

import discord
from discord.ext import commands

import emoji as E
from utils import error_embed, hierarchy_problem, make_embed, mod_embed, success_embed, BRAND


class Ban(commands.Cog, name="Ban"):
    """Ban and unban members with clean embeds."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="ban", help="Ban a member from the server.", usage="ban <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            return await ctx.send(embed=error_embed("Can't ban", problem))

        try:
            await member.send(
                embed=make_embed(
                    f"{E.BAN} You were banned",
                    f"You have been banned from **{ctx.guild.name}**.",
                    color=BRAND,
                    fields=[(f"{E.LIST} Reason", reason, False)],
                    footer=f"{ctx.guild.name} Moderation",
                )
            )
        except (discord.Forbidden, discord.HTTPException):
            pass

        await ctx.guild.ban(member, reason=f"{ctx.author} ({ctx.author.id}): {reason}", delete_message_seconds=0)
        await ctx.send(embed=mod_embed("Member Banned", E.BAN, member, ctx.author, reason))
        await _record(self.bot, ctx, "ban", member, reason)

    @commands.command(name="unban", help="Unban a user by ID or name.", usage="unban <user> [reason]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx: commands.Context, user: discord.User, *, reason: str = "No reason provided") -> None:
        try:
            await ctx.guild.unban(user, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.NotFound:
            return await ctx.send(embed=error_embed("Not banned", f"**{user}** is not banned in this server."))

        await ctx.send(embed=mod_embed("Member Unbanned", E.UNBAN, user, ctx.author, reason))
        await _record(self.bot, ctx, "unban", user, reason)

    @commands.command(name="banlist", help="Show the server's banned users.", usage="banlist")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def banlist(self, ctx: commands.Context) -> None:
        entries = [entry async for entry in ctx.guild.bans(limit=50)]
        if not entries:
            return await ctx.send(embed=success_embed("Ban list", "There are no banned users in this server."))

        lines = []
        for entry in entries[:20]:
            reason = entry.reason or "No reason"
            lines.append(f"{E.BAN} **{entry.user}** (`{entry.user.id}`) — {reason}")
        if len(entries) > 20:
            lines.append(f"…and {len(entries) - 20} more")
        embed = make_embed(
            f"{E.LIST} Ban list — {len(entries)} user(s)",
            "\n".join(lines),
            color=BRAND,
            footer="Ally Moderation • banlist",
        )
        await ctx.send(embed=embed)


async def _record(bot: commands.Bot, ctx: commands.Context, action: str, target: discord.abc.User, reason: str) -> None:
    try:
        from cog.modlog import record_case

        await record_case(bot, ctx.guild, action, target, ctx.author, reason)
    except Exception as exc:  # noqa: BLE001
        print(f"Modlog record failed ({action}): {exc}", flush=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Ban(bot))
