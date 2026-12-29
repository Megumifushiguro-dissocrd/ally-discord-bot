"""Direct message a member through the bot."""

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed


class DirectMessage(commands.Cog, name="DM"):
    """Send styled direct messages to members."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="dm", help="Send a DM to a member.", usage="dm <member> <message>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def dm(self, ctx: commands.Context, member: discord.Member, *, message: str) -> None:
        if member.bot:
            return await ctx.send(embed=error_embed("Can't DM bots", "I can't send direct messages to bots."))

        embed = make_embed(
            f"{E.DM} Message from {ctx.guild.name}",
            message,
            color=BRAND,
            author=ctx.author,
            footer=f"Sent via {E.ROBOT} {self.bot.user}",
            fields=[(f"{E.SERVERS} Server", ctx.guild.name, True)],
        )
        try:
            await member.send(embed=embed)
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("DMs closed", f"**{member}** has direct messages turned off."))
        except discord.HTTPException as exc:
            return await ctx.send(embed=error_embed("Couldn't send DM", str(exc)))

        await ctx.send(
            embed=success_embed(
                "DM sent",
                f"Your message was delivered to **{member}**.",
                fields=[(f"{E.MEMBER} Member", f"{member.mention} (`{member.id}`)", False)],
                thumbnail=member.display_avatar,
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(DirectMessage(bot))
