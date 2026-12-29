"""Server insight tools: icons, stats, channels, roles, emojis, boosts, invites and audit log."""

from __future__ import annotations

import discord
from discord.ext import commands

import emoji as E
from utils import (
    AURORA,
    BRAND,
    CYAN,
    GOLD,
    OCEAN,
    VIOLET,
    error_embed,
    fancy_embed,
    humanize_number,
    make_embed,
    progress_bar,
    short_date,
    truncate,
)


def _join_links(items: list[tuple[str, str | None]]) -> str:
    return " • ".join(f"[{label}]({url})" for label, url in items if url) or "None"


class ServerTools(commands.Cog, name="ServerTools"):
    """Deep-dive server information cards."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="servericon", aliases=["icon"], help="Show the server icon in every size and format.", usage="servericon")
    @commands.guild_only()
    async def servericon(self, ctx: commands.Context) -> None:
        icon = ctx.guild.icon
        if icon is None:
            return await ctx.send(embed=fancy_embed("Server icon", "This server has no icon set.", badge=E.PICTURE, color=BRAND, footer="Ally ServerTools"))
        embed = fancy_embed(
            f"{ctx.guild.name} icon",
            _join_links(
                [
                    ("PNG 1024", icon.replace(size=1024, format="png").url),
                    ("JPG 1024", icon.replace(size=1024, format="jpg").url),
                    ("WebP 1024", icon.replace(size=1024, format="webp").url),
                    ("Animated", icon.replace(size=1024, format="gif").url if icon.is_animated() else None),
                ]
            ),
            badge=E.PICTURE,
            color=VIOLET,
            author=ctx.author,
            image=icon.replace(size=512),
            fields=[(f"{E.ID} Server ID", f"`{ctx.guild.id}`", True), (f"{E.CLOCK} Created", discord.utils.format_dt(ctx.guild.created_at, "D"), True)],
            footer="Ally ServerTools • servericon",
        )
        await ctx.send(embed=embed)

    @commands.command(name="serverbanner", help="Show the server banner, splash and discovery splash.", usage="serverbanner")
    @commands.guild_only()
    async def serverbanner(self, ctx: commands.Context) -> None:
        guild = ctx.guild
        banner = guild.banner or guild.splash or guild.discovery_splash
        if banner is None:
            return await ctx.send(embed=fancy_embed("Server banner", "This server has no banner or splash images.", badge=E.BANNER, color=BRAND, footer="Ally ServerTools"))
        links = _join_links(
            [
                ("Banner", guild.banner.url if guild.banner else None),
                ("Splash", guild.splash.url if guild.splash else None),
                ("Discovery", guild.discovery_splash.url if guild.discovery_splash else None),
            ]
        )
        await ctx.send(
            embed=fancy_embed(
                f"{guild.name} banner",
                links,
                badge=E.BANNER,
                color=CYAN,
                author=ctx.author,
                image=banner.replace(size=1024),
                fields=[(f"{E.CHANNEL} Channels", f"`{len(guild.channels)}`", True), (f"{E.USERS} Members", f"`{humanize_number(guild.member_count)}`", True)],
                footer="Ally ServerTools • serverbanner",
            )
        )

    @commands.command(name="serverstats", aliases=["stats"], help="Show a full server statistics card.", usage="serverstats")
    @commands.guild_only()
    async def serverstats(self, ctx: commands.Context) -> None:
        g = ctx.guild
        humans = sum(1 for m in g.members if not m.bot)
        bots = sum(1 for m in g.members if m.bot)
        online = sum(1 for m in g.members if m.status != discord.Status.offline)
        text_ch = sum(1 for c in g.channels if isinstance(c, discord.TextChannel))
        voice_ch = sum(1 for c in g.channels if isinstance(c, discord.VoiceChannel))
        cats = sum(1 for c in g.channels if isinstance(c, discord.CategoryChannel))
        boost_ratio = min(1.0, g.premium_subscription_count / 14) if g.premium_tier < 3 else 1.0
        embed = fancy_embed(
            f"{g.name} at a glance",
            f"**Channels** `{len(g.channels)}` • **Roles** `{len(g.roles)}` • **Emojis** `{len(g.emojis)}` • **Stickers** `{len(g.stickers)}`",
            badge=E.CHART,
            color=BRAND,
            author=ctx.author,
            thumbnail=g.icon,
            fields=[
                (f"{E.USERS} Members", f"**{humanize_number(g.member_count or 0)}**\n`{humans}` humans • `{bots}` bots", True),
                (f"{E.GLOW} Online", f"**{humanize_number(online)}**\n`{int(online / max(1, g.member_count or 1) * 100)}%` active", True),
                (f"{E.SERVERS} Structure", f"`{text_ch}` text • `{voice_ch}` voice\n`{cats}` categories", True),
                (f"{E.BOOST} Boost progress", f"Level **{g.premium_tier}** • {g.premium_subscription_count} boosts\n`{progress_bar(boost_ratio, 1.0, 10)}`", False),
                (f"{E.CROWN} Owner", g.owner.mention if g.owner else "Unknown", True),
                (f"{E.CLOCK} Created", short_date(g.created_at), True),
                (f"{E.ID} ID", f"`{g.id}`", True),
            ],
            footer="Ally ServerTools • serverstats",
        )
        await ctx.send(embed=embed)

    @commands.command(name="membercount", aliases=["members"], help="Break down members by humans, bots and online.", usage="membercount")
    @commands.guild_only()
    async def membercount(self, ctx: commands.Context) -> None:
        g = ctx.guild
        humans = sum(1 for m in g.members if not m.bot)
        bots = sum(1 for m in g.members if m.bot)
        online = sum(1 for m in g.members if m.status != discord.Status.offline)
        total = g.member_count or len(g.members)
        embed = fancy_embed(
            f"{E.USERS} Member count",
            f"**{humanize_number(total)}** members total",
            badge=E.USERS,
            color=OCEAN,
            author=ctx.author,
            thumbnail=g.icon,
            fields=[
                (f"{E.MEMBER} Humans", f"`{humans}`", True),
                (f"{E.ROBOT} Bots", f"`{bots}`", True),
                (f"{E.GLOW} Online", f"`{online}`", True),
                ("Humans vs bots", progress_bar(humans, max(1, total), 14), False),
                ("Active now", progress_bar(online, max(1, total), 14), False),
            ],
            footer="Ally ServerTools • membercount",
        )
        await ctx.send(embed=embed)

    @commands.command(name="channelinfo", help="Show details about a channel.", usage="channelinfo [#channel]")
    @commands.guild_only()
    async def channelinfo(self, ctx: commands.Context, channel: discord.abc.GuildChannel | None = None) -> None:
        ch = channel or ctx.channel
        kind = str(getattr(ch, "type", "unknown")).replace("_", " ").replace("Channel", "").strip().title() or "Channel"
        fields = [
            (f"{E.ID} ID", f"`{ch.id}`", True),
            (f"{E.CLOCK} Created", discord.utils.format_dt(ch.created_at, "R"), True),
            (f"{E.CATEGORY} Category", ch.category.mention if getattr(ch, "category", None) else "None", True),
        ]
        if isinstance(ch, (discord.TextChannel, discord.VoiceChannel, discord.Thread)):
            fields.append((f"{E.SLOWMODE} Slowmode", f"`{getattr(ch, 'slowmode_delay', 0) or 0}s`", True))
        if isinstance(ch, discord.TextChannel):
            fields.extend(
                [
                    (f"{E.MEMBER} Members", f"`{humanize_number(len(ch.members))}`", True),
                    (f"{E.CHANNEL} Topic", truncate(ch.topic or "No topic set", 1024), False),
                    (f"{E.NSFW} Age restricted", "Yes" if ch.nsfw else "No", True),
                ]
            )
        elif isinstance(ch, discord.VoiceChannel):
            fields.extend(
                [
                    (f"{E.WAVE} Bitrate", f"`{ch.bitrate // 1000} kbps`", True),
                    (f"{E.USERS} User limit", f"`{ch.user_limit or '∞'}`", True),
                    (f"{E.MEMBER} Connected", f"`{len(ch.members)}`", True),
                ]
            )
        await ctx.send(
            embed=fancy_embed(
                f"{E.CHANNEL} {getattr(ch, 'name', 'unknown')}",
                f"**{kind}** in **{ctx.guild.name}**",
                badge=E.CHANNEL,
                color=BRAND,
                author=ctx.author,
                thumbnail=ctx.guild.icon,
                fields=fields,
                footer="Ally ServerTools • channelinfo",
            )
        )

    @commands.command(name="channelperms", help="Show permission overwrites for a channel.", usage="channelperms [#channel]")
    @commands.guild_only()
    async def channelperms(self, ctx: commands.Context, channel: discord.abc.GuildChannel | None = None) -> None:
        ch = channel or ctx.channel
        overwrites = list(ch.overwrites.items())[:15]
        if not overwrites:
            return await ctx.send(embed=fancy_embed("Permission overwrites", f"{ch.mention} has no custom overwrites.", badge=E.SHIELD, color=BRAND, footer="Ally ServerTools"))
        lines = []
        for target, overwrite in overwrites:
            allowed, denied = overwrite.pair()
            allow_names = [k.replace("_", " ") for k, v in allowed if v]
            deny_names = [k.replace("_", " ") for k, v in denied if v]
            name = target.mention if hasattr(target, "mention") else f"`{target}`"
            lines.append(f"{name} — {E.TICK} {truncate(', '.join(allow_names) or 'none', 70)} {E.CROSS} {truncate(', '.join(deny_names) or 'none', 70)}")
        await ctx.send(
            embed=fancy_embed(
                f"{E.SHIELD} Overwrites in #{getattr(ch, 'name', 'channel')}",
                truncate("\n".join(lines), 4000),
                badge=E.SHIELD,
                color=VIOLET,
                author=ctx.author,
                footer="Ally ServerTools • channelperms",
            )
        )

    @commands.command(name="roleinfo", help="Show detailed information about a role.", usage="roleinfo <role>")
    @commands.guild_only()
    async def roleinfo(self, ctx: commands.Context, *, role: discord.Role) -> None:
        perms = [name.replace("_", " ") for name, value in role.permissions if value]
        embed = fancy_embed(
            f"{E.ROLE} {role.name}",
            f"**{len(role.members)}** member(s) • Position **#{role.position}**",
            badge=E.ROLE,
            color=role.color.value or BRAND,
            author=ctx.author,
            fields=[
                (f"{E.ID} ID", f"`{role.id}`", True),
                (f"{E.GOLD} Colour", f"`{role.color}`", True),
                (f"{E.CLOCK} Created", discord.utils.format_dt(role.created_at, "R"), True),
                (f"{E.CROWN} Hoisted", "Yes" if role.hoist else "No", True),
                (f"{E.MENTION} Mentionable", "Yes" if role.mentionable else "No", True),
                (f"{E.ROBOT} Managed", "Yes" if role.managed else "No", True),
                (f"{E.SHIELD} Key permissions ({len(perms)})", truncate(", ".join(perms) or "None", 1024), False),
            ],
            footer="Ally ServerTools • roleinfo",
        )
        await ctx.send(embed=embed)

    @commands.command(name="roleslist", help="List every role in the server by position.", usage="roleslist")
    @commands.guild_only()
    async def roleslist(self, ctx: commands.Context) -> None:
        roles = [r for r in reversed(ctx.guild.roles) if not r.is_default()][:25]
        lines = [f"`{r.position:>3}` {r.mention} • **{len(r.members)}** members" for r in roles] or ["No roles."]
        await ctx.send(
            embed=fancy_embed(
                f"{E.ROLE} Roles ({len(ctx.guild.roles) - 1})",
                truncate("\n".join(lines), 4000),
                badge=E.ROLE,
                color=GOLD,
                author=ctx.author,
                footer="Ally ServerTools • roleslist",
            )
        )

    @commands.command(name="emojis", help="List the server's custom emojis.", usage="emojis")
    @commands.guild_only()
    async def emojis(self, ctx: commands.Context) -> None:
        emojis = ctx.guild.emojis[:40]
        if not emojis:
            return await ctx.send(embed=fancy_embed("Custom emojis", "This server has no custom emojis.", badge=E.EMOJI, color=BRAND, footer="Ally ServerTools"))
        lines = []
        for index, item in enumerate(emojis):
            animated = " (animated)" if item.animated else ""
            lines.append(f"{item} `:{item.name}:`{animated}")
            if (index + 1) % 4 == 0:
                lines.append("")
        await ctx.send(
            embed=fancy_embed(
                f"{E.EMOJI} Custom emojis ({len(ctx.guild.emojis)})",
                truncate("\n".join(lines), 4000),
                badge=E.EMOJI,
                color=CYAN,
                author=ctx.author,
                fields=[
                    ("Limits", f"`{len(ctx.guild.emojis)}/{ctx.guild.emoji_limit}` emojis • `{len(ctx.guild.stickers)}/{ctx.guild.sticker_limit}` stickers", False)
                ],
                footer="Ally ServerTools • emojis",
            )
        )

    @commands.command(name="stickers", help="List the server's custom stickers.", usage="stickers")
    @commands.guild_only()
    async def stickers(self, ctx: commands.Context) -> None:
        stickers = ctx.guild.stickers[:20]
        if not stickers:
            return await ctx.send(embed=fancy_embed("Stickers", "This server has no custom stickers.", badge=E.STICKER, color=BRAND, footer="Ally ServerTools"))
        lines = [f"{E.STICKER} **{s.name}** • `{s.id}` • {s.format}" for s in stickers]
        await ctx.send(
            embed=fancy_embed(
                f"{E.STICKER} Stickers ({len(ctx.guild.stickers)})",
                "\n".join(lines),
                badge=E.STICKER,
                color=VIOLET,
                author=ctx.author,
                footer="Ally ServerTools • stickers",
            )
        )

    @commands.command(name="boosts", help="Show boost status and the server's boosters.", usage="boosts")
    @commands.guild_only()
    async def boosts(self, ctx: commands.Context) -> None:
        g = ctx.guild
        boosters = [m for m in g.premium_subscribers][:20]
        embed = fancy_embed(
            f"{E.BOOST} Boost status — Level {g.premium_tier}",
            f"**{g.premium_subscription_count}** boost(s) powering the server.",
            badge=E.BOOST,
            color=0xF47FFF,
            author=ctx.author,
            thumbnail=g.icon,
            fields=[
                (f"{E.BOOST} Progress", progress_bar(g.premium_subscription_count, 14 if g.premium_tier < 3 else 14, 14), False),
                (f"{E.HEART} Boosters ({len(boosters)})", truncate(" ".join(m.mention for m in boosters) or "No boosters yet.", 1024), False),
            ],
            footer="Ally ServerTools • boosts",
        )
        await ctx.send(embed=embed)

    @commands.command(name="invites", help="List active invites in this server.", usage="invites")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    @commands.bot_has_permissions(manage_guild=True)
    async def invites(self, ctx: commands.Context) -> None:
        try:
            invites = await ctx.guild.invites()
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I need **Manage Server** to list invites."))
        if not invites:
            return await ctx.send(embed=fancy_embed("Active invites", "There are no active invites.", badge=E.LINK, color=BRAND, footer="Ally ServerTools"))
        lines = []
        for inv in invites[:20]:
            uses = f"{inv.uses}/{inv.max_uses}" if inv.max_uses else f"{inv.uses or 0}/∞"
            lines.append(f"{E.LINK} `{inv.code}` • **{inv.uses or 0}** uses • inviter {inv.inviter.mention if inv.inviter else 'unknown'} • {uses}")
        await ctx.send(
            embed=fancy_embed(
                f"{E.LINK} Active invites ({len(invites)})",
                truncate("\n".join(lines), 4000),
                badge=E.LINK,
                color=OCEAN,
                author=ctx.author,
                footer="Ally ServerTools • invites",
            )
        )

    @commands.command(name="audit", help="Show the most recent audit log entries.", usage="audit [limit]")
    @commands.guild_only()
    @commands.has_permissions(view_audit_log=True)
    @commands.bot_has_permissions(view_audit_log=True)
    async def audit(self, ctx: commands.Context, limit: int = 8) -> None:
        limit = max(1, min(limit, 15))
        try:
            entries = [entry async for entry in ctx.guild.audit_logs(limit=limit)]
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I need **View Audit Log** to read audit entries."))
        if not entries:
            return await ctx.send(embed=fancy_embed("Audit log", "No audit log entries found.", badge=E.CASE, color=BRAND, footer="Ally ServerTools"))
        lines = []
        for entry in entries:
            action = getattr(getattr(entry, "action", None), "name", str(entry.action)).replace("_", " ")
            actor = entry.user.mention if entry.user else "Unknown"
            when = discord.utils.format_dt(entry.created_at, "R")
            target = f" → **{entry.target}**" if entry.target else ""
            reason = f" — *{truncate(entry.reason, 60)}*" if entry.reason else ""
            lines.append(f"{E.CASE} {when} • {actor} `{action}`{truncate(target, 60)}{reason}")
        await ctx.send(
            embed=fancy_embed(
                f"{E.CASE} Recent audit log",
                truncate("\n".join(lines), 4000),
                badge=E.CASE,
                color=VIOLET,
                author=ctx.author,
                footer="Ally ServerTools • audit",
            )
        )

    @commands.command(name="newmembers", help="List the most recently joined members.", usage="newmembers [count]")
    @commands.guild_only()
    async def newmembers(self, ctx: commands.Context, count: int = 10) -> None:
        count = max(1, min(count, 20))
        members = sorted((m for m in ctx.guild.members if m.joined_at), key=lambda m: m.joined_at, reverse=True)[:count]
        if not members:
            return await ctx.send(embed=fancy_embed("New members", "No member join data available.", badge=E.WELCOME, color=BRAND, footer="Ally ServerTools"))
        lines = [f"{E.WELCOME} {m.mention} • joined {discord.utils.format_dt(m.joined_at, 'R')} • account {discord.utils.format_dt(m.created_at, 'R')}" for m in members]
        await ctx.send(
            embed=fancy_embed(
                f"{E.WELCOME} Newest members",
                "\n".join(lines),
                badge=E.WELCOME,
                color=AURORA,
                author=ctx.author,
                footer="Ally ServerTools • newmembers",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ServerTools(bot))
