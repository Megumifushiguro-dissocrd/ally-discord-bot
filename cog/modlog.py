"""Moderation log, case archive, staff notes and deleted/edited message snipe."""

from __future__ import annotations

from collections import deque
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    BRAND,
    GOLD,
    VIOLET,
    bullet_list,
    error_embed,
    gradient_color,
    iso_now,
    make_embed,
    truncate,
)

MODLOG_KEY = "modlog"
CASES_KEY = "cases"
NOTES_KEY = "mod_notes"


# ---- shared case helpers (also used by other moderation cogs) ---------------
def _cases_for(guild_id: int) -> list[dict[str, Any]]:
    store = load_json(CASES_KEY, {})
    cases = store.get(str(guild_id), [])
    return cases if isinstance(cases, list) else []


def case_embed(case: dict[str, Any], guild: discord.Guild | None = None) -> discord.Embed:
    target_id = case.get("target_id")
    moderator_id = case.get("moderator_id")
    target_text = f"<@{target_id}>\n`{case.get('target_name', 'Unknown')}` ({target_id})" if target_id else str(case.get("target_name", "Unknown"))
    mod_text = f"<@{moderator_id}>\n`{case.get('moderator_name', 'Unknown')}`" if moderator_id else str(case.get("moderator_name", "Unknown"))
    fields = [
        (f"{E.MEMBER} Target", target_text, True),
        (f"{E.SHIELD} Moderator", mod_text, True),
        (f"{E.LIST} Reason", case.get("reason") or "No reason provided", False),
    ]
    if case.get("extra"):
        fields.append((f"{E.INFO} Details", str(case["extra"]), False))
    if case.get("time"):
        fields.append((f"{E.CLOCK} Logged", str(case["time"]).replace("T", " ")[:19] + " UTC", False))
    embed = make_embed(
        f"{E.CASE} Case #{case.get('id', '?')} • {str(case.get('action', 'action')).replace('_', ' ').title()}",
        color=gradient_color(case.get("action", "case")),
        thumbnail=case.get("target_avatar") or None,
        fields=fields,
        footer="Ally ModLog • case archive",
    )
    return embed


async def record_case(
    bot: commands.Bot,
    guild: discord.Guild,
    action: str,
    target: Any,
    moderator: Any,
    reason: str,
    *,
    extra: str = "",
) -> int | None:
    """Save a numbered moderation case and mirror it to the configured modlog channel."""
    if guild is None:
        return None
    store = load_json(CASES_KEY, {})
    key = str(guild.id)
    cases = store.setdefault(key, [])
    if not isinstance(cases, list):
        cases = []
        store[key] = cases
    case_id = max((int(c.get("id", 0)) for c in cases if isinstance(c, dict)), default=0) + 1
    case = {
        "id": case_id,
        "action": action,
        "target_id": getattr(target, "id", None),
        "target_name": str(target),
        "target_avatar": str(getattr(target, "display_avatar", "") or ""),
        "moderator_id": getattr(moderator, "id", None),
        "moderator_name": str(moderator),
        "reason": reason or "No reason provided",
        "extra": extra,
        "time": iso_now(),
    }
    cases.append(case)
    if len(cases) > 500:
        del cases[: len(cases) - 500]
    save_json(CASES_KEY, store)

    channel_id = load_json(MODLOG_KEY, {}).get(key)
    channel = guild.get_channel(int(channel_id)) if channel_id else None
    if isinstance(channel, discord.TextChannel):
        try:
            await channel.send(embed=case_embed(case, guild))
        except (discord.Forbidden, discord.HTTPException):
            pass
    return case_id


class ModLog(commands.Cog, name="ModLog"):
    """Audit log channel, numbered cases, staff notes and snipe."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.deleted: dict[int, deque[dict[str, Any]]] = {}
        self.edited: dict[int, deque[dict[str, Any]]] = {}

    # ---- listeners: snipe caches ------------------------------------------
    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        if message.guild is None or message.author.bot:
            return
        if not message.content and not message.attachments:
            return
        cache = self.deleted.setdefault(message.channel.id, deque(maxlen=15))
        cache.appendleft(
            {
                "author_id": message.author.id,
                "author": str(message.author),
                "avatar": str(message.author.display_avatar),
                "content": message.content or "",
                "attachments": [a.url for a in message.attachments][:5],
                "created": message.created_at,
            }
        )

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        if before.guild is None or before.author.bot:
            return
        if before.content == after.content:
            return
        cache = self.edited.setdefault(before.channel.id, deque(maxlen=15))
        cache.appendleft(
            {
                "author_id": before.author.id,
                "author": str(before.author),
                "avatar": str(before.author.display_avatar),
                "before": before.content or "",
                "after": after.content or "",
                "jump": after.jump_url,
            }
        )

    # ---- modlog configuration ---------------------------------------------
    def _channel_id(self, guild_id: int) -> int | None:
        value = load_json(MODLOG_KEY, {}).get(str(guild_id))
        try:
            return int(value) if value else None
        except (TypeError, ValueError):
            return None

    def _status_embed(self, ctx: commands.Context) -> discord.Embed:
        channel_id = self._channel_id(ctx.guild.id)
        channel = ctx.guild.get_channel(channel_id) if channel_id else None
        cases = _cases_for(ctx.guild.id)
        return make_embed(
            f"{E.CASE} ModLog settings",
            "Every moderation action is archived as a numbered case and mirrored here.",
            color=VIOLET,
            fields=[
                (f"{E.MEGAPHONE} Log channel", channel.mention if channel else "Not configured — use `modlog setup #channel`", False),
                (f"{E.CASE} Cases recorded", f"**{len(cases)}**", True),
                (f"{E.CLOCK} Latest case", f"#{cases[-1].get('id')} • {cases[-1].get('action', '')}" if cases else "None", True),
                ("Commands", "`modlog setup #channel`\n`modlog disable`\n`modlog status`\n`case <id>`\n`cases [member]`", False),
            ],
            footer="Ally ModLog",
        )

    @commands.group(name="modlog", help="Configure the moderation log channel.", invoke_without_command=True)
    @commands.guild_only()
    async def modlog(self, ctx: commands.Context) -> None:
        await ctx.send(embed=self._status_embed(ctx))

    @modlog.command(name="setup", help="Set the channel where moderation cases are logged.", usage="modlog setup <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def modlog_setup(self, ctx: commands.Context, channel: discord.TextChannel) -> None:
        store = load_json(MODLOG_KEY, {})
        store[str(ctx.guild.id)] = channel.id
        save_json(MODLOG_KEY, store)
        embed = make_embed(
            f"{E.CASE} ModLog enabled",
            f"Moderation cases will be logged in {channel.mention}.",
            color=BRAND,
            fields=[(f"{E.CASE} Archive", "Cases are also readable with `case <id>` and `cases`.", False)],
            footer="Ally ModLog",
        )
        try:
            await channel.send(embed=make_embed(f"{E.CASE} ModLog active", f"This channel now receives moderation logs for **{ctx.guild.name}**.", color=VIOLET, footer="Ally ModLog"))
        except (discord.Forbidden, discord.HTTPException):
            pass
        await ctx.send(embed=embed)

    @modlog.command(name="disable", help="Stop logging moderation cases.", usage="modlog disable")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def modlog_disable(self, ctx: commands.Context) -> None:
        store = load_json(MODLOG_KEY, {})
        existed = store.pop(str(ctx.guild.id), None)
        save_json(MODLOG_KEY, store)
        if not existed:
            return await ctx.send(embed=error_embed("Not configured", "No modlog channel is set."))
        await ctx.send(embed=make_embed(f"{E.CASE} ModLog disabled", "New moderation cases will still be archived, but no log channel is set.", color=BRAND, footer="Ally ModLog"))

    @modlog.command(name="status", help="Show the current modlog configuration.", usage="modlog status")
    @commands.guild_only()
    async def modlog_status(self, ctx: commands.Context) -> None:
        await ctx.send(embed=self._status_embed(ctx))

    # ---- cases ------------------------------------------------------------
    @commands.command(name="case", help="Show one moderation case by number.", usage="case <number>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def case(self, ctx: commands.Context, case_id: int) -> None:
        cases = _cases_for(ctx.guild.id)
        match = next((c for c in cases if int(c.get("id", -1)) == case_id), None)
        if match is None:
            return await ctx.send(embed=error_embed("Case not found", f"There is no case **#{case_id}** in this server."))
        await ctx.send(embed=case_embed(match, ctx.guild))

    @commands.command(name="cases", help="List recent moderation cases (optionally for one member).", usage="cases [member]")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def cases(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        cases = _cases_for(ctx.guild.id)
        if member is not None:
            cases = [c for c in cases if c.get("target_id") == member.id]
        if not cases:
            return await ctx.send(embed=make_embed(f"{E.CASE} Cases", "No moderation cases found.", color=BRAND, author=ctx.author, footer="Ally ModLog"))
        recent = list(reversed(cases[-15:]))
        lines = [
            f"{E.CASE} **#{c.get('id')}** • `{str(c.get('action', 'action')).replace('_', ' ')}` • **{c.get('target_name', '?')}** — {truncate(c.get('reason', ''), 70)}"
            for c in recent
        ]
        embed = make_embed(
            f"{E.CASE} Cases" + (f" — {member}" if member else f" ({len(cases)})"),
            "\n".join(lines),
            color=BRAND,
            author=ctx.author,
            thumbnail=member.display_avatar if member else None,
            footer="Ally ModLog • case <number> for details",
        )
        await ctx.send(embed=embed)

    # ---- staff notes ------------------------------------------------------
    @commands.group(name="note", help="Private staff notes about members.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def note(self, ctx: commands.Context) -> None:
        embed = make_embed(
            f"{E.NOTE} Staff notes",
            "Keep private notes about members for your staff team.",
            color=GOLD,
            fields=[("Commands", "`note add <member> <text>`\n`note list <member>`\n`note clear <member>`", False)],
            footer="Ally ModLog • staff notes",
        )
        await ctx.send(embed=embed)

    @note.command(name="add", help="Add a private note to a member.", usage="note add <member> <text>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def note_add(self, ctx: commands.Context, member: discord.Member, *, text: str) -> None:
        store = load_json(NOTES_KEY, {})
        guild_notes = store.setdefault(str(ctx.guild.id), {})
        notes = guild_notes.setdefault(str(member.id), [])
        notes.append({"text": text[:500], "author": str(ctx.author), "author_id": ctx.author.id, "time": iso_now()})
        save_json(NOTES_KEY, store)
        await ctx.send(
            embed=make_embed(
                f"{E.NOTE} Note added",
                f"Added staff note **#{len(notes)}** for **{member}**.",
                color=GOLD,
                author=ctx.author,
                thumbnail=member.display_avatar,
                fields=[(f"{E.LIST} Note", text[:1024], False)],
                footer="Ally ModLog • staff notes",
            )
        )

    @note.command(name="list", help="List staff notes for a member.", usage="note list <member>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def note_list(self, ctx: commands.Context, member: discord.Member) -> None:
        notes = load_json(NOTES_KEY, {}).get(str(ctx.guild.id), {}).get(str(member.id), [])
        if not notes:
            return await ctx.send(embed=make_embed(f"{E.NOTE} Staff notes", f"No notes for **{member}**.", color=BRAND, author=ctx.author, footer="Ally ModLog"))
        fields = []
        for i, item in enumerate(notes[:12], start=1):
            when = str(item.get("time", ""))[:10]
            fields.append((f"{E.NOTE} Note #{i} • {when}", f"{item.get('text', '')}\n— *{item.get('author', 'Unknown')}*", False))
        if len(notes) > 12:
            fields.append(("…", f"and **{len(notes) - 12}** more notes.", False))
        await ctx.send(
            embed=make_embed(
                f"{E.NOTE} Staff notes — {member}",
                f"**{len(notes)}** private note(s).",
                color=GOLD,
                author=ctx.author,
                thumbnail=member.display_avatar,
                fields=fields,
                footer="Ally ModLog • staff notes",
            )
        )

    @note.command(name="clear", help="Clear all staff notes for a member.", usage="note clear <member>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def note_clear(self, ctx: commands.Context, member: discord.Member) -> None:
        store = load_json(NOTES_KEY, {})
        guild_notes = store.setdefault(str(ctx.guild.id), {})
        removed = guild_notes.pop(str(member.id), [])
        save_json(NOTES_KEY, store)
        if not removed:
            return await ctx.send(embed=error_embed("Nothing to clear", f"**{member}** has no staff notes."))
        await ctx.send(embed=make_embed(f"{E.TRASH} Notes cleared", f"Removed **{len(removed)}** note(s) for **{member}**.", color=BRAND, author=ctx.author, thumbnail=member.display_avatar, footer="Ally ModLog"))

    # ---- snipe ------------------------------------------------------------
    @commands.command(name="snipe", help="Show the most recently deleted message in this channel.", usage="snipe [position]")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def snipe(self, ctx: commands.Context, position: int = 1) -> None:
        cache = self.deleted.get(ctx.channel.id) or deque()
        if not cache:
            return await ctx.send(embed=make_embed(f"{E.GHOST} Snipe", "Nothing to snipe — no deleted messages cached here.", color=BRAND, footer="Ally ModLog"))
        items = list(cache)
        if not 1 <= position <= len(items):
            return await ctx.send(embed=error_embed("Invalid position", f"Choose a position between **1** and **{len(items)}**."))
        snap = items[position - 1]
        embed = make_embed(
            f"{E.GHOST} Deleted message #{position}",
            snap["content"] or "*No text content*",
            color=BRAND,
            author=snap["author"],
            author_icon=snap["avatar"],
            fields=[
                (f"{E.MEMBER} Author", f"<@{snap['author_id']}>\n`{snap['author']}`", True),
                (f"{E.CLOCK} Sent", discord.utils.format_dt(snap["created"], "R") if snap.get("created") else "Unknown", True),
                (f"{E.LINK} Attachments", "\n".join(snap["attachments"]) or "None", False),
            ],
            footer="Ally ModLog • snipe",
        )
        await ctx.send(embed=embed)

    @commands.command(name="editsnipe", help="Show the most recently edited message in this channel.", usage="editsnipe [position]")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def editsnipe(self, ctx: commands.Context, position: int = 1) -> None:
        cache = self.edited.get(ctx.channel.id) or deque()
        if not cache:
            return await ctx.send(embed=make_embed(f"{E.PEN} Edit snipe", "Nothing to show — no edited messages cached here.", color=BRAND, footer="Ally ModLog"))
        items = list(cache)
        if not 1 <= position <= len(items):
            return await ctx.send(embed=error_embed("Invalid position", f"Choose a position between **1** and **{len(items)}**."))
        snap = items[position - 1]
        embed = make_embed(
            f"{E.PEN} Edited message #{position}",
            color=VIOLET,
            author=snap["author"],
            author_icon=snap["avatar"],
            fields=[
                (f"{E.CROSS} Before", snap["before"] or "*empty*", False),
                (f"{E.TICK} After", snap["after"] or "*empty*", False),
                (f"{E.LINK} Jump", f"[Open message]({snap['jump']})", False),
            ],
            footer="Ally ModLog • editsnipe",
        )
        await ctx.send(embed=embed)

    @commands.command(name="clearsnipe", help="Clear the snipe cache for this channel.", usage="clearsnipe")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def clearsnipe(self, ctx: commands.Context) -> None:
        self.deleted.pop(ctx.channel.id, None)
        self.edited.pop(ctx.channel.id, None)
        await ctx.send(embed=make_embed(f"{E.PURGE} Snipe cache cleared", f"Removed cached deleted/edited messages for {ctx.channel.mention}.", color=BRAND, footer="Ally ModLog"))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ModLog(bot))
