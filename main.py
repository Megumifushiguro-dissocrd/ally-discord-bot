#!/usr/bin/env python3
"""Discord bot: mention it with a question and it answers in an embed using Gemini.

Usage on Discord:
    @Bot how far away is the moon?

Setup:
    1. Put your Discord bot token in the DISCORD_TOKEN environment variable
       or in a file named token.txt next to this script.
    2. Put your Gemini API key in the GEMINI_API_KEY environment variable
       or in a file named gemini_key.txt next to this script.
    3. In the Discord Developer Portal, enable the "Message Content Intent"
       under Bot -> Privileged Gateway Intents.
    4. Run: python3 main.py   (or ./main.py)
       This script automatically re-runs itself with the project's .venv.
"""

import asyncio
import json
import os
import re
import sys
import time

# Re-exec with the project's virtual environment so `python3 main.py` just works.
_VENV_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
_VENV_PY = os.path.join(_VENV_DIR, "bin", "python")
if os.path.exists(_VENV_PY) and os.path.abspath(sys.prefix) != os.path.abspath(_VENV_DIR):
    os.execv(_VENV_PY, [_VENV_PY, os.path.abspath(__file__), *sys.argv[1:]])

import aiohttp
import discord
from google import genai
from google.genai import types

GEMINI_MODEL = "gemini-3.1-flash-lite"
# Only the 3.1 model is used (no other fallbacks).
GEMINI_FALLBACK_MODELS: tuple[str, ...] = ()
AI_TIMEOUT = 20
GEMINI_TOTAL_WAIT = 50  # keep retrying across the model list for at most this many seconds
SYSTEM_PROMPT = (
    "You are a friendly, helpful Discord bot. "
    "Answer the user's question clearly and accurately, keeping it reasonably concise."
)
EMBED_COLOR = 0x5865F2
MAX_EMBED_CHARS = 4000
MAX_EMBEDS_PER_MESSAGE = 10


def load_gemini_key() -> str:
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        key = os.getenv(var, "").strip()
        if key:
            return key
    base = os.path.dirname(os.path.abspath(__file__))
    for name in ("gemini_key.txt", "gemini_api_key.txt"):
        path = os.path.join(base, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                key = f.read().strip()
            if key:
                return key
    return ""


def load_token() -> str:
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if token:
        return token
    token_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "token.txt")
    if os.path.isfile(token_path):
        with open(token_path, encoding="utf-8") as f:
            return f.read().strip()
    return ""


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


class QuestionBot(discord.Client):
    def __init__(self, gemini_api_key: str) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.session: aiohttp.ClientSession | None = None
        self.gemini = genai.Client(api_key=gemini_api_key)
        self.started_at = time.time()
        self._status_task: asyncio.Task | None = None

    async def setup_hook(self) -> None:
        self.session = aiohttp.ClientSession()
        self._status_task = asyncio.create_task(self._status_loop())

    def write_status(self, online: bool = True) -> None:
        """Write live bot stats for the web dashboard (web.py)."""
        status = {
            "name": self.user.name if self.user else "Ally",
            "display_name": self.user.display_name if self.user else "Ally",
            "id": self.user.id if self.user else None,
            "avatar": self.user.display_avatar.url if self.user else "",
            "servers": len(self.guilds),
            "members": sum(g.member_count or 0 for g in self.guilds),
            "latency_ms": round(self.latency * 1000) if self.latency else None,
            "uptime_s": int(time.time() - self.started_at),
            "model": GEMINI_MODEL,
            "online": online,
            "updated": int(time.time()),
        }
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "status.json")
        try:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(status, f)
            os.replace(tmp, path)
        except OSError as exc:
            print(f"Could not write status.json: {exc}", flush=True)

    async def _status_loop(self) -> None:
        try:
            while True:
                self.write_status(True)
                await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass

    async def close(self) -> None:
        if self._status_task is not None:
            self._status_task.cancel()
        self.write_status(False)
        if self.session is not None:
            await self.session.close()
        await super().close()

    async def ask_ai(self, question: str) -> str:
        """Ask Gemini (cycling through fallback Gemini 3 models on errors), then fall back to web lookups."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + GEMINI_TOTAL_WAIT
        models = (GEMINI_MODEL, *GEMINI_FALLBACK_MODELS)
        last_error = None
        round_num = 0
        while loop.time() < deadline:
            round_num += 1
            quota_exhausted = 0
            for model in models:
                if loop.time() >= deadline:
                    break
                try:
                    response = await asyncio.wait_for(
                        self.gemini.aio.models.generate_content(
                            model=model,
                            contents=question,
                            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
                        ),
                        timeout=AI_TIMEOUT,
                    )
                    answer = (response.text or "").strip()
                    if answer:
                        return answer
                    raise RuntimeError("Gemini returned an empty answer")
                except Exception as exc:  # overloaded / rate limited / timeout -> try next model
                    last_error = exc
                    if "RESOURCE_EXHAUSTED" in str(exc) or "exceeded your current quota" in str(exc):
                        quota_exhausted += 1
                    print(f"{model} round {round_num} failed: {exc}", flush=True)
            if quota_exhausted >= len(models):
                # Every model is out of daily quota; retrying won't help until tomorrow.
                print("All Gemini models are out of quota; using web fallbacks.", flush=True)
                break
            if loop.time() < deadline:
                await asyncio.sleep(2)

        # Fallback 1: DuckDuckGo instant answers (good for facts/definitions)
        try:
            async with self.session.get(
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
            async with self.session.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": question,
                    "srlimit": 1,
                    "format": "json",
                },
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    hits = data.get("query", {}).get("search", [])
                    if hits:
                        title = hits[0]["title"]
                        async with self.session.get(
                            "https://en.wikipedia.org/api/rest_v1/page/summary/"
                            + aiohttp.helpers.quote(title, safe=""),
                            timeout=aiohttp.ClientTimeout(total=20),
                        ) as sresp:
                            if sresp.status == 200:
                                sdata = await sresp.json(content_type=None)
                                extract = (sdata.get("extract") or "").strip()
                                if extract:
                                    return extract
        except Exception as exc:
            print(f"Wikipedia fallback failed: {exc}", flush=True)

        raise RuntimeError(f"All answer sources failed (last error: {last_error})")

    async def on_ready(self) -> None:
        print(f"Logged in as {self.user} (id: {self.user.id})", flush=True)
        self.write_status(True)

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or self.user is None:
            return

        mentioned = self.user in message.mentions
        replied_to_bot = False
        if message.reference is not None and isinstance(
            message.reference.resolved, discord.Message
        ):
            replied_to_bot = message.reference.resolved.author.id == self.user.id

        if not mentioned and not replied_to_bot:
            return

        question = re.sub(rf"<@!?{self.user.id}>", " ", message.content).strip()

        if not question:
            embed = discord.Embed(
                title="❓ Ask me a question",
                description=f"Mention me with a question, like:\n`@{self.user.display_name} what is the speed of light?`",
                color=EMBED_COLOR,
            )
            await message.reply(embed=embed, mention_author=True)
            return

        async with message.channel.typing():
            try:
                answer = await self.ask_ai(question)
            except Exception as exc:
                print(f"Error answering question: {exc}", flush=True)
                embed = discord.Embed(
                    title="⚠️ Something went wrong",
                    description="I couldn't get an answer right now. Please try again in a moment.",
                    color=0xED4245,
                )
                await message.reply(embed=embed, mention_author=True)
                return

        chunks = split_text(answer)
        embeds = []
        for i, chunk in enumerate(chunks):
            embed = discord.Embed(
                title="💬 Answer" if i == 0 else "💬 Answer (continued)",
                description=chunk,
                color=EMBED_COLOR,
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


def main() -> None:
    token = load_token()
    if not token:
        raise SystemExit(
            "No bot token found.\n"
            "Set the DISCORD_TOKEN environment variable or put your token in token.txt "
            "next to main.py."
        )
    gemini_key = load_gemini_key()
    if not gemini_key:
        raise SystemExit(
            "No Gemini API key found.\n"
            "Set the GEMINI_API_KEY environment variable or put your key in gemini_key.txt "
            "next to main.py."
        )
    bot = QuestionBot(gemini_key)
    try:
        bot.run(token)
    except discord.LoginFailure:
        raise SystemExit("Discord rejected the token. Double-check your bot token.")


if __name__ == "__main__":
    main()
