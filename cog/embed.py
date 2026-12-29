"""Message & embed tools: say and embed."""

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed


class EmbedTools(commands.Cog, name="Embed"):
    """Send messages and styled embeds as the bot."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="say", help="Send a plain message as the bot.", usage="say <#channel> <message>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def say(self, ctx: commands.Context, channel: discord.TextChannel, *, message: str) -> None:
        try:
            await channel.send(message[:2000])
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't send messages in {channel.mention}."))
        await ctx.send(embed=success_embed("Message sent", f"Sent to {channel.mention}."))

    @commands.command(name="embed", help="Send a styled embed.", usage="embed <#channel> <title> | <description>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def embed(self, ctx: commands.Context, channel: discord.TextChannel, *, content: str) -> None:
        if "|" not in content:
            return await ctx.send(embed=error_embed("Format", "Use: `embed #channel <title> | <description>`"))
        title, description = (part.strip() for part in content.split("|", 1))
        if not title or not description:
            return await ctx.send(embed=error_embed("Format", "Both title and description are required."))
        embed = make_embed(f"{E.SPARKLE} {title}", description[:4000], color=BRAND, footer="Ally")
        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't send embeds in {channel.mention}."))
        await ctx.send(embed=success_embed("Embed sent", f"Sent to {channel.mention}."))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(EmbedTools(bot))
