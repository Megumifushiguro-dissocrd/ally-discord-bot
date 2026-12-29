"""Message tools: purge messages and set slowmode."""

import discord
from discord.ext import commands

import emoji as E
from utils import error_embed, make_embed, success_embed, BRAND


class Purge(commands.Cog, name="Purge"):
    """Clean up messages and manage slowmode."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.group(name="purge", help="Delete messages in this channel.", usage="purge <amount>", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def purge(self, ctx: commands.Context, amount: int) -> None:
        if not 1 <= amount <= 100:
            return await ctx.send(embed=error_embed("Invalid amount", "Choose a number between **1** and **100**."))
        deleted = await ctx.channel.purge(limit=amount + 1)
        await ctx.send(
            embed=success_embed(
                "Messages purged",
                f"Deleted **{len(deleted) - 1}** message(s) {E.PURGE}",
            ),
            delete_after=5,
        )

    @purge.command(name="user", help="Delete recent messages from one member.", usage="purge user <member> <amount>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def purge_user(self, ctx: commands.Context, member: discord.Member, amount: int = 50) -> None:
        if not 1 <= amount <= 100:
            return await ctx.send(embed=error_embed("Invalid amount", "Choose a number between **1** and **100**."))

        def is_target(msg: discord.Message) -> bool:
            return msg.author.id == member.id

        deleted = await ctx.channel.purge(limit=amount + 1, check=is_target)
        await ctx.send(
            embed=success_embed(
                "Messages purged",
                f"Deleted **{len(deleted)}** message(s) from **{member}** {E.PURGE}",
            ),
            delete_after=5,
        )

    @commands.command(name="slowmode", help="Set channel slowmode in seconds (0 disables).", usage="slowmode <seconds>")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def slowmode(self, ctx: commands.Context, seconds: int) -> None:
        if not 0 <= seconds <= 21600:
            return await ctx.send(embed=error_embed("Invalid amount", "Slowmode must be between **0** and **21600** seconds."))
        await ctx.channel.edit(slowmode_delay=seconds)
        if seconds == 0:
            embed = success_embed("Slowmode disabled", f"Slowmode turned off in {ctx.channel.mention}.")
        else:
            embed = success_embed(
                "Slowmode updated",
                f"Members can send a message every **{seconds}** second(s) in {ctx.channel.mention}.",
            )
        embed.color = BRAND
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Purge(bot))
