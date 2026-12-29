"""Timeout system: timeout and untimeout members."""

from datetime import timedelta

import discord
from discord.ext import commands

import emoji as E
from utils import (
    error_embed,
    format_duration,
    hierarchy_problem,
    make_embed,
    mod_embed,
    parse_duration,
    BRAND,
    WARNING,
)

MAX_TIMEOUT = timedelta(days=28)


class Timeout(commands.Cog, name="Timeout"):
    """Temporarily mute members with Discord's timeout feature."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="timeout", help="Timeout a member (e.g. 10m, 2h, 1d).", usage="timeout <member> <duration> [reason]")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def timeout(self, ctx: commands.Context, member: discord.Member, duration: str, *, reason: str = "No reason provided") -> None:
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            return await ctx.send(embed=error_embed("Can't timeout", problem))

        delta = parse_duration(duration)
        if delta is None:
            return await ctx.send(
                embed=error_embed(
                    "Invalid duration",
                    "Use formats like `30s`, `10m`, `2h`, `1d` or `1d 12h`.",
                )
            )
        if delta > MAX_TIMEOUT:
            return await ctx.send(embed=error_embed("Too long", "Discord timeouts can be at most **28 days**."))

        try:
            await member.timeout(delta, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't timeout that member."))

        await ctx.send(
            embed=mod_embed(
                "Member Timed Out",
                E.TIMEOUT,
                member,
                ctx.author,
                reason,
                extra=[(f"{E.CLOCK} Duration", format_duration(delta), False)],
            )
        )
        await _record(self.bot, ctx, "timeout", member, reason, f"duration {format_duration(delta)}")

    @commands.command(name="untimeout", help="Remove a timeout from a member.", usage="untimeout <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def untimeout(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        if not member.is_timed_out():
            return await ctx.send(embed=error_embed("Not timed out", f"**{member}** is not timed out."))

        await member.timeout(None, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        await ctx.send(embed=mod_embed("Timeout Removed", E.UNTIMEOUT, member, ctx.author, reason))
        await _record(self.bot, ctx, "untimeout", member, reason)


async def _record(bot: commands.Bot, ctx: commands.Context, action: str, target: discord.abc.User, reason: str, extra: str = "") -> None:
    try:
        from cog.modlog import record_case

        await record_case(bot, ctx.guild, action, target, ctx.author, reason, extra=extra)
    except Exception as exc:  # noqa: BLE001
        print(f"Modlog record failed ({action}): {exc}", flush=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Timeout(bot))
