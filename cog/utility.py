"""Utility commands: ping, avatar, userinfo, serverinfo, botinfo."""

import time

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, INFO, make_embed, info_embed


class Utility(commands.Cog, name="Utility"):
    """Info commands every server needs."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="ping", help="Check the bot's latency.", usage="ping")
    async def ping(self, ctx: commands.Context) -> None:
        latency = round(self.bot.latency * 1000)
        embed = make_embed(
            f"{E.PING} Pong!",
            f"**WebSocket:** `{latency} ms`",
            color=BRAND,
        )
        message = await ctx.send(embed=embed)
        roundtrip = round((message.created_at - ctx.message.created_at).total_seconds() * 1000)
        embed.add_field(name="Roundtrip", value=f"`{roundtrip} ms`", inline=False)
        await message.edit(embed=embed)

    @commands.command(name="avatar", help="Show a member's avatar.", usage="avatar [member]")
    @commands.guild_only()
    async def avatar(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        embed = make_embed(
            f"{E.MEMBER} {member.display_name}'s avatar",
            color=BRAND,
            image=member.display_avatar.with_size(512),
            fields=[
                (f"{E.LINK} PNG", f"[Open]({member.display_avatar.with_format('png').url})", True),
                (f"{E.LINK} JPG", f"[Open]({member.display_avatar.with_format('jpg').url})", True),
            ],
            footer="Ally Utility • avatar",
        )
        await ctx.send(embed=embed)

    @commands.command(name="userinfo", help="Show information about a member.", usage="userinfo [member]")
    @commands.guild_only()
    async def userinfo(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        roles = [r.mention for r in reversed(member.roles) if r != ctx.guild.default_role]
        embed = make_embed(
            f"{E.MEMBER} User info — {member}",
            color=BRAND,
            thumbnail=member.display_avatar,
            fields=[
                (f"{E.MEMBER} Member", f"{member.mention}\n`{member.id}`", True),
                (f"{E.CROWN} Top role", member.top_role.mention, True),
                (f"{E.CLOCK} Joined", discord.utils.format_dt(member.joined_at, "R") if member.joined_at else "Unknown", True),
                (f"{E.CLOCK} Created", discord.utils.format_dt(member.created_at, "R"), True),
                (f"{E.ROBOT} Bot", "Yes" if member.bot else "No", True),
                (f"{E.LIST} Roles ({len(roles)})", " ".join(roles[:20]) or "None", False),
            ],
            footer="Ally Utility • userinfo",
        )
        await ctx.send(embed=embed)

    @commands.command(name="serverinfo", help="Show information about this server.", usage="serverinfo")
    @commands.guild_only()
    async def serverinfo(self, ctx: commands.Context) -> None:
        guild = ctx.guild
        embed = make_embed(
            f"{E.SERVERS} Server info — {guild.name}",
            color=BRAND,
            thumbnail=guild.icon,
            fields=[
                (f"{E.CROWN} Owner", f"{guild.owner.mention if guild.owner else 'Unknown'}", True),
                (f"{E.USERS} Members", f"`{guild.member_count}`", True),
                (f"{E.SERVERS} Channels", f"`{len(guild.channels)}`", True),
                (f"{E.LIST} Roles", f"`{len(guild.roles)}`", True),
                (f"{E.SPARKLE} Boosts", f"`{guild.premium_subscription_count}` (level {guild.premium_tier})", True),
                (f"{E.CLOCK} Created", discord.utils.format_dt(guild.created_at, "R"), True),
                (f"ID", f"`{guild.id}`", False),
            ],
            footer="Ally Utility • serverinfo",
        )
        await ctx.send(embed=embed)

    @commands.command(name="botinfo", help="Show information about Ally.", usage="botinfo")
    async def botinfo(self, ctx: commands.Context) -> None:
        uptime = int(time.time() - self.bot.started_at)
        days, rem = divmod(uptime, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, seconds = divmod(rem, 60)
        embed = info_embed(
            "About Ally",
            "Your friendly AI Discord bot — answers, moderation, welcome and more.",
            thumbnail=self.bot.user.display_avatar,
            fields=[
                (f"{E.ROBOT} Bot", f"{self.bot.user.mention}\n`{self.bot.user.id}`", True),
                (f"{E.PREFIX} Prefix", f"`{self.bot.prefix}`", True),
                (f"{E.SERVERS} Servers", f"`{len(self.bot.guilds)}`", True),
                (f"{E.USERS} Members", f"`{sum(g.member_count or 0 for g in self.bot.guilds)}`", True),
                (f"{E.CHART} Commands", f"`{len(self.bot.commands)}`", True),
                (f"{E.SPARKLE} AI model", f"`{self.bot.model}`", True),
                (f"{E.CLOCK} Uptime", f"`{days}d {hours}h {minutes}m {seconds}s`", False),
            ],
            footer="Ally • botinfo",
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Utility(bot))
