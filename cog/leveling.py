"""Leveling system: XP per message, rank cards, leaderboards, level roles and admin XP tools."""

from __future__ import annotations

import random
import time

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    AMBER,
    BRAND,
    CYAN,
    EMERALD,
    GOLD,
    OCEAN,
    VIOLET,
    error_embed,
    fancy_embed,
    gradient_color,
    humanize_number,
    make_embed,
    progress_bar,
    truncate,
)

LEVELS_KEY = "levels"
LEVEL_ROLES_KEY = "level_roles"
LEVEL_SETTINGS_KEY = "level_settings"
XP_COOLDOWN = 45  # seconds between XP awards per user
XP_MIN, XP_MAX = 15, 25


def xp_needed(level: int) -> int:
    """XP required to advance from `level` to `level + 1`."""
    return 5 * level * level + 50 * level + 100


def level_progress(total_xp: int) -> tuple[int, int, int]:
    """Return (level, xp_into_level, xp_needed_for_next)."""
    total_xp = max(0, int(total_xp))
    level = 0
    remaining = total_xp
    while level < 500 and remaining >= xp_needed(level):
        remaining -= xp_needed(level)
        level += 1
    return level, remaining, xp_needed(level)


def get_user_level(guild_id: int, user_id: int) -> dict:
    """Read-only summary of a member's level for profile cards."""
    data = load_json(LEVELS_KEY, {})
    record = data.get(str(guild_id), {}).get(str(user_id), {})
    total = int(record.get("xp", 0)) if isinstance(record, dict) else 0
    level, into, needed = level_progress(total)
    return {
        "xp": total,
        "level": level,
        "into": into,
        "needed": needed,
        "messages": int(record.get("messages", 0)) if isinstance(record, dict) else 0,
    }


class Leveling(commands.Cog, name="Leveling"):
    """Reward active members with XP, levels and role rewards."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ---- storage helpers ---------------------------------------------------
    def _levels(self) -> dict:
        data = load_json(LEVELS_KEY, {})
        return data if isinstance(data, dict) else {}

    def _save_levels(self, data: dict) -> None:
        save_json(LEVELS_KEY, data)

    def _roles_config(self, guild_id: int) -> dict:
        data = load_json(LEVEL_ROLES_KEY, {})
        config = data.get(str(guild_id), {})
        return config if isinstance(config, dict) else {}

    def _save_roles_config(self, guild_id: int, config: dict) -> None:
        data = load_json(LEVEL_ROLES_KEY, {})
        data[str(guild_id)] = config
        save_json(LEVEL_ROLES_KEY, data)

    def _settings(self, guild_id: int) -> dict:
        data = load_json(LEVEL_SETTINGS_KEY, {})
        settings = data.get(str(guild_id), {})
        return settings if isinstance(settings, dict) else {}

    # ---- listeners ---------------------------------------------------------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        if len((message.content or "").strip()) < 2:
            return
        guild_id, user_id = message.guild.id, message.author.id
        data = self._levels()
        guild_data = data.setdefault(str(guild_id), {})
        record = guild_data.setdefault(str(user_id), {"xp": 0, "messages": 0, "last": 0})
        now = time.time()
        if now - float(record.get("last", 0)) < XP_COOLDOWN:
            return
        before_level, _, _ = level_progress(int(record.get("xp", 0)))
        gained = random.randint(XP_MIN, XP_MAX)
        record["xp"] = int(record.get("xp", 0)) + gained
        record["messages"] = int(record.get("messages", 0)) + 1
        record["last"] = now
        self._save_levels(data)
        after_level, into, needed = level_progress(record["xp"])
        if after_level <= before_level:
            return
        await self._handle_level_up(message.guild, message.author, message.channel, after_level, into, needed)

    async def _handle_level_up(self, guild: discord.Guild, member: discord.Member, channel: discord.abc.Messageable, level: int, into: int, needed: int) -> None:
        role_config = self._roles_config(guild.id)
        role_id = role_config.get(str(level))
        reward_text = "No level role configured for this level."
        if role_id:
            role = guild.get_role(int(role_id))
            if role is not None:
                if guild.me.top_role > role and not role.managed:
                    try:
                        await member.add_roles(role, reason=f"Level {level} reward")
                        reward_text = f"You earned the {role.mention} role!"
                    except discord.Forbidden:
                        reward_text = "I couldn't assign the level role (missing permission)."
                else:
                    reward_text = "The level role is above my highest role."
        settings = self._settings(guild.id)
        target_channel: discord.abc.Messageable = channel
        configured = guild.get_channel(int(settings.get("channel_id", 0))) if settings.get("channel_id") else None
        if isinstance(configured, discord.TextChannel):
            target_channel = configured
        embed = fancy_embed(
            f"{E.PARTY} Level up! You reached level {level}",
            f"{member.mention} just leveled up! {reward_text}",
            badge=E.LEVEL,
            color=gradient_color(f"{member.id}:{level}"),
            author=member,
            target=member,
            fields=[
                (f"{E.LEVEL} Level", f"`{level}`", True),
                (f"{E.XP} Progress", f"{progress_bar(into, needed, 12)}\n`{into:,}/{needed:,}` XP", True),
                (f"{E.TARGET} Next level", f"`{humanize_number(needed - into)}` XP to go", True),
            ],
            footer="Ally Leveling • keep chatting to climb",
        )
        try:
            await target_channel.send(embed=embed)
        except (discord.Forbidden, discord.HTTPException):
            pass

    # ---- member commands ---------------------------------------------------
    @commands.command(name="rank", aliases=["level"], help="Show your or another member's level card.", usage="rank [member]")
    @commands.guild_only()
    async def rank(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        info = get_user_level(ctx.guild.id, member.id)
        guild_data = self._levels().get(str(ctx.guild.id), {})
        ordered = sorted(guild_data.items(), key=lambda item: int(item[1].get("xp", 0)) if isinstance(item[1], dict) else 0, reverse=True)
        position = next((i + 1 for i, (uid, _) in enumerate(ordered) if uid == str(member.id)), None)
        await ctx.send(
            embed=fancy_embed(
                f"{E.LEVEL} {member.display_name}'s rank",
                f"**Level {info['level']}** • `{info['xp']:,}` total XP • `{info['messages']:,}` messages",
                badge=E.LEVEL,
                color=gradient_color(member.id),
                author=ctx.author,
                thumbnail=member.display_avatar,
                fields=[
                    (f"{E.CHART} Server rank", f"**#{position or '?'}** of `{max(1, len(ordered))}`", True),
                    (f"{E.XP} Level progress", progress_bar(info["into"], info["needed"], 14), False),
                    (f"{E.TARGET} Next level", f"`{max(0, info['needed'] - info['into']):,}` XP remaining", True),
                ],
                footer=f"Ally Leveling • {ctx.bot.prefix}leaderboard",
            )
        )

    @commands.command(name="leaderboard", aliases=["top", "lb"], help="Show the server's XP leaderboard.", usage="leaderboard [page]")
    @commands.guild_only()
    async def leaderboard(self, ctx: commands.Context, page: int = 1) -> None:
        guild_data = self._levels().get(str(ctx.guild.id), {})
        entries = [(uid, rec) for uid, rec in guild_data.items() if isinstance(rec, dict)]
        entries.sort(key=lambda item: int(item[1].get("xp", 0)), reverse=True)
        if not entries:
            return await ctx.send(embed=fancy_embed("Leaderboard", "Nobody has earned XP yet. Start chatting!", badge=E.TROPHY, color=BRAND, author=ctx.author, footer="Ally Leveling"))
        per_page = 10
        pages = max(1, (len(entries) + per_page - 1) // per_page)
        page = max(1, min(page, pages))
        chunk = entries[(page - 1) * per_page : page * per_page]
        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for index, (uid, rec) in enumerate(chunk, start=(page - 1) * per_page + 1):
            level, _, _ = level_progress(int(rec.get("xp", 0)))
            badge = medals[index - 1] if index <= 3 else f"`#{index}`"
            lines.append(f"{badge} <@{uid}> — **Lv {level}** • `{int(rec.get('xp', 0)):,}` XP • `{int(rec.get('messages', 0)):,}` msgs")
        await ctx.send(
            embed=fancy_embed(
                f"{E.TROPHY} XP Leaderboard — page {page}/{pages}",
                "\n".join(lines),
                badge=E.TROPHY,
                color=GOLD if page == 1 else VIOLET,
                author=ctx.author,
                footer="Ally Leveling • leaderboard [page]",
            )
        )

    # ---- admin XP tools ----------------------------------------------------
    @commands.group(name="xp", help="Manage member XP (staff).", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def xp(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=fancy_embed(
                f"{E.XP} XP management",
                "Adjust member XP or levels.",
                badge=E.XP,
                color=BRAND,
                author=ctx.author,
                fields=[("Commands", "`xp add <member> <amount>`\n`xp remove <member> <amount>`\n`xp set <member> <amount>`\n`xp reset <member>`", False)],
                footer="Ally Leveling • staff",
            )
        )

    def _record(self, data: dict, guild_id: int, user_id: int) -> dict:
        guild_data = data.setdefault(str(guild_id), {})
        return guild_data.setdefault(str(user_id), {"xp": 0, "messages": 0, "last": 0})

    @xp.command(name="add", help="Add XP to a member.", usage="xp add <member> <amount>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def xp_add(self, ctx: commands.Context, member: discord.Member, amount: int) -> None:
        if not 0 < amount <= 1_000_000:
            return await ctx.send(embed=error_embed("Invalid amount", "Amount must be between **1** and **1,000,000**."))
        data = self._levels()
        record = self._record(data, ctx.guild.id, member.id)
        record["xp"] = int(record.get("xp", 0)) + amount
        self._save_levels(data)
        info = get_user_level(ctx.guild.id, member.id)
        await ctx.send(embed=fancy_embed("XP added", f"Added **{amount:,}** XP to **{member}**.", badge=E.PLUS, color=EMERALD, author=ctx.author, target=member, fields=[(f"{E.LEVEL} Level", f"`{info['level']}`", True), (f"{E.XP} Total XP", f"`{info['xp']:,}`", True)], footer="Ally Leveling • xp add"))

    @xp.command(name="remove", help="Remove XP from a member.", usage="xp remove <member> <amount>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def xp_remove(self, ctx: commands.Context, member: discord.Member, amount: int) -> None:
        if not 0 < amount <= 1_000_000:
            return await ctx.send(embed=error_embed("Invalid amount", "Amount must be between **1** and **1,000,000**."))
        data = self._levels()
        record = self._record(data, ctx.guild.id, member.id)
        record["xp"] = max(0, int(record.get("xp", 0)) - amount)
        self._save_levels(data)
        info = get_user_level(ctx.guild.id, member.id)
        await ctx.send(embed=fancy_embed("XP removed", f"Removed **{amount:,}** XP from **{member}**.", badge=E.MINUS, color=AMBER, author=ctx.author, target=member, fields=[(f"{E.LEVEL} Level", f"`{info['level']}`", True), (f"{E.XP} Total XP", f"`{info['xp']:,}`", True)], footer="Ally Leveling • xp remove"))

    @xp.command(name="set", help="Set a member's total XP.", usage="xp set <member> <amount>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def xp_set(self, ctx: commands.Context, member: discord.Member, amount: int) -> None:
        if not 0 <= amount <= 100_000_000:
            return await ctx.send(embed=error_embed("Invalid amount", "Amount must be between **0** and **100,000,000**."))
        data = self._levels()
        record = self._record(data, ctx.guild.id, member.id)
        record["xp"] = amount
        self._save_levels(data)
        info = get_user_level(ctx.guild.id, member.id)
        await ctx.send(embed=fancy_embed("XP updated", f"Set **{member}**'s XP to **{amount:,}**.", badge=E.GEAR, color=CYAN, author=ctx.author, target=member, fields=[(f"{E.LEVEL} Level", f"`{info['level']}`", True), (f"{E.XP} Total XP", f"`{info['xp']:,}`", True)], footer="Ally Leveling • xp set"))

    @xp.command(name="reset", help="Reset a member's XP and message count.", usage="xp reset <member>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def xp_reset(self, ctx: commands.Context, member: discord.Member) -> None:
        data = self._levels()
        removed = data.get(str(ctx.guild.id), {}).pop(str(member.id), None)
        self._save_levels(data)
        if removed is None:
            return await ctx.send(embed=error_embed("No data", f"**{member}** has no XP record."))
        await ctx.send(embed=fancy_embed("XP reset", f"Reset **{member}**'s XP and message count.", badge=E.TRASH, color=VIOLET, author=ctx.author, target=member, footer="Ally Leveling • xp reset"))

    # ---- level roles -------------------------------------------------------
    @commands.group(name="levelrole", help="Configure role rewards for reaching levels.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def levelrole(self, ctx: commands.Context) -> None:
        config = self._roles_config(ctx.guild.id)
        lines = []
        for level, role_id in sorted(config.items(), key=lambda item: int(item[0])):
            role = ctx.guild.get_role(int(role_id))
            lines.append(f"{E.LEVEL} Level **{level}** → {role.mention if role else f'`deleted role {role_id}`'}")
        await ctx.send(
            embed=fancy_embed(
                f"{E.ROLE} Level roles ({len(config)})",
                "\n".join(lines) or "No level roles configured. Use `levelrole add <level> <role>`.",
                badge=E.ROLE,
                color=VIOLET,
                author=ctx.author,
                footer="Ally Leveling • levelrole",
            )
        )

    @levelrole.command(name="add", help="Give a role when a member reaches a level.", usage="levelrole add <level> <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def levelrole_add(self, ctx: commands.Context, level: int, role: discord.Role) -> None:
        if not 1 <= level <= 500:
            return await ctx.send(embed=error_embed("Invalid level", "Level must be between **1** and **500**."))
        if role.is_default() or role.managed:
            return await ctx.send(embed=error_embed("Invalid role", "That role can't be assigned manually."))
        if role >= ctx.guild.me.top_role:
            return await ctx.send(embed=error_embed("Role too high", f"My highest role is not above **{role.name}**."))
        config = self._roles_config(ctx.guild.id)
        config[str(level)] = role.id
        self._save_roles_config(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Level role added", f"Members reaching **Level {level}** will receive {role.mention}.", badge=E.ROLE, color=EMERALD, author=ctx.author, fields=[(f"{E.LEVEL} Level", f"`{level}`", True), (f"{E.TAG} Role", role.mention, True)], footer="Ally Leveling • levelrole add"))

    @levelrole.command(name="remove", help="Remove a level role reward.", usage="levelrole remove <level>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def levelrole_remove(self, ctx: commands.Context, level: int) -> None:
        config = self._roles_config(ctx.guild.id)
        removed = config.pop(str(level), None)
        if removed is None:
            return await ctx.send(embed=error_embed("Not configured", f"No reward is set for level **{level}**."))
        self._save_roles_config(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Level role removed", f"Level **{level}** no longer grants a role.", badge=E.TRASH, color=AMBER, author=ctx.author, footer="Ally Leveling • levelrole remove"))

    @levelrole.command(name="list", help="List all configured level roles.", usage="levelrole list")
    @commands.guild_only()
    async def levelrole_list(self, ctx: commands.Context) -> None:
        config = self._roles_config(ctx.guild.id)
        lines = []
        for level, role_id in sorted(config.items(), key=lambda item: int(item[0])):
            role = ctx.guild.get_role(int(role_id))
            lines.append(f"{E.LEVEL} Level **{level}** → {role.mention if role else f'`deleted role {role_id}`'}")
        await ctx.send(embed=fancy_embed("Level role rewards", "\n".join(lines) or "No level roles configured yet.", badge=E.ROLE, color=GOLD, author=ctx.author, footer="Ally Leveling • levelrole list"))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Leveling(bot))
