"""Polls with numbered reactions."""

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed

NUMBER_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
MAX_OPTIONS = 10


class Poll(commands.Cog, name="Poll"):
    """Create quick reaction polls."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="poll", help="Create a poll: question | option1 | option2", usage="poll <question> | <option1> | <option2> ...")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def poll(self, ctx: commands.Context, *, content: str) -> None:
        parts = [p.strip() for p in content.split("|") if p.strip()]
        if len(parts) < 3:
            return await ctx.send(
                embed=error_embed(
                    "Not enough options",
                    "Format: `poll <question> | <option 1> | <option 2> ...` (2–10 options).",
                )
            )
        question, options = parts[0], parts[1:]
        if len(options) > MAX_OPTIONS:
            return await ctx.send(embed=error_embed("Too many options", f"Maximum is **{MAX_OPTIONS}** options."))

        lines = [f"{NUMBER_EMOJIS[i]} {option}" for i, option in enumerate(options)]
        embed = make_embed(
            f"{E.CHART} {question}",
            "\n\n".join(lines),
            color=BRAND,
            author=ctx.author,
            footer="Ally Poll • react to vote",
        )
        message = await ctx.send(embed=embed)
        for i in range(len(options)):
            await message.add_reaction(NUMBER_EMOJIS[i])


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Poll(bot))
