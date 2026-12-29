"""Handy utility tools: timestamps, encoding, hashing, calculators, colour and text toys."""

from __future__ import annotations

import ast
import base64
import colorsys
import hashlib
import math
import operator
import re
import secrets
import string
import time as time_module
import urllib.parse
import uuid as uuid_module
from datetime import datetime, timedelta, timezone
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from utils import (
    AMBER,
    BRAND,
    CYAN,
    EMERALD,
    GOLD,
    OCEAN,
    ROSE,
    VIOLET,
    error_embed,
    fancy_embed,
    format_duration,
    make_embed,
    parse_color,
    parse_duration,
    truncate,
)

MORSE = {
    "a": ".-", "b": "-...", "c": "-.-.", "d": "-..", "e": ".", "f": "..-.", "g": "--.",
    "h": "....", "i": "..", "j": ".---", "k": "-.-", "l": ".-..", "m": "--", "n": "-.",
    "o": "---", "p": ".--.", "q": "--.-", "r": ".-.", "s": "...", "t": "-", "u": "..-",
    "v": "...-", "w": ".--", "x": "-..-", "y": "-.--", "z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
}
MORSE_REVERSE = {value: key for key, value in MORSE.items()}

ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
ALLOWED_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
SAFE_FUNCS = {
    "abs": abs, "round": round, "min": min, "max": max,
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "log": math.log, "log10": math.log10, "floor": math.floor, "ceil": math.ceil,
    "radians": math.radians, "degrees": math.degrees, "hypot": math.hypot,
}
SAFE_NAMES = {"pi": math.pi, "e": math.e, "tau": math.tau}

ALGORITHMS = ("sha256", "sha512", "sha1", "md5", "blake2b")


def safe_eval(expression: str) -> float | int:
    """Evaluate a math expression using a strict AST whitelist."""
    cleaned = expression.replace("×", "*").replace("÷", "/").replace("^", "**").strip()
    if not cleaned or len(cleaned) > 250:
        raise ValueError("Expression is empty or too long.")
    tree = ast.parse(cleaned, mode="eval")

    def _guard(value: Any) -> Any:
        if isinstance(value, int) and not isinstance(value, bool) and value.bit_length() > 3500:
            raise ValueError("Result is too large (max ~1000 digits).")
        return value

    def visit(node: ast.AST):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return _guard(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in ALLOWED_BINOPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow):
                if abs(right) > 1000:
                    raise ValueError("Exponent is too large (max 1000).")
                if abs(left) > 1 and abs(right) * math.log10(abs(left)) > 1000:
                    raise ValueError("Result is too large (max ~1000 digits).")
            return _guard(ALLOWED_BINOPS[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in ALLOWED_UNARY:
            return _guard(ALLOWED_UNARY[type(node.op)](visit(node.operand)))
        if isinstance(node, ast.Name) and node.id in SAFE_NAMES:
            return SAFE_NAMES[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in SAFE_FUNCS and not node.keywords:
            args = [visit(arg) for arg in node.args]
            if len(args) > 4:
                raise ValueError("Too many function arguments.")
            return _guard(SAFE_FUNCS[node.func.id](*args))
        raise ValueError("Unsupported expression element.")

    result = visit(tree)
    if isinstance(result, complex) or (isinstance(result, float) and (math.isnan(result) or math.isinf(result))):
        raise ValueError("Result is not a finite number.")
    return result


def _parse_target_time(text: str) -> datetime | None:
    text = text.strip()
    if not text:
        return None
    if re.fullmatch(r"\d{9,13}", text):
        value = int(text)
        if value > 10_000_000_000:
            value /= 1000
        return datetime.fromtimestamp(value, tz=timezone.utc)
    delta = parse_duration(text)
    if delta is not None:
        return datetime.now(timezone.utc) + delta
    return None


class Tools(commands.Cog, name="Tools"):
    """General purpose utilities every server should have."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="timestamp", help="Create Discord timestamp snippets for now, a duration or a Unix time.", usage="timestamp [when]")
    async def timestamp(self, ctx: commands.Context, *, when: str = "") -> None:
        target = _parse_target_time(when) if when else datetime.now(timezone.utc)
        if target is None:
            return await ctx.send(embed=error_embed("Invalid time", "Use a Unix timestamp or duration like `10m`, `2h`, `1d`."))
        rows = [
            (f"{E.CLOCK} Default `t`", discord.utils.format_dt(target, "t"), f"`<t:{int(target.timestamp())}:t>`"),
            (f"{E.CLOCK} Long `T`", discord.utils.format_dt(target, "T"), f"`<t:{int(target.timestamp())}:T>`"),
            (f"{E.CALENDAR} Date `d`", discord.utils.format_dt(target, "d"), f"`<t:{int(target.timestamp())}:d>`"),
            (f"{E.CALENDAR} Full `D`", discord.utils.format_dt(target, "D"), f"`<t:{int(target.timestamp())}:D>`"),
            (f"{E.REFRESH} Relative `R`", discord.utils.format_dt(target, "R"), f"`<t:{int(target.timestamp())}:R>`"),
        ]
        lines = [f"{label}: {display} → {code}" for label, display, code in rows]
        await ctx.send(
            embed=fancy_embed(
                f"{E.STOPWATCH} Timestamp",
                "\n".join(lines),
                badge=E.STOPWATCH,
                color=CYAN,
                author=ctx.author,
                fields=[(f"{E.ID} Unix", f"`{int(target.timestamp())}`", True), (f"{E.CLOCK} UTC", f"`{target.strftime('%Y-%m-%d %H:%M:%S')}`", True)],
                footer="Ally Tools • timestamp",
            )
        )

    @commands.command(name="countdown", help="Show a live countdown to a duration or Unix timestamp.", usage="countdown <duration|timestamp>")
    async def countdown(self, ctx: commands.Context, *, target: str) -> None:
        when = _parse_target_time(target)
        if when is None:
            return await ctx.send(embed=error_embed("Invalid target", "Give a duration (`10m`, `2h`) or a Unix timestamp."))
        remaining = (when - datetime.now(timezone.utc)).total_seconds()
        if remaining <= 0:
            return await ctx.send(embed=fancy_embed("Countdown", "That time is already in the past.", badge=E.HOURGLASS, color=AMBER, author=ctx.author, footer="Ally Tools • countdown"))
        await ctx.send(
            embed=fancy_embed(
                f"{E.HOURGLASS} Countdown",
                f"**{format_duration(timedelta(seconds=remaining))}** remaining\nTarget: {discord.utils.format_dt(when, 'F')} ({discord.utils.format_dt(when, 'R')})",
                badge=E.HOURGLASS,
                color=AMBER,
                author=ctx.author,
                fields=[(f"{E.CLOCK} Remaining seconds", f"`{int(remaining):,}`", True)],
                footer="Ally Tools • countdown",
            )
        )

    @commands.command(name="encode", help="Base64-encode text.", usage="encode <text>")
    async def encode(self, ctx: commands.Context, *, text: str) -> None:
        result = base64.b64encode(text.encode("utf-8")).decode("ascii")
        await ctx.send(
            embed=fancy_embed(
                f"{E.LOCKED_PAGE} Base64 encoded",
                f"```\n{truncate(result, 1900)}\n```",
                badge=E.LOCKED_PAGE,
                color=VIOLET,
                author=ctx.author,
                fields=[(f"{E.PEN} Input", truncate(text, 300), False)],
                footer="Ally Tools • encode",
            )
        )

    @commands.command(name="decode", help="Decode Base64 text back to plain text.", usage="decode <base64>")
    async def decode(self, ctx: commands.Context, *, text: str) -> None:
        try:
            raw = base64.b64decode("".join(text.split()), validate=True)
            result = raw.decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            return await ctx.send(embed=error_embed("Invalid Base64", "That isn't valid Base64 text."))
        await ctx.send(
            embed=fancy_embed(
                f"{E.UNLOCKED} Base64 decoded",
                f"```\n{truncate(result, 1900)}\n```",
                badge=E.UNLOCKED,
                color=OCEAN,
                author=ctx.author,
                footer="Ally Tools • decode",
            )
        )

    @commands.command(name="hash", help="Hash text with md5, sha1, sha256, sha512 or blake2b.", usage="hash <algorithm> <text>")
    async def hash_command(self, ctx: commands.Context, algorithm: str, *, text: str) -> None:
        algo = algorithm.lower().replace("-", "")
        aliases = {"sha": "sha1", "blake2": "blake2b"}
        algo = aliases.get(algo, algo)
        if algo not in ALGORITHMS:
            return await ctx.send(embed=error_embed("Unknown algorithm", f"Choose one of: {', '.join(f'`{a}`' for a in ALGORITHMS)}."))
        digest = hashlib.new(algo, text.encode("utf-8")).hexdigest()
        await ctx.send(
            embed=fancy_embed(
                f"{E.SHIELD} {algo.upper()} hash",
                f"```\n{digest}\n```",
                badge=E.SHIELD,
                color=EMERALD,
                author=ctx.author,
                fields=[(f"{E.PEN} Input", truncate(text, 300), False), (f"{E.ID} Length", f"`{len(digest)}` hex chars", True)],
                footer="Ally Tools • hash",
            )
        )

    @commands.command(name="snowflake", help="Decode a Discord ID into its creation date.", usage="snowflake <id>")
    async def snowflake(self, ctx: commands.Context, snowflake: str) -> None:
        if not snowflake.isdigit():
            return await ctx.send(embed=error_embed("Invalid ID", "A Discord snowflake is a numeric ID."))
        value = int(snowflake)
        discord_epoch = 1420070400000
        ms = (value >> 22) + discord_epoch
        try:
            created = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return await ctx.send(embed=error_embed("Invalid ID", "That number isn't a valid Discord snowflake."))
        await ctx.send(
            embed=fancy_embed(
                f"{E.ID} Snowflake decoded",
                f"Created **{discord.utils.format_dt(created, 'F')}** ({discord.utils.format_dt(created, 'R')})",
                badge=E.ID,
                color=BRAND,
                author=ctx.author,
                fields=[
                    (f"{E.CLOCK} Timestamp", f"`{ms}`", True),
                    (f"{E.ROBOT} Worker", f"`{(value >> 17) & 0x1F}`", True),
                    (f"{E.SPARK} Process", f"`{(value >> 12) & 0x1F}`", True),
                    (f"{E.REFRESH} Increment", f"`{value & 0xFFF}`", True),
                ],
                footer="Ally Tools • snowflake",
            )
        )

    @commands.command(name="color", aliases=["colour"], help="Preview a hex colour with RGB, HSL and decimal values.", usage="color <#hex>")
    async def color(self, ctx: commands.Context, value: str) -> None:
        parsed = parse_color(value)
        if parsed is None:
            return await ctx.send(embed=error_embed("Invalid colour", "Use a hex colour like `#5865F2` or `#f0a`."))
        r, g, b = (parsed >> 16) & 255, (parsed >> 8) & 255, parsed & 255
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        hex_code = f"#{parsed:06X}"
        await ctx.send(
            embed=fancy_embed(
                f"{E.WAND} Colour {hex_code}",
                "Here is a preview of that colour.",
                badge=E.WAND,
                color=parsed,
                author=ctx.author,
                fields=[
                    (f"{E.TEXT} HEX", f"`{hex_code}`", True),
                    (f"{E.CHART} Decimal", f"`{parsed}`", True),
                    (f"{E.PALETTE if hasattr(E, 'PALETTE') else E.GEM} RGB", f"`{r}, {g}, {b}`", True),
                    (f"{E.SPARKLE} HSV", f"`{round(h * 360)}°, {round(s * 100)}%, {round(v * 100)}%`", True),
                ],
                footer="Ally Tools • color",
            )
        )

    @commands.command(name="uuid", help="Generate a random UUID v4.", usage="uuid")
    async def uuid_command(self, ctx: commands.Context) -> None:
        value = str(uuid_module.uuid4())
        await ctx.send(
            embed=fancy_embed(
                f"{E.ID} UUID v4",
                f"`{value}`",
                badge=E.ID,
                color=VIOLET,
                author=ctx.author,
                fields=[(f"{E.TEXT} Compact", f"`{value.replace('-', '')}`", False)],
                footer="Ally Tools • uuid",
            )
        )

    @commands.command(name="password", help="Generate a secure random password.", usage="password [length]")
    async def password(self, ctx: commands.Context, length: int = 18) -> None:
        length = max(8, min(length, 64))
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
        while True:
            value = "".join(secrets.choice(alphabet) for _ in range(length))
            if any(c.islower() for c in value) and any(c.isupper() for c in value) and any(c.isdigit() for c in value) and any(c in "!@#$%^&*()-_=+" for c in value):
                break
        await ctx.send(
            embed=fancy_embed(
                f"{E.LOCKED_PAGE} Secure password ({length} chars)",
                f"`{value}`\n\n{E.WARN} This message is public — delete it after copying.",
                badge=E.LOCKED_PAGE,
                color=AMBER,
                author=ctx.author,
                fields=[("Characters", "Upper • lower • digits • symbols", False)],
                footer="Ally Tools • password",
            )
        )

    @commands.command(name="calc", aliases=["calculate"], help="Evaluate a math expression safely.", usage="calc <expression>")
    async def calc(self, ctx: commands.Context, *, expression: str) -> None:
        try:
            result = safe_eval(expression)
        except ZeroDivisionError:
            return await ctx.send(embed=error_embed("Math error", "Division by zero is not allowed."))
        except (ValueError, SyntaxError, TypeError, OverflowError) as exc:
            return await ctx.send(embed=error_embed("Invalid expression", f"{truncate(exc, 200)}\nTry something like `calc (3 + 5) * 2` or `calc sqrt(144)`."))
        shown = f"{result:,.10g}" if isinstance(result, float) else f"{result:,}"
        await ctx.send(
            embed=fancy_embed(
                f"{E.CHART} Calculator",
                f"```\n{truncate(expression, 400)}\n= {shown}\n```",
                badge=E.CHART,
                color=OCEAN,
                author=ctx.author,
                fields=[(f"{E.SPARK} Result", f"**{shown}**", False)],
                footer="Ally Tools • calc",
            )
        )

    @commands.command(name="time", help="Show the current time in UTC or another timezone.", usage="time [timezone]")
    async def time_command(self, ctx: commands.Context, timezone_name: str = "UTC") -> None:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            zone = ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            return await ctx.send(embed=error_embed("Unknown timezone", "Use an IANA name like `Europe/London`, `America/New_York`, `Asia/Tokyo` or `UTC`."))
        now = datetime.now(zone)
        await ctx.send(
            embed=fancy_embed(
                f"{E.GLOBE} Time in {timezone_name}",
                f"# {now.strftime('%H:%M:%S')}\n**{now.strftime('%A, %d %B %Y')}**",
                badge=E.GLOBE,
                color=CYAN,
                author=ctx.author,
                fields=[
                    (f"{E.CLOCK} Offset", f"`UTC{now.strftime('%z')}`", True),
                    (f"{E.HOURGLASS} Unix", f"`{int(now.timestamp())}`", True),
                    (f"{E.REFRESH} Discord", discord.utils.format_dt(now, "F"), False),
                ],
                footer="Ally Tools • time",
            )
        )

    @commands.command(name="textstats", help="Count characters, words, lines and reading time.", usage="textstats <text>")
    async def textstats(self, ctx: commands.Context, *, text: str) -> None:
        words = text.split()
        lines = text.splitlines() or [text]
        sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
        unique = len({w.lower().strip(".,!?;:\"'") for w in words})
        reading = max(1, round(len(words) / 200)) if words else 0
        await ctx.send(
            embed=fancy_embed(
                f"{E.LIST} Text statistics",
                f"> {truncate(text, 400)}",
                badge=E.LIST,
                color=VIOLET,
                author=ctx.author,
                fields=[
                    (f"{E.TEXT} Characters", f"`{len(text):,}` (`{len(text.replace(' ', '')):,}` no spaces)", True),
                    (f"{E.PEN} Words", f"`{len(words):,}`", True),
                    (f"{E.BOOK} Lines", f"`{len(lines):,}`", True),
                    (f"{E.CHAT} Sentences", f"`{len(sentences):,}`", True),
                    (f"{E.SPARKLE} Unique words", f"`{unique:,}`", True),
                    (f"{E.CLOCK} Reading time", f"`~{reading} min`", True),
                ],
                footer="Ally Tools • textstats",
            )
        )

    @commands.command(name="reverse", help="Reverse text.", usage="reverse <text>")
    async def reverse(self, ctx: commands.Context, *, text: str) -> None:
        await ctx.send(
            embed=fancy_embed(
                f"{E.REFRESH} Reversed",
                f"```\n{truncate(text[::-1], 1900)}\n```",
                badge=E.REFRESH,
                color=ROSE,
                author=ctx.author,
                footer="Ally Tools • reverse",
            )
        )

    @commands.command(name="clap", help="Add clap emoji between every word.", usage="clap <text>")
    async def clap(self, ctx: commands.Context, *, text: str) -> None:
        result = f" {E.CLAP} ".join(text.split())
        await ctx.send(
            embed=fancy_embed(
                f"{E.CLAP} Clap {E.CLAP} text",
                f"**{truncate(result, 1900) or E.CLAP}**",
                badge=E.CLAP,
                color=AMBER,
                author=ctx.author,
                footer="Ally Tools • clap",
            )
        )

    @commands.command(name="mock", help="Mock text in spongebob case.", usage="mock <text>")
    async def mock(self, ctx: commands.Context, *, text: str) -> None:
        result = "".join(ch.upper() if i % 2 else ch.lower() for i, ch in enumerate(text))
        await ctx.send(
            embed=fancy_embed(
                "mOcK tExT",
                f"**{truncate(result, 1900)}**",
                badge=E.SILLY,
                color=GOLD,
                author=ctx.author,
                footer="Ally Tools • mock",
            )
        )

    @commands.command(name="vaporwave", help="Turn text into fullwidth vaporwave characters.", usage="vaporwave <text>")
    async def vaporwave(self, ctx: commands.Context, *, text: str) -> None:
        result = "".join(chr(ord(ch) + 0xFEE0) if "!" <= ch <= "~" else ("　" if ch == " " else ch) for ch in text)
        await ctx.send(
            embed=fancy_embed(
                "ｖａｐｏｒｗａｖｅ",
                truncate(result, 1900),
                badge=E.WAVE,
                color=ROSE,
                author=ctx.author,
                footer="Ally Tools • vaporwave",
            )
        )

    @commands.command(name="binary", help="Convert text to binary.", usage="binary <text>")
    async def binary(self, ctx: commands.Context, *, text: str) -> None:
        result = " ".join(format(b, "08b") for b in text.encode("utf-8"))
        await ctx.send(
            embed=fancy_embed(
                f"{E.CODE} Binary",
                f"```\n{truncate(result, 1900)}\n```",
                badge=E.CODE,
                color=EMERALD,
                author=ctx.author,
                footer="Ally Tools • binary",
            )
        )

    @commands.command(name="unbinary", help="Convert binary back to text.", usage="unbinary <bits>")
    async def unbinary(self, ctx: commands.Context, *, bits: str) -> None:
        cleaned = re.sub(r"[^01]", "", bits)
        if not cleaned or len(cleaned) % 8 != 0:
            return await ctx.send(embed=error_embed("Invalid binary", "Give groups of 8 bits, e.g. `01001000 01101001`."))
        try:
            result = bytes(int(cleaned[i : i + 8], 2) for i in range(0, len(cleaned), 8)).decode("utf-8", errors="replace")
        except ValueError:
            return await ctx.send(embed=error_embed("Invalid binary", "That binary couldn't be decoded."))
        await ctx.send(
            embed=fancy_embed(
                f"{E.TEXT} Decoded binary",
                f"```\n{truncate(result, 1900)}\n```",
                badge=E.TEXT,
                color=OCEAN,
                author=ctx.author,
                footer="Ally Tools • unbinary",
            )
        )

    @commands.command(name="morse", help="Convert text to Morse code.", usage="morse <text>")
    async def morse(self, ctx: commands.Context, *, text: str) -> None:
        words = []
        for word in text.lower().split():
            words.append(" ".join(MORSE.get(ch, ch) for ch in word))
        result = " / ".join(words)
        await ctx.send(
            embed=fancy_embed(
                f"{E.SPARK} Morse code",
                f"```\n{truncate(result, 1900)}\n```",
                badge=E.SPARK,
                color=AMBER,
                author=ctx.author,
                footer="Ally Tools • morse",
            )
        )

    @commands.command(name="unmorse", help="Decode Morse code back to text.", usage="unmorse <morse>")
    async def unmorse(self, ctx: commands.Context, *, code: str) -> None:
        words = []
        for word in code.strip().split("/"):
            letters = [MORSE_REVERSE.get(part, "?") for part in word.split()]
            words.append("".join(letters))
        result = " ".join(words).strip()
        await ctx.send(
            embed=fancy_embed(
                f"{E.TEXT} Decoded Morse",
                f"```\n{truncate(result or '(empty)', 1900)}\n```",
                badge=E.TEXT,
                color=OCEAN,
                author=ctx.author,
                footer="Ally Tools • unmorse",
            )
        )

    @commands.command(name="urlencode", help="URL-encode text for links and queries.", usage="urlencode <text>")
    async def urlencode(self, ctx: commands.Context, *, text: str) -> None:
        result = urllib.parse.quote_plus(text)
        await ctx.send(
            embed=fancy_embed(
                f"{E.LINK} URL encoded",
                f"```\n{truncate(result, 1900)}\n```",
                badge=E.LINK,
                color=CYAN,
                author=ctx.author,
                fields=[(f"{E.LINK} Search link", f"[Open query](https://www.google.com/search?q={result})"[:1024], False)],
                footer="Ally Tools • urlencode",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Tools(bot))
