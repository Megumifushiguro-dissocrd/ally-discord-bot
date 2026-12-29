"""AI chat cog: mention, reply or !ask — Gemini answers in styled embeds.

Mention + command (`@Ally ban ...`) is handled globally by main.Ally.get_prefix.
This cog ignores those messages and only answers natural-language mentions/replies.
"""

from __future__ import annotations

import re

import discord
from discord.ext import commands

import emoji as E
from ai_service import (
    AIError,
    AIUnavailable,
    AIService,
    MODEL,
    send_ai_error,
)
from utils import BRAND, VIOLET, make_embed

GEMINI_MODEL = MODEL
MAX_EMBED_CHARS = 3600
MAX_EMBEDS_PER_MESSAGE = 10
SYSTEM_PROMPT = (
    "You are Ally, a friendly, sharp and helpful Discord bot made by Neel Madanlal. "
    "Answer the user's question clearly and accurately, keeping it reasonably concise. "
    "Use Discord markdown: short paragraphs, bullet points, bold key terms and fenced code blocks for code. "
    "If you are unsure, say so instead of inventing facts."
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

    @property
    def service(self) -> AIService:
        if getattr(self.bot, "ai_service", None) is None:
            self.bot.ai_service = AIService(getattr(self.bot, "gemini_key", ""))
        return self.bot.ai_service

    async def ask_gemini(self, question: str, user_id: int | None = None) -> str:
        """Ask Gemini through the shared service (limits, retries, quota cooldown)."""
        return await self.service.generate(question, system=SYSTEM_PROMPT, user_id=user_id)

    def _build_embeds(self, message: discord.Message, answer: str, question: str) -> list[discord.Embed]:
        chunks = split_text(answer)
        embeds: list[discord.Embed] = []
        for index, chunk in enumerate(chunks):
            continuation = f" ({index + 1}/{len(chunks)})" if len(chunks) > 1 else ""
            embed = make_embed(
                f"{E.SPARKLE} Answer{continuation}",
                chunk,
                color=BRAND if index % 2 == 0 else VIOLET,
                author=message.author,
                footer="Ally AI • Made by Neel Madanlal" + (f" • part {index + 1}" if len(chunks) > 1 else ""),
            )
            if index == 0:
                embed.set_author(
                    name=f"{message.author.display_name} asked",
                    icon_url=message.author.display_avatar.url,
                )
                embed.add_field(name=f"{E.CHAT} Prompt", value=question[:300] or "-", inline=False)
            embeds.append(embed)
        return embeds

    async def send_answer(self, message: discord.Message, question: str) -> None:
        async with message.channel.typing():
            try:
                answer = await self.ask_gemini(question, user_id=message.author.id)
            except AIError as exc:
                await send_ai_error(message, exc)
                return
            except Exception as exc:  # noqa: BLE001
                print(f"Error answering question: {exc}", flush=True)
                await send_ai_error(message, AIUnavailable(str(exc)))
                return

        embeds = self._build_embeds(message, answer, question)
        first = embeds[:MAX_EMBEDS_PER_MESSAGE]
        try:
            await message.reply(embeds=first, mention_author=True)
            for start in range(MAX_EMBEDS_PER_MESSAGE, len(embeds), MAX_EMBEDS_PER_MESSAGE):
                await message.channel.send(embeds=embeds[start : start + MAX_EMBEDS_PER_MESSAGE])
        except discord.HTTPException as exc:
            print(f"Could not send AI answer: {exc}", flush=True)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None or self.bot.user is None:
            return
        content = message.content or ""

        # Let normal prefix commands (default or per-guild) be handled by the command system.
        prefixes = await self.bot.get_prefix(message)
        for prefix in prefixes:
            if prefix and not prefix.startswith("<@") and content.startswith(prefix):
                return

        mention_forms = (f"<@{self.bot.user.id}>", f"<@!{self.bot.user.id}>")
        starts_with_mention = content.startswith(mention_forms)
        mentioned = self.bot.user in message.mentions or starts_with_mention
        replied_to_bot = False
        if message.reference is not None and isinstance(message.reference.resolved, discord.Message):
            replied_to_bot = message.reference.resolved.author.id == self.bot.user.id
        if not mentioned and not replied_to_bot:
            return

        question = re.sub(rf"<@!?{self.bot.user.id}>", " ", content).strip()
        if not question:
            await message.reply(embed=self._mention_help(message), mention_author=True)
            return

        # `@Ally ban @spammer ...` -> run the real command via the mention prefix.
        if starts_with_mention:
            first_word = question.split(maxsplit=1)[0].lower()
            if self.bot.get_command(first_word) is not None:
                return

        await self.send_answer(message, question)

    def _mention_help(self, message: discord.Message) -> discord.Embed:
        name = message.guild.me.display_name if message.guild and message.guild.me else (self.bot.user.display_name if self.bot.user else "Ally")
        prefix = self.bot.guild_prefix(message.guild.id) if message.guild else self.bot.prefix
        return make_embed(
            f"{E.HELP} Ask me anything, or command me",
            f"Use `@{name}` with a question, a command, or an AI task:",
            color=BRAND,
            author=message.author,
            fields=[
                (f"{E.CHAT} Ask AI", f"`@{name} why is the sky blue?`", False),
                (f"{E.SPARKLE} Direct AI", f"`{prefix}ask <question>` (alias `{prefix}ai`)", False),
                (f"{E.SHIELD} Mention command", f"`@{name} ban @user spamming`\nAlso works for kick, timeout, warn, purge, help...", False),
                (f"{E.WAND} AI Task", f"`@{name} task timeout @user 10m spamming` — AI picks and runs the right tool.", False),
            ],
            footer="Ally AI • Made by Neel Madanlal",
        )

    @commands.command(name="ask", aliases=["ai"], help="Ask Ally a question directly.", usage="ask <question>")
    async def ask(self, ctx: commands.Context, *, question: str) -> None:
        await self.send_answer(ctx.message, question)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AI(bot))
