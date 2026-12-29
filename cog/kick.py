"""Kick system."""

import discord
from discord.ext import commands

import emoji as E
from utils import error_embed, hierarchy_problem, make_embed, mod_embed, BRAND


class Kick(commands.Cog, name="Kick"):
    """Kick members from the server."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="kick", help="Kick a member from the server.", usage="kick <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            return await ctx.send(embed=error_embed("Can't kick", problem))

        try:
            await member.send(
                embed=make_embed(
                    f"{E.KICK} You were kicked",
                    f"You have been kicked from **{ctx.guild.name}**.",
                    color=BRAND,
                    fields=[(f"{E.LIST} Reason", reason, False)],
                    footer=f"{ctx.guild.name} Moderation",
                )
            )
        except (discord.Forbidden, discord.HTTPException):
            pass

        await member.kick(reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        await ctx.send(embed=mod_embed("Member Kicked", E.KICK, member, ctx.author, reason))
        try:
            from cog.modlog import record_case

            await record_case(self.bot, ctx.guild, "kick", member, ctx.author, reason)
        except Exception as exc:  # noqa: BLE001
            print(f"Modlog record failed (kick): {exc}", flush=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Kick(bot))
