"""Oracle: tarot readings, daily horoscopes, love calculations, predictions and auras."""

from __future__ import annotations

import hashlib
import random
import time
from datetime import datetime, timezone

import discord
from discord.ext import commands

import emoji as E
from utils import (
    BRAND,
    CYAN,
    GOLD,
    NEON_PINK,
    ROSE,
    VIOLET,
    error_embed,
    fancy_embed,
    progress_bar,
    truncate,
)

# The 22 Major Arcana: (name, upright, reversed)
MAJOR_ARCANA = [
    ("The Fool", "New beginnings, innocence, free spirit.", "Recklessness, taking risks, naivety."),
    ("The Magician", "Manifestation, power, resourcefulness.", "Trickery, manipulation, out of touch."),
    ("The High Priestess", "Intuition, mystery, inner knowledge.", "Secrets, disconnect from intuition."),
    ("The Empress", "Abundance, nurturing, creativity.", "Creative block, dependence, smothering."),
    ("The Emperor", "Authority, structure, stability.", "Domination, rigidity, coldness."),
    ("The Hierophant", "Tradition, guidance, conformity.", "Rebellion, challenging convention."),
    ("The Lovers", "Love, harmony, alignment, choices.", "Disharmony, mismatch, bad choices."),
    ("The Chariot", "Willpower, victory, control.", "Lack of direction, aggression, no control."),
    ("Strength", "Courage, patience, inner power.", "Self-doubt, weakness, insecurity."),
    ("The Hermit", "Soul-searching, solitude, guidance.", "Isolation, loneliness, withdrawal."),
    ("Wheel of Fortune", "Destiny, turning point, luck.", "Bad luck, clinging, repeating cycles."),
    ("Justice", "Fairness, truth, cause and effect.", "Imbalance, dishonesty, unfairness."),
    ("The Hanged Man", "Letting go, new perspective, pause.", "Stalling, indecision, sacrifice missed."),
    ("Death", "Endings, transformation, change.", "Resistance, stagnation, fear of change."),
    ("Temperance", "Balance, moderation, patience.", "Imbalance, excess, conflict."),
    ("The Devil", "Shadow self, attachment, temptation.", "Detoxification, releasing limiting beliefs."),
    ("The Tower", "Upheaval, revelation, sudden change.", "Averted disaster, fear of change, resistance."),
    ("The Star", "Hope, faith, renewal, serenity.", "Despair, lack of faith, disconnect."),
    ("The Moon", "Illusion, fear, the subconscious.", "Release of fear, truth revealed, confusion ending."),
    ("The Sun", "Joy, success, vitality, clarity.", "Temporary gloom, slowed success, pessimism."),
    ("Judgement", "Reflection, reckoning, awakening.", "Self-doubt, harsh judgement, refusal to learn."),
    ("The World", "Completion, integration, travel.", "Incomplete loops, shortfalls, seeking closure."),
]

ZODIAC = {
    "aries": ("The Ram", E.FLAME),
    "taurus": ("The Bull", E.LEAF),
    "gemini": ("The Twins", E.SHUFFLE),
    "cancer": ("The Crab", E.WAVE),
    "leo": ("The Lion", E.SUN),
    "virgo": ("The Maiden", E.LEAF),
    "libra": ("The Scales", E.SCALE),
    "scorpio": ("The Scorpion", E.SCORPION),
    "sagittarius": ("The Archer", E.TARGET),
    "capricorn": ("The Sea-Goat", E.MOUNTAIN),
    "aquarius": ("The Water Bearer", E.WAVE),
    "pisces": ("The Fishes", E.WAVE),
}

HOROSCOPE_LINES = [
    "A surprise message today carries more weight than it looks — read it twice.",
    "Your energy peaks in the afternoon; save the heavy tasks for then.",
    "Someone underrated you this week. A small compliment is coming your way.",
    "A routine habit quietly pays off. Keep going even if it feels invisible.",
    "Trust your first instinct on a decision today — it is sharper than you think.",
    "An old conversation gets a satisfying ending. Closure is cheaper than drama.",
    "A small risk today opens a door later. The upside outweighs the worry.",
    "Slow down before replying. The second draft is always the wiser one.",
    "Luck favours you in group settings today — speak up in the big channel.",
    "A change of scenery clears a mental block that was stuck for days.",
    "Someone is watching your progress with real admiration. Keep building.",
    "Your plan works, but not in the order you expect. Adapt and enjoy it.",
]

LOVE_TIERS = [
    (85, "Soulmates", E.HEARTS, NEON_PINK),
    (65, "Great match", E.HEART, ROSE),
    (40, "Good friends", E.HEART_GOLD, GOLD),
    (20, "Maybe just friends", E.HANDSHAKE, CYAN),
    (0, "Not meant to be", E.HEART_BREAK, BRAND),
]

PREDICTIONS = [
    "Yes — but start sooner than you think.",
    "No — and that is protecting you.",
    "Very likely, within the next few weeks.",
    "Not in this form; an altered version succeeds.",
    "The odds favour you. Take the shot.",
    "Wait for more information, then decide fast.",
    "Someone unexpected helps make it happen.",
    "It already happened — you just haven't noticed yet.",
    "Half yes: the effort is yours, the luck is borrowed.",
    "Yes, if you drop one old obligation first.",
    "Unclear — the cards suggest a second question later.",
    "No, but something better is queued up.",
]

AURA_COLORS = [
    ("Deep Violet", "creativity and quiet confidence", VIOLET),
    ("Solar Gold", "optimism and leadership energy", GOLD),
    ("Ocean Cyan", "calm, focus and clear communication", CYAN),
    ("Rose Pink", "warmth, charm and new love", NEON_PINK),
    ("Emerald Green", "growth, luck and balance", BRAND),
    ("Midnight Blue", "deep thinking and hidden strength", BRAND),
    ("Crimson Red", "passion, courage and drive", ROSE),
]


def _seed(*parts: object) -> int:
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


class Oracle(commands.Cog, name="Oracle"):
    """Mystic readings: tarot, horoscopes, love, predictions and auras."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="tarot", help="Draw a tarot card and read its meaning.", usage="tarot")
    async def tarot(self, ctx: commands.Context) -> None:
        index = random.randrange(len(MAJOR_ARCANA))
        name, upright, reversed_text = MAJOR_ARCANA[index]
        reversed_card = random.random() < 0.5
        meaning = reversed_text if reversed_card else upright
        title = f"{name}{' (reversed)' if reversed_card else ''}"
        await ctx.send(
            embed=fancy_embed(
                title,
                f"{E.TAROT} Card {index + 1}/22 of the Major Arcana\n\n{meaning}",
                color=VIOLET,
                badge=E.CRYSTAL,
                author=ctx.author,
                footer="Ally Oracle • tarot",
            )
        )

    @commands.command(name="horoscope", help="Get today's horoscope for a zodiac sign.", usage="horoscope <sign>")
    async def horoscope(self, ctx: commands.Context, sign: str) -> None:
        sign = sign.lower().strip()
        if sign not in ZODIAC:
            names = ", ".join(f"`{s}`" for s in ZODIAC)
            return await ctx.send(embed=error_embed("Unknown sign", f"Pick a sign: {names}", footer="Ally Oracle"))
        title, icon = ZODIAC[sign]
        day = int(time.time() // 86400)
        seed = _seed(sign, day)  # same horoscope for everyone, fresh each day
        line = HOROSCOPE_LINES[seed % len(HOROSCOPE_LINES)]
        mood = 55 + seed % 46
        await ctx.send(
            embed=fancy_embed(
                f"{sign.capitalize()} horoscope — {title}",
                f"{icon} **Today:** {line}\n\n{progress_bar(mood, 100, 12)}  Luck/mood index: **{mood}%**",
                color=VIOLET,
                badge=E.ZODIAC,
                author=ctx.author,
                footer=f"Ally Oracle • horoscope • {datetime.now(timezone.utc):%d %b %Y}",
            )
        )

    @commands.command(name="love", help="Calculate the love compatibility between two members.", usage="love <member1> [member2]")
    @commands.guild_only()
    async def love(self, ctx: commands.Context, first: discord.Member, second: discord.Member | None = None) -> None:
        second = second or ctx.author
        if first.id == second.id:
            return await ctx.send(embed=error_embed("Self-love only", "Pick two different members (or admire yourself in the mirror)."))
        ids = sorted((first.id, second.id))
        score = _seed(ctx.guild.id, ids[0], ids[1], int(time.time() // 86400)) % 101
        tier_name, tier_emoji, tier_color = next(
            (name, emoji, color) for threshold, name, emoji, color in LOVE_TIERS if score >= threshold
        )
        await ctx.send(
            embed=fancy_embed(
                f"Love forecast — {score}%",
                f"**{first.display_name}** {tier_emoji} **{second.display_name}**\n\n{progress_bar(score, 100, 14)}\n\n**{tier_name}**",
                color=tier_color,
                badge=E.HEART,
                author=ctx.author,
                footer="Ally Oracle • love • resets daily",
            )
        )

    @commands.command(name="predict", help="Ask the oracle a question and get a prediction.", usage="predict <question>")
    async def predict(self, ctx: commands.Context, *, question: str) -> None:
        hour = int(time.time() // 1800)  # changes every 30 minutes
        answer = PREDICTIONS[_seed(question.lower().strip(), hour) % len(PREDICTIONS)]
        await ctx.send(
            embed=fancy_embed(
                "The oracle speaks",
                f"{E.CRYSTAL} *{truncate(question, 300)}*\n\n**{answer}**",
                color=VIOLET,
                badge=E.EYE,
                author=ctx.author,
                footer="Ally Oracle • predict",
            )
        )

    @commands.command(name="aura", help="Reveal a member's aura colour for today.", usage="aura [member]")
    @commands.guild_only()
    async def aura(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        target = member or ctx.author
        day = int(time.time() // 86400)
        name, meaning, color = AURA_COLORS[_seed(target.id, day) % len(AURA_COLORS)]
        await ctx.send(
            embed=fancy_embed(
                f"{target.display_name}'s aura",
                f"{E.RAINBOW} Today's aura: **{name}**\n\nIt radiates *{meaning}*.",
                color=color,
                badge=E.SPARKLE,
                author=ctx.author,
                target=target,
                footer="Ally Oracle • aura • resets daily",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Oracle(bot))