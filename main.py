#!/usr/bin/env python3
"""Ally — a multi-feature Discord bot powered by Gemini.

Run:  python3 main.py   (or ./main.py)
This script automatically re-runs itself with the project's .venv.

Configuration lives in .env:
    TOKEN="..."            Discord bot token
    GEMINI_API_KEY="..."   Google Gemini API key
    PREFIX="!"             Command prefix
"""

import asyncio
import json
import math
import os
import sys
import time

# Re-exec with the project's virtual environment so `python3 main.py` just works.
_VENV_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
_VENV_PY = os.path.join(_VENV_DIR, "bin", "python")
if os.path.exists(_VENV_PY) and os.path.abspath(sys.prefix) != os.path.abspath(_VENV_DIR):
    os.execv(_VENV_PY, [_VENV_PY, os.path.abspath(__file__), *sys.argv[1:]])

import aiohttp
import discord
from discord.ext import commands
from dotenv import load_dotenv

import emoji as E
from ai_service import AIService
from storage import load_json, save_json
from utils import error_embed, info_embed

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

MODEL = "gemini-3.1-flash-lite"
VERSION = "1.4.0"
STREAM_URL = os.getenv("STREAM_URL", "https://www.twitch.tv/ally")
COG_NAMES = [
    # Core moderation & community
    "ai",
    "ban",
    "kick",
    "timeout",
    "dm",
    "warn",
    "welcome",
    "purge",
    "utility",
    "help",
    "automod",
    "autoresponder",
    "poll",
    "reminders",
    "reactionroles",
    "giveaway",
    "ticket",
    "embed",
    "fun",
    "roles",
    # Expansion pack — AI
    "ai_tasks",
    "ai_tools",
    # Expansion pack — moderation & staff
    "modplus",
    "modlog",
    "server_tools",
    "profile",
    "tools",
    "fun_plus",
    "tags",
    "starboard",
    "leveling",
    "community",
    "admin",
]
PRESENCE_INTERVAL = 15

PLACEHOLDER_VALUES = {"add your token", "add your gemini api key", "your token", "your api key", ""}


def _env(name: str) -> str:
    value = os.getenv(name, "").strip()
    return "" if value.lower() in PLACEHOLDER_VALUES or value.lower().startswith("add your") else value


def _read_file(name: str) -> str:
    path = os.path.join(BASE_DIR, name)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return ""


def load_token() -> str:
    return _env("TOKEN") or _read_file("token.txt")


def load_gemini_key() -> str:
    return _env("GEMINI_API_KEY") or _env("GOOGLE_API_KEY") or _read_file("gemini_key.txt") or _read_file("gemini_api_key.txt")


def load_prefix() -> str:
    return _env("PREFIX") or "!"


class Ally(commands.Bot):
    def __init__(self, prefix: str, gemini_key: str) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True  # needed for welcome messages
        super().__init__(
            command_prefix=prefix,
            intents=intents,
            help_command=None,
            case_insensitive=True,
            strip_after_prefix=True,
            allowed_mentions=discord.AllowedMentions(everyone=False, users=True, roles=False, replied_user=False),
        )
        self.prefix = prefix
        self.gemini_key = gemini_key
        self.model = MODEL
        self.version = VERSION
        self.started_at = time.time()
        self.session: aiohttp.ClientSession | None = None
        self._status_task: asyncio.Task | None = None
        self._presence_task: asyncio.Task | None = None
        self._presence_index = 0
        self.ai_service = AIService(gemini_key) if gemini_key else None
        loaded_settings = load_json("settings", {})
        self._guild_prefixes: dict[str, str] = loaded_settings if isinstance(loaded_settings, dict) else {}

    # ---- prefixes: default, per-guild and @mention ------------------------
    async def get_prefix(self, message: discord.Message) -> list[str]:
        """Prefixes: per-guild custom prefix, default prefix and @Ally mention."""
        prefixes: list[str] = []
        if message.guild is not None:
            custom = self._guild_prefixes.get(str(message.guild.id))
            if custom:
                prefixes.append(custom)
        if self.prefix not in prefixes:
            prefixes.append(self.prefix)
        if self.user is not None:
            for mention in (f"<@{self.user.id}>", f"<@!{self.user.id}>"):
                if mention not in prefixes:
                    prefixes.append(mention)
        return prefixes

    def guild_prefix(self, guild_id: int) -> str:
        return self._guild_prefixes.get(str(guild_id)) or self.prefix

    def set_guild_prefix(self, guild_id: int, prefix: str) -> None:
        self._guild_prefixes[str(guild_id)] = prefix
        save_json("settings", self._guild_prefixes)

    def reset_guild_prefix(self, guild_id: int) -> None:
        self._guild_prefixes.pop(str(guild_id), None)
        save_json("settings", self._guild_prefixes)

    def all_commands_flat(self) -> list[commands.Command]:
        flat: list[commands.Command] = []
        for top in self.commands:
            if isinstance(top, commands.Group):
                flat.extend(top.walk_commands())
            else:
                flat.append(top)
        return sorted(flat, key=lambda c: c.qualified_name)

    # ---- setup / teardown -------------------------------------------------
    async def setup_hook(self) -> None:
        self.session = aiohttp.ClientSession()
        for name in COG_NAMES:
            try:
                await self.load_extension(f"cog.{name}")
                print(f"Loaded cog: {name}", flush=True)
            except Exception as exc:
                print(f"Failed to load cog {name}: {exc}", flush=True)
        self._presence_task = asyncio.create_task(self._presence_loop())
        self._status_task = asyncio.create_task(self._status_loop())

    async def close(self) -> None:
        for task in (self._presence_task, self._status_task):
            if task is not None:
                task.cancel()
        self.write_status(False)
        if self.session is not None:
            await self.session.close()
        await super().close()

    async def on_ready(self) -> None:
        print(f"Logged in as {self.user} (id: {self.user.id})", flush=True)
        self.write_status(True)

    # ---- rotating activities ---------------------------------------------
    def _next_activity(self) -> discord.Activity:
        kind = self._presence_index % 4
        self._presence_index += 1
        servers = len(self.guilds)
        if kind == 0:  # Playing
            return discord.Activity(type=discord.ActivityType.playing, name=f"with {servers} server{'s' if servers != 1 else ''}")
        if kind == 1:  # Watching
            return discord.Activity(type=discord.ActivityType.watching, name="over the server")
        if kind == 2:  # Listening
            return discord.Activity(type=discord.ActivityType.listening, name=f"to your questions • {self.prefix}help")
        return discord.Activity(type=discord.ActivityType.streaming, name="Ally • AI answers", url=STREAM_URL)

    async def _presence_loop(self) -> None:
        try:
            while True:
                if self.is_ready():
                    try:
                        await self.change_presence(status=discord.Status.online, activity=self._next_activity())
                    except Exception as exc:
                        print(f"Presence update failed: {exc}", flush=True)
                await asyncio.sleep(PRESENCE_INTERVAL)
        except asyncio.CancelledError:
            pass

    # ---- dashboard status -------------------------------------------------
    def write_status(self, online: bool = True) -> None:
        """Write live bot stats for the web dashboard (web.py)."""
        commands_list = [
            {
                "name": cmd.qualified_name,
                "help": (cmd.help or "").split("\n")[0],
                "usage": f"{self.prefix}{cmd.usage or cmd.qualified_name}",
                "cog": cmd.cog_name or "",
            }
            for cmd in self.all_commands_flat()
        ]
        guilds = [
            {
                "id": g.id,
                "name": g.name,
                "members": g.member_count or 0,
                "icon": g.icon.url if g.icon else "",
            }
            for g in sorted(self.guilds, key=lambda g: -(g.member_count or 0))
        ]
        status = {
            "name": self.user.name if self.user else "Ally",
            "display_name": self.user.display_name if self.user else "Ally",
            "id": self.user.id if self.user else None,
            "avatar": self.user.display_avatar.url if self.user else "",
            "servers": len(self.guilds),
            "members": sum(g.member_count or 0 for g in self.guilds),
            "latency_ms": round(self.latency * 1000) if math.isfinite(self.latency) and self.latency > 0 else None,
            "uptime_s": int(time.time() - self.started_at),
            "model": self.model,
            "version": VERSION,
            "prefix": self.prefix,
            "mention": f"@{self.user.display_name}" if self.user else "@Ally",
            "ai": self.ai_service.snapshot() if self.ai_service is not None else {},
            "commands_count": len(commands_list),
            "commands": commands_list,
            "cogs": sorted(self.cogs.keys()),
            "guilds": guilds,
            "online": online,
            "updated": int(time.time()),
        }
        path = os.path.join(BASE_DIR, "status.json")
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

    # ---- command errors ---------------------------------------------------
    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError) -> None:
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            perms = ", ".join(f"`{p}`" for p in error.missing_permissions)
            embed = error_embed("Missing permissions", f"You need: {perms}")
        elif isinstance(error, commands.BotMissingPermissions):
            perms = ", ".join(f"`{p}`" for p in error.missing_permissions)
            embed = error_embed("I need more permissions", f"Please give me: {perms}")
        elif isinstance(error, commands.MemberNotFound):
            embed = error_embed("Member not found", f"I couldn't find **{error.argument}** in this server.")
        elif isinstance(error, commands.UserNotFound):
            embed = error_embed("User not found", f"I couldn't find **{error.argument}**.")
        elif isinstance(error, commands.MissingRequiredArgument):
            prefix = self.guild_prefix(ctx.guild.id) if ctx.guild is not None else self.prefix
            usage = f"{prefix}{ctx.command.usage or ctx.command.qualified_name}"
            embed = error_embed("Missing argument", f"Usage: `{usage}`")
        elif isinstance(error, commands.BadArgument):
            embed = error_embed("Invalid argument", str(error))
        elif isinstance(error, commands.NoPrivateMessage):
            embed = error_embed("Server only", "This command can only be used in a server.")
        elif isinstance(error, commands.CommandOnCooldown):
            embed = error_embed("Slow down", f"Try again in **{error.retry_after:.1f}s**.")
        elif isinstance(error, commands.NotOwner):
            embed = error_embed("Owner only", "Only the bot owner can use this command.")
        elif isinstance(error, commands.CheckFailure):
            embed = error_embed("Not allowed", str(error) or "You can't use this command here.")
        else:
            print(f"Command error in {ctx.command}: {error!r}", flush=True)
            embed = error_embed("Something went wrong", "An unexpected error happened. Please try again.")
        try:
            await ctx.send(embed=embed)
        except discord.HTTPException:
            pass


def main() -> None:
    token = load_token()
    if not token:
        raise SystemExit(
            "No bot token found.\n"
            "Put your token in .env as TOKEN=\"...\" (or in token.txt next to main.py)."
        )
    gemini_key = load_gemini_key()
    if not gemini_key:
        raise SystemExit(
            "No Gemini API key found.\n"
            "Put your key in .env as GEMINI_API_KEY=\"...\" (or in gemini_key.txt next to main.py)."
        )

    bot = Ally(load_prefix(), gemini_key)
    try:
        bot.run(token)
    except discord.LoginFailure:
        raise SystemExit("Discord rejected the token. Double-check TOKEN in .env.")
    except discord.PrivilegedIntentsRequired:
        raise SystemExit(
            "Discord requires privileged intents.\n"
            "Open the Discord Developer Portal → your app → Bot → Privileged Gateway Intents,\n"
            "and enable BOTH 'Message Content Intent' and 'Server Members Intent', then run main.py again."
        )


if __name__ == "__main__":
    main()
