"""AI chat cog: mention/reply or use !ask — Gemini answers in styled embeds."""

import asyncio
import time

import aiohttp
import discord
from discord.ext import commands
from google import genai
from google.genai import types

import emoji as E
from utils import BRAND, error_embed, make_embed

GEMINI_MODEL = "gemini-3.1-flash-lite"
AI_TIMEOUT = 20
GEMINI_TOTAL_WAIT = 50
MAX_EMBED_CHARS = 4000
MAX_EMBEDS_PER_MESSAGE = 10
SYSTEM_PROMPT = (
    "You are Ally, a friendly and helpful Discord bot. "
    "Answer the user's question clearly and accurately, keeping it reasonably concise. "
    "Format with short paragraphs or bullet points where helpful."
)


def split_text(text: str, size: int = MAX_EMBED_CHARS) -> list[str]:
    """Split long answers on line/space boundaries so they fit in embeds."""
    chunks = []
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        if cut < size // 2:
            cut = text.rfind(" ", 0, size)
        if cut < size // 2:
            cut = size
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text.strip():
        chunks.append(text)
    return chunks or ["(no answer)"]


class AI(commands.Cog, name="AI"):
    """Ask Ally anything — mention it, reply to it, or use the ask command."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.client = genai.Client(api_key=bot.gemini_key) if bot.gemini_key else None

    async def ask_gemini(self, question: str) -> str:
        """Ask Gemini (retrying for a while), then fall back to web lookups."""
        if self.client is None:
            raise RuntimeError("No Gemini API key configured.")
        if self.bot.session is None:
            self.bot.session = aiohttp.ClientSession()

        loop = asyncio.get_running_loop()
        deadline = loop.time() + GEMINI_TOTAL_WAIT
        last_error: Exception | None = None
        round_num = 0
        while loop.time() < deadline:
            round_num += 1
            try:
                response = await asyncio.wait_for(
                    self.client.aio.models.generate_content(
                        model=GEMINI_MODEL,
                        contents=question,
                        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
                    ),
                    timeout=AI_TIMEOUT,
                )
                answer = (response.text or "").strip()
                if answer:
                    return answer
                raise RuntimeError("Gemini returned an empty answer")
            except Exception as exc:  # overloaded / rate limited / timeout -> retry
                last_error = exc
                text = str(exc)
                print(f"{GEMINI_MODEL} round {round_num} failed: {text[:200]}", flush=True)
                if "RESOURCE_EXHAUSTED" in text or "exceeded your current quota" in text:
                    break
                await asyncio.sleep(2)

        # Fallback 1: DuckDuckGo instant answers
        try:
            async with self.bot.session.get(
                "https://api.duckduckgo.com/",
                params={"q": question, "format": "json", "no_html": 1, "skip_disambig": 1},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    text = (data.get("AbstractText") or data.get("Answer") or "").strip()
                    if text:
                        return text
        except Exception as exc:
            print(f"DuckDuckGo fallback failed: {exc}", flush=True)

        # Fallback 2: Wikipedia summary of the question's main topic
        try:
            async with self.bot.session.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": question, "srlimit": 1, "format": "json"},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    hits = data.get("query", {}).get("search", [])
                    if hits:
                        import urllib.parse

                        title = urllib.parse.quote(hits[0]["title"].replace(" ", "_"), safe="")
                        async with self.bot.session.get(
                            f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}",
                            timeout=aiohttp.ClientTimeout(total=20),
                        ) as sresp:
                            if sresp.status == 200:
                                sdata = await sresp.json(content_type=None)
                                extract = (sdata.get("extract") or "").strip()
                                if extract:
                                    return extract
        except Exception as exc:
            print(f"Wikipedia fallback failed: {exc}", flush=True)

        raise RuntimeError(f"All answer sources failed: {last_error}")

    async def send_answer(self, message: discord.Message, question: str) -> None:
        async with message.channel.typing():
            try:
                answer = await self.ask_gemini(question)
            except Exception as exc:
                print(f"Error answering question: {exc}", flush=True)
                await message.reply(
                    embed=error_embed(
                        "Couldn't get an answer",
                        "The AI is unavailable right now. Please try again in a moment.",
                    ),
                    mention_author=True,
                )
                return

        chunks = split_text(answer)
        embeds = []
        for i, chunk in enumerate(chunks):
            embed = make_embed(
                f"{E.SPARKLE} Answer" if i == 0 else f"{E.SPARKLE} Answer (continued)",
                chunk,
                color=BRAND,
                author=message.author,
                footer="Ally AI • Gemini 3.1 Flash Lite",
            )
            if i == 0:
                embed.set_author(
                    name=f"{message.author.display_name} asked:",
                    icon_url=message.author.display_avatar.url,
                )
            embeds.append(embed)

        first = embeds[:MAX_EMBEDS_PER_MESSAGE]
        await message.reply(embeds=first, mention_author=True)
        for start in range(MAX_EMBEDS_PER_MESSAGE, len(embeds), MAX_EMBEDS_PER_MESSAGE):
            await message.channel.send(embeds=embeds[start : start + MAX_EMBEDS_PER_MESSAGE])

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None or self.bot.user is None:
            return
        if message.content.startswith(self.bot.prefix):
            return  # let prefix commands handle it

        mentioned = self.bot.user in message.mentions
        replied_to_bot = False
        if message.reference is not None and isinstance(message.reference.resolved, discord.Message):
            replied_to_bot = message.reference.resolved.author.id == self.bot.user.id
        if not mentioned and not replied_to_bot:
            return

        import re

        question = re.sub(rf"<@!?{self.bot.user.id}>", " ", message.content).strip()
        if not question:
            embed = make_embed(
                f"{E.HELP} Ask me a question",
                f"Mention me with a question, like:\n`@{message.guild.me.display_name if message.guild.me else 'Ally'} what is the speed of light?`\n"
                f"Or use `{self.bot.prefix}ask <question>`.",
                color=BRAND,
                author=message.author,
            )
            await message.reply(embed=embed, mention_author=True)
            return
        await self.send_answer(message, question)

    @commands.command(name="ask", help="Ask Ally a question directly.", usage="ask <question>")
    async def ask(self, ctx: commands.Context, *, question: str) -> None:
        await self.send_answer(ctx.message, question)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AI(bot))
