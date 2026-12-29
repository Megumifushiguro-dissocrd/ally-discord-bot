"""Member profiles: rich profile cards, banners, badges, roles, permissions, comparisons and bios."""

from __future__ import annotations

from datetime import datetime, timezone

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    AURORA,
    BRAND,
    CYAN,
    GOLD,
    OCEAN,
    ROSE,
    VIOLET,
    error_embed,
    fancy_embed,
    format_duration,
    gradient_color,
    make_embed,
    truncate,
)

BIOS_KEY = "profiles"

FLAG_LABELS = {
    "staff": "Discord Staff",
    "partner": "Partnered Server Owner",
    "hypesquad": "HypeSquad Events",
    "bug_hunter": "Bug Hunter",
    "bug_hunter_level_2": "Bug Hunter Level 2",
    "hypesquad_bravery": "HypeSquad Bravery",
    "hypesquad_brilliance": "HypeSquad Brilliance",
    "hypesquad_balance": "HypeSquad Balance",
    "early_supporter": "Early Supporter",
    "verified_bot_developer": "Verified Bot Developer",
    "early_verified_bot_developer": "Early Verified Bot Developer",
    "active_developer": "Active Developer",
    "discord_certified_moderator": "Certified Moderator",
}


def _badges(member: discord.Member) -> list[str]:
    badges: list[str] = []
    flags = getattr(member, "public_flags", None)
    if flags is not None:
        for attr, label in FLAG_LABELS.items():
            if getattr(flags, attr, False):
                badges.append(label)
    if member.premium_since is not None:
        badges.append("Server Booster")
    perms = getattr(member.guild_permissions, "administrator", False)
    if perms:
        badges.append("Administrator")
    if member.id == member.guild.owner_id:
        badges.append("Server Owner")
    return badges


def _account_age(member: discord.Member) -> str:
    delta = datetime.now(timezone.utc) - member.created_at
    return format_duration(delta)


class Profile(commands.Cog, name="Profile"):
    """Everything about a member, beautifully presented."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _bio(self, guild_id: int, user_id: int) -> str:
        store = load_json(BIOS_KEY, {})
        return str(store.get(str(guild_id), {}).get(str(user_id), "")) if isinstance(store, dict) else ""

    @commands.command(name="profile", aliases=["whois"], help="Show a rich profile card for a member.", usage="profile [member]")
    @commands.guild_only()
    async def profile(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        roles = [r for r in reversed(member.roles) if r != ctx.guild.default_role]
        badges = _badges(member)
        bio = self._bio(ctx.guild.id, member.id)
        try:
            from cog.leveling import get_user_level

            level_data = get_user_level(ctx.guild.id, member.id)
        except Exception:  # noqa: BLE001
            level_data = None
        fields = [
            (f"{E.USERS} Identity", f"{member.mention}\n`{member}` • `{member.id}`", True),
            (f"{E.CROWN} Top role", member.top_role.mention if member.top_role and not member.top_role.is_default() else "None", True),
            (f"{E.CLOCK} Joined", discord.utils.format_dt(member.joined_at, "R") if member.joined_at else "Unknown", True),
            (f"{E.CALENDAR} Account created", f"{discord.utils.format_dt(member.created_at, 'R')}\n`{_account_age(member)}` old", True),
            (f"{E.BADGE} Badges ({len(badges)})", truncate(" • ".join(badges) or "No public badges", 1024), False),
            (f"{E.ROLE} Roles ({len(roles)})", truncate(" ".join(r.mention for r in roles[:25]) or "None", 1024), False),
        ]
        if bio:
            fields.insert(3, (f"{E.PEN} Bio", truncate(bio, 1024), False))
        if level_data and (level_data.get("xp") or level_data.get("messages")):
            fields.insert(
                4,
                (
                    f"{E.LEVEL} Level {level_data['level']}",
                    f"`{level_data['xp']}` XP • `{level_data.get('messages', 0)}` messages",
                    True,
                ),
            )
        embed = fancy_embed(
            f"{member.display_name}",
            bio or f"Profile of **{member}** in **{ctx.guild.name}**.",
            badge=E.PROFILE,
            color=gradient_color(member.id),
            author=member,
            target=member,
            fields=fields,
            footer="Ally Profiles • profile [member] • bio set <text>",
        )
        if member.banner:
            embed.set_image(url=member.banner.url)
        await ctx.send(embed=embed)

    @commands.command(name="banner", help="Show a member's profile banner.", usage="banner [member]")
    @commands.guild_only()
    async def banner(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        banner = getattr(member, "banner", None) or getattr(member, "display_banner", None)
        if banner is None:
            try:
                user = await self.bot.fetch_user(member.id)
                banner = getattr(user, "banner", None)
            except discord.HTTPException:
                banner = None
        if banner is None:
            return await ctx.send(embed=fancy_embed("No banner", f"**{member}** doesn't have a profile banner.", badge=E.BANNER, color=BRAND, author=ctx.author, footer="Ally Profiles"))
        await ctx.send(
            embed=fancy_embed(
                f"{member.display_name}'s banner",
                f"[PNG]({banner.replace(format='png', size=1024).url}) • [JPG]({banner.replace(format='jpg', size=1024).url}) • [GIF]({banner.replace(format='gif', size=1024).url})",
                badge=E.BANNER,
                color=member.color.value or CYAN,
                author=member,
                image=banner.replace(size=1024),
                footer="Ally Profiles • banner",
            )
        )

    @commands.command(name="badges", help="List a member's public badges and achievements.", usage="badges [member]")
    @commands.guild_only()
    async def badges(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        badges = _badges(member)
        lines = [f"{E.BADGE} **{b}**" for b in badges] or ["No public badges on this account."]
        await ctx.send(
            embed=fancy_embed(
                f"{E.BADGE} Badges — {member.display_name}",
                "\n".join(lines),
                badge=E.BADGE,
                color=GOLD,
                author=ctx.author,
                thumbnail=member.display_avatar,
                footer="Ally Profiles • badges",
            )
        )

    @commands.command(name="memberroles", help="List all roles a member has.", usage="memberroles [member]")
    @commands.guild_only()
    async def memberroles(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        roles = [r for r in reversed(member.roles) if r != ctx.guild.default_role]
        lines = [f"`{i:>2}` {r.mention} • `{len(r.members)}` members" for i, r in enumerate(roles, start=1)]
        await ctx.send(
            embed=fancy_embed(
                f"{E.ROLE} Roles for {member.display_name} ({len(roles)})",
                truncate("\n".join(lines) or "This member has no roles.", 4000),
                badge=E.ROLE,
                color=(member.color.value or VIOLET),
                author=ctx.author,
                thumbnail=member.display_avatar,
                footer="Ally Profiles • memberroles",
            )
        )

    @commands.command(name="accountage", help="Show how old a member's account is.", usage="accountage [member]")
    @commands.guild_only()
    async def accountage(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        age = datetime.now(timezone.utc) - member.created_at
        days = age.days
        await ctx.send(
            embed=fancy_embed(
                f"{E.CALENDAR} Account age — {member.display_name}",
                f"Created **{discord.utils.format_dt(member.created_at, 'R')}**\nAccount is **{days:,} days** old.",
                badge=E.CALENDAR,
                color=OCEAN if days > 365 else GOLD,
                author=ctx.author,
                target=member,
                fields=[
                    (f"{E.CLOCK} Exact", f"`{member.created_at.strftime('%Y-%m-%d %H:%M:%S')} UTC`", False),
                    (f"{E.MEMBER} New account?", "Yes — under 30 days" if days < 30 else "No", True),
                ],
                footer="Ally Profiles • accountage",
            )
        )

    @commands.command(name="joined", help="Show when a member joined and their join position.", usage="joined [member]")
    @commands.guild_only()
    async def joined(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        if member.joined_at is None:
            return await ctx.send(embed=error_embed("Unknown join date", "Discord didn't provide a join date for that member."))
        ordered = sorted((m for m in ctx.guild.members if m.joined_at), key=lambda m: m.joined_at)
        position = next((i + 1 for i, m in enumerate(ordered) if m.id == member.id), None)
        await ctx.send(
            embed=fancy_embed(
                f"{E.WELCOME} Join info — {member.display_name}",
                f"Joined **{discord.utils.format_dt(member.joined_at, 'F')}** ({discord.utils.format_dt(member.joined_at, 'R')}).",
                badge=E.WELCOME,
                color=AURORA,
                author=ctx.author,
                target=member,
                fields=[
                    (f"{E.RANK} Join position", f"**#{position or '?'}** of {len(ordered)}", True),
                    (f"{E.CLOCK} Time in server", f"`{format_duration(datetime.now(timezone.utc) - member.joined_at)}`", True),
                ],
                footer="Ally Profiles • joined",
            )
        )

    @commands.command(name="compare", help="Compare two members side by side.", usage="compare <member1> <member2>")
    @commands.guild_only()
    async def compare(self, ctx: commands.Context, first: discord.Member, second: discord.Member) -> None:
        def role_count(m: discord.Member) -> int:
            return max(0, len(m.roles) - 1)

        rows = [
            ("Account created", discord.utils.format_dt(first.created_at, "D"), discord.utils.format_dt(second.created_at, "D")),
            ("Server joined", discord.utils.format_dt(first.joined_at, "D") if first.joined_at else "?", discord.utils.format_dt(second.joined_at, "D") if second.joined_at else "?"),
            ("Roles", str(role_count(first)), str(role_count(second))),
            ("Top role", first.top_role.mention, second.top_role.mention),
            ("Bot", "Yes" if first.bot else "No", "Yes" if second.bot else "No"),
        ]
        lines = [f"**{label}**\n{E.ARROW} {left}  vs  {right}" for label, left, right in rows]
        await ctx.send(
            embed=fancy_embed(
                f"{E.SCALE} {first.display_name} vs {second.display_name}",
                "\n\n".join(lines),
                badge=E.SCALE,
                color=VIOLET,
                author=ctx.author,
                thumbnail=second.display_avatar,
                fields=[(f"{E.MEMBER} Members", f"{first.mention} vs {second.mention}", False)],
                footer="Ally Profiles • compare",
            )
        )

    @commands.command(name="permissions", aliases=["perms"], help="Show a member's effective permissions in this channel.", usage="permissions [member]")
    @commands.guild_only()
    async def permissions(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        perms = ctx.channel.permissions_for(member)
        allowed = [name.replace("_", " ") for name, value in perms if value]
        denied_key = ["administrator", "manage_guild", "manage_messages", "manage_channels", "manage_roles", "ban_members", "kick_members", "moderate_members"]
        status = "\n".join(f"{E.TICK if getattr(perms, p, False) else E.CROSS} `{p.replace('_', ' ')}`" for p in denied_key)
        await ctx.send(
            embed=fancy_embed(
                f"{E.SHIELD} Permissions — {member.display_name}",
                status,
                badge=E.SHIELD,
                color=BRAND,
                author=ctx.author,
                target=member,
                fields=[
                    (f"{E.CHANNEL} Channel", ctx.channel.mention, True),
                    (f"{E.LIST} Total allowed", f"`{len(allowed)}`", True),
                    (f"{E.INFO} All", truncate(", ".join(allowed), 1024), False),
                ],
                footer="Ally Profiles • permissions",
            )
        )

    # ---- bios -------------------------------------------------------------
    @commands.group(name="bio", help="Set, view or clear your server profile bio.", invoke_without_command=True)
    @commands.guild_only()
    async def bio(self, ctx: commands.Context) -> None:
        bio = self._bio(ctx.guild.id, ctx.author.id)
        await ctx.send(
            embed=fancy_embed(
                f"{E.PEN} Your bio",
                bio or "You don't have a bio set yet. Use `bio set <text>`.",
                badge=E.PEN,
                color=BRAND,
                author=ctx.author,
                fields=[("Commands", "`bio set <text>`\n`bio view [member]`\n`bio clear`", False)],
                footer="Ally Profiles • bio",
            )
        )

    @bio.command(name="set", help="Set your profile bio for this server.", usage="bio set <text>")
    @commands.guild_only()
    async def bio_set(self, ctx: commands.Context, *, text: str) -> None:
        store = load_json(BIOS_KEY, {})
        store.setdefault(str(ctx.guild.id), {})[str(ctx.author.id)] = text[:300]
        save_json(BIOS_KEY, store)
        await ctx.send(
            embed=fancy_embed(
                "Bio saved",
                f"Your bio is now:\n> {truncate(text, 300)}",
                badge=E.TICK,
                color=OCEAN,
                author=ctx.author,
                footer="Ally Profiles • bio",
            )
        )

    @bio.command(name="view", help="View a member's bio.", usage="bio view [member]")
    @commands.guild_only()
    async def bio_view(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        bio = self._bio(ctx.guild.id, member.id)
        await ctx.send(
            embed=fancy_embed(
                f"{E.PEN} {member.display_name}'s bio",
                f"> {bio}" if bio else "No bio set.",
                badge=E.PEN,
                color=gradient_color(member.id),
                author=member,
                target=member,
                footer="Ally Profiles • bio",
            )
        )

    @bio.command(name="clear", help="Clear your profile bio.", usage="bio clear")
    @commands.guild_only()
    async def bio_clear(self, ctx: commands.Context) -> None:
        store = load_json(BIOS_KEY, {})
        removed = store.get(str(ctx.guild.id), {}).pop(str(ctx.author.id), None)
        save_json(BIOS_KEY, store)
        if not removed:
            return await ctx.send(embed=error_embed("Nothing to clear", "You don't have a bio set."))
        await ctx.send(embed=fancy_embed("Bio cleared", "Your profile bio has been removed.", badge=E.TRASH, color=BRAND, author=ctx.author, footer="Ally Profiles • bio"))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Profile(bot))
