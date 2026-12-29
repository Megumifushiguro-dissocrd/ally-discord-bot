"""AI tool commands powered by Gemini 3.1 Flash Lite: summarize, translate, code and more."""

from __future__ import annotations

import discord
from discord.ext import commands

import emoji as E
from ai_service import AIError, MODEL, send_ai_error
from cog.ai import split_text
from utils import gradient_color, make_embed

TOOL_SYSTEM = (
    "You are Ally's AI toolkit. Follow the task instruction exactly. "
    "Return only the requested result in clean Discord markdown (no preamble, no meta commentary). "
    "Use short paragraphs, lists, bold key terms and fenced code blocks where useful. "
    "Stay accurate and do not invent facts."
)


class AITools(commands.Cog, name="AITools"):
    """AI-powered writing, study and coding helpers."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def _run(self, ctx: commands.Context, title: str, instruction: str, content: str, badge: str = E.SPARKLE) -> None:
        service = getattr(self.bot, "ai_service", None)
        if service is None:
            from ai_service import AIService, send_ai_error as _send

            service = AIService(getattr(self.bot, "gemini_key", ""))
            self.bot.ai_service = service
        prompt = f"TASK: {instruction}\n\nINPUT:\n{content}"
        try:
            async with ctx.typing():
                answer = await service.generate(prompt, system=TOOL_SYSTEM, user_id=ctx.author.id)
        except AIError as exc:
            return await send_ai_error(ctx, exc)
        except Exception as exc:  # noqa: BLE001
            from ai_service import AIUnavailable, send_ai_error as _send

            print(f"AI tool {title} failed: {exc}", flush=True)
            return await _send(ctx, AIUnavailable(str(exc)))

        chunks = split_text(answer, 3500)
        embeds = []
        for index, chunk in enumerate(chunks):
            embed = make_embed(
                f"{badge} {title}" + (f" ({index + 1}/{len(chunks)})" if len(chunks) > 1 else ""),
                chunk,
                color=gradient_color(title + str(index)),
                author=ctx.author,
                footer=f"Ally AI Tools • {title} • {MODEL}",
            )
            if index == 0:
                embed.add_field(name=f"{E.PEN} Input", value=(content[:300] or "-"), inline=False)
            embeds.append(embed)
        try:
            await ctx.send(embeds=embeds[:10])
            for start in range(10, len(embeds), 10):
                await ctx.channel.send(embeds=embeds[start : start + 10])
        except discord.HTTPException as exc:
            print(f"Could not send AI tool embeds: {exc}", flush=True)

    @commands.command(name="summarize", help="Summarize any text into key points.", usage="summarize <text>")
    async def summarize(self, ctx: commands.Context, *, text: str) -> None:
        await self._run(
            ctx,
            "Summary",
            "Summarize the text in 3-6 crisp bullet points, then add a one-line takeaway. Keep the original meaning.",
            text,
            badge=E.LIST,
        )

    @commands.command(name="translate", help="Translate text into another language.", usage="translate <language> <text>")
    async def translate(self, ctx: commands.Context, language: str, *, text: str) -> None:
        await self._run(
            ctx,
            f"Translate → {language}",
            f"Translate the text into {language}. Output only the translation, keeping formatting.",
            text,
            badge=E.TRANSLATE,
        )

    @commands.command(name="explain", help="Explain a topic simply and clearly.", usage="explain <topic>")
    async def explain(self, ctx: commands.Context, *, topic: str) -> None:
        await self._run(
            ctx,
            "Explanation",
            "Explain the topic clearly: a simple one-paragraph overview, then 3-5 key points, then an analogy if helpful.",
            topic,
            badge=E.BOOK,
        )

    @commands.command(name="rewrite", help="Rewrite text in a chosen style.", usage="rewrite <style> <text>")
    async def rewrite(self, ctx: commands.Context, style: str, *, text: str) -> None:
        await self._run(
            ctx,
            f"Rewrite ({style})",
            f"Rewrite the text in a {style} style while preserving its meaning. Output only the rewritten text.",
            text,
            badge=E.PEN,
        )

    @commands.command(name="grammar", help="Fix grammar and spelling in text.", usage="grammar <text>")
    async def grammar(self, ctx: commands.Context, *, text: str) -> None:
        await self._run(
            ctx,
            "Grammar Fix",
            "Correct grammar, spelling and punctuation. Output the corrected text first, then up to 4 short bullet notes on what changed.",
            text,
            badge=E.CHECK,
        )

    @commands.command(name="story", help="Write a short story from a prompt.", usage="story <prompt>")
    async def story(self, ctx: commands.Context, *, prompt: str) -> None:
        await self._run(
            ctx,
            "Short Story",
            "Write an engaging short story (120-220 words) with a clear beginning, twist and ending.",
            prompt,
            badge=E.BOOKS,
        )

    @commands.command(name="poem", help="Write a short poem about a topic.", usage="poem <topic>")
    async def poem(self, ctx: commands.Context, *, topic: str) -> None:
        await self._run(
            ctx,
            "Poem",
            "Write a short, original 2-3 stanza poem with vivid imagery and a memorable rhythm.",
            topic,
            badge=E.PEN,
        )

    @commands.command(name="slogan", help="Generate catchy slogans for a product or idea.", usage="slogan <product>")
    async def slogan(self, ctx: commands.Context, *, product: str) -> None:
        await self._run(
            ctx,
            "Slogans",
            "Create 6 catchy, original slogans with a short tagline for each.",
            product,
            badge=E.MEGAPHONE,
        )

    @commands.command(name="namegen", help="Generate name ideas for anything.", usage="namegen <thing>")
    async def namegen(self, ctx: commands.Context, *, thing: str) -> None:
        await self._run(
            ctx,
            "Name Ideas",
            "Generate 10 creative names with a 4-word vibe note for each. Number them.",
            thing,
            badge=E.SPARK,
        )

    @commands.command(name="recipe", help="Get a recipe from ingredients you have.", usage="recipe <ingredients>")
    async def recipe(self, ctx: commands.Context, *, ingredients: str) -> None:
        await self._run(
            ctx,
            "Recipe Idea",
            "Suggest one tasty recipe using these ingredients: title, ingredients list, numbered steps and a pro tip. Mention basic pantry staples you assume.",
            ingredients,
            badge=E.RECIPE,
        )

    @commands.command(name="idea", help="Brainstorm creative ideas on a topic.", usage="idea <topic>")
    async def idea(self, ctx: commands.Context, *, topic: str) -> None:
        await self._run(
            ctx,
            "Brainstorm",
            "Generate 8 creative, practical ideas. Give each a short bold title and one-sentence pitch.",
            topic,
            badge=E.IDEA,
        )

    @commands.command(name="study", help="Build a study plan for a topic.", usage="study <topic>")
    async def study(self, ctx: commands.Context, *, topic: str) -> None:
        await self._run(
            ctx,
            "Study Plan",
            "Create a focused 7-day study plan with daily goals, key concepts to master, and one practice exercise per day.",
            topic,
            badge=E.STUDY,
        )

    @commands.command(name="email", help="Draft a professional email.", usage="email <purpose>")
    async def email(self, ctx: commands.Context, *, purpose: str) -> None:
        await self._run(
            ctx,
            "Email Draft",
            "Write a clear professional email: subject line, greeting, concise body and sign-off. Use [Your Name] as placeholder.",
            purpose,
            badge=E.MAIL,
        )

    @commands.command(name="code", help="Write or explain code with AI.", usage="code <request>")
    async def code(self, ctx: commands.Context, *, request: str) -> None:
        await self._run(
            ctx,
            "Code Helper",
            "Write clean, working code with fenced code blocks and a short explanation of how it works. "
            "Include a usage example. If fixing code, explain the bug briefly.",
            request,
            badge=E.CODE,
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AITools(bot))
