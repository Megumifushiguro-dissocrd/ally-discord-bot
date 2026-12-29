"""Fun commands: 8ball, coinflip, dice and choose."""

import random

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed

EIGHTBALL_ANSWERS = [
    "It is certain.",
    "Without a doubt.",
    "Yes — definitely.",
    "You may rely on it.",
    "Most likely.",
    "Outlook good.",
    "Signs point to yes.",
    "Reply hazy, try again.",
    "Ask again later.",
    "Better not tell you now.",
    "Cannot predict now.",
    "Don't count on it.",
    "My reply is no.",
    "My sources say no.",
    "Outlook not so good.",
    "Very doubtful.",
]

COIN_SIDES = ["Heads", "Tails"]


class Fun(commands.Cog, name="Fun"):
    """Small games and random picks for chat."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="8ball", help="Ask the magic 8-ball a question.", usage="8ball <question>")
    async def eight_ball(self, ctx: commands.Context, *, question: str) -> None:
        answer = random.choice(EIGHTBALL_ANSWERS)
        embed = make_embed(
            f"{E.EIGHTBALL} The 8-ball says…",
            f"> {question}\n\n**{answer}**",
            color=BRAND,
            author=ctx.author,
            footer="Ally Fun • 8ball",
        )
        await ctx.send(embed=embed)

    @commands.command(name="coinflip", aliases=["coin"], help="Flip a coin.", usage="coinflip")
    async def coinflip(self, ctx: commands.Context) -> None:
        side = random.choice(COIN_SIDES)
        embed = make_embed(
            f"{E.COIN} Coin flip",
            f"**{side}!**",
            color=BRAND,
            author=ctx.author,
            footer="Ally Fun • coinflip",
        )
        await ctx.send(embed=embed)

    @commands.command(name="roll", help="Roll dice, e.g. roll 2d6 or roll 20.", usage="roll [NdS]")
    async def roll(self, ctx: commands.Context, dice: str = "1d6") -> None:
        text = dice.lower().strip()
        try:
            if "d" in text:
                count_text, sides_text = text.split("d", 1)
                count = int(count_text or "1")
                sides = int(sides_text)
            else:
                count, sides = 1, int(text)
        except ValueError:
            return await ctx.send(embed=error_embed("Invalid dice", "Use formats like `2d6`, `1d20` or `20`."))
        if not 1 <= count <= 10:
            return await ctx.send(embed=error_embed("Too many dice", "Roll between **1** and **10** dice at once."))
        if not 2 <= sides <= 1000:
            return await ctx.send(embed=error_embed("Invalid sides", "Dice can have between **2** and **1000** sides."))

        rolls = [random.randint(1, sides) for _ in range(count)]
        total = sum(rolls)
        embed = make_embed(
            f"{E.DICE} Roll — {count}d{sides}",
            f"**{total}**\n`{' + '.join(str(r) for r in rolls)}`",
            color=BRAND,
            author=ctx.author,
            footer="Ally Fun • roll",
        )
        await ctx.send(embed=embed)

    @commands.command(name="choose", help="Pick one option: choose pizza | sushi | tacos", usage="choose <option1> | <option2> ...")
    async def choose(self, ctx: commands.Context, *, options: str) -> None:
        choices = [part.strip() for part in options.split("|") if part.strip()]
        if len(choices) < 2:
            return await ctx.send(embed=error_embed("Not enough options", "Separate options with `|`, e.g. `choose a | b`."))
        if len(choices) > 20:
            return await ctx.send(embed=error_embed("Too many options", "Keep it to **20** options or fewer."))
        pick = random.choice(choices)
        embed = make_embed(
            f"{E.SPARKLE} I choose…",
            f"**{pick}**",
            color=BRAND,
            author=ctx.author,
            fields=[(f"{E.LIST} Options", " • ".join(choices)[:1024], False)],
            footer="Ally Fun • choose",
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Fun(bot))
