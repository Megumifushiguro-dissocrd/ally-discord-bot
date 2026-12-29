"""Welcome system: greet new members with a styled embed."""

import json
import os

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "welcome.json")

DEFAULT_MESSAGE = (
    "Hey {mention}, welcome to **{server}**! {join_spark}\n"
    "You're member **#{count}** — grab a seat and say hi."
)


def _load() -> dict:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def _render(member: discord.Member, template: str) -> discord.Embed:
    guild = member.guild
    text = (
        template.replace("{mention}", member.mention)
        .replace("{user}", str(member))
        .replace("{name}", member.name)
        .replace("{server}", guild.name)
        .replace("{count}", str(guild.member_count or "?"))
        .replace("{join_spark}", E.SPARKLE)
    )
    return make_embed(
        f"{E.WELCOME} Welcome to {guild.name}!",
        text,
        color=BRAND,
        thumbnail=member.display_avatar,
        fields=[
            (f"{E.MEMBER} Member", f"{member.mention}", True),
            (f"{E.CLOCK} Account created", discord.utils.format_dt(member.created_at, "R"), True),
        ],
        footer=f"Ally Welcomes • Member #{guild.member_count or '?'}",
    )


class Welcome(commands.Cog, name="Welcome"):
    """Welcome new members with custom messages."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _guild_config(self, guild_id: int) -> dict:
        return _load().get(str(guild_id), {})

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        config = self._guild_config(member.guild.id)
        channel_id = config.get("channel_id")
        if not channel_id or not config.get("enabled", True):
            return
        channel = member.guild.get_channel(int(channel_id))
        if channel is None:
            return
        template = config.get("message") or DEFAULT_MESSAGE
        try:
            await channel.send(embed=_render(member, template))
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.group(name="welcome", help="Configure the welcome message.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome(self, ctx: commands.Context) -> None:
        config = self._guild_config(ctx.guild.id)
        channel = ctx.guild.get_channel(int(config["channel_id"])) if config.get("channel_id") else None
        embed = make_embed(
            f"{E.WELCOME} Welcome settings",
            f"**Channel:** {channel.mention if channel else 'Not set'}\n"
            f"**Status:** {'Enabled' if config.get('enabled', bool(channel)) and channel else 'Disabled'}\n"
            f"**Message:**\n> {config.get('message') or DEFAULT_MESSAGE}",
            color=BRAND,
            fields=[
                ("Placeholders", "`{mention}` `{user}` `{name}` `{server}` `{count}`", False),
                ("Commands", "`welcome channel #chat`\n`welcome message <text>`\n`welcome test`\n`welcome disable`", False),
            ],
        )
        await ctx.send(embed=embed)

    @welcome.command(name="channel", help="Set the welcome channel.", usage="welcome channel <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome_channel(self, ctx: commands.Context, channel: discord.TextChannel) -> None:
        data = _load()
        config = data.setdefault(str(ctx.guild.id), {})
        config["channel_id"] = channel.id
        config["enabled"] = True
        _save(data)
        await ctx.send(
            embed=success_embed(
                "Welcome channel set",
                f"New members will be welcomed in {channel.mention}.",
                fields=[(f"{E.WELCOME} Preview", "Run `welcome test` to see it.", False)],
            )
        )

    @welcome.command(name="message", help="Set the welcome message text.", usage="welcome message <text>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome_message(self, ctx: commands.Context, *, text: str) -> None:
        data = _load()
        config = data.setdefault(str(ctx.guild.id), {})
        config["message"] = text[:1500]
        _save(data)
        await ctx.send(
            embed=success_embed("Welcome message updated", f"New message:\n> {config['message']}")
        )

    @welcome.command(name="test", help="Send a test welcome for yourself.", usage="welcome test")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome_test(self, ctx: commands.Context) -> None:
        config = self._guild_config(ctx.guild.id)
        template = config.get("message") or DEFAULT_MESSAGE
        await ctx.send(embed=_render(ctx.author, template))

    @welcome.command(name="disable", help="Turn off welcome messages.", usage="welcome disable")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome_disable(self, ctx: commands.Context) -> None:
        data = _load()
        data.setdefault(str(ctx.guild.id), {})["enabled"] = False
        _save(data)
        await ctx.send(embed=success_embed("Welcome disabled", "Welcome messages are now turned off."))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Welcome(bot))
