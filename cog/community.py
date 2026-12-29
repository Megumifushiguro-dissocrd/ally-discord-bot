"""Community systems: suggestions, personal to-dos, birthdays and a counting game."""

from __future__ import annotations

import asyncio
import re
from datetime import date, datetime, timedelta, timezone

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    AMBER,
    AURORA,
    BRAND,
    CYAN,
    EMERALD,
    GOLD,
    NEON_PINK,
    OCEAN,
    ROSE,
    VIOLET,
    error_embed,
    fancy_embed,
    gradient_color,
    iso_now,
    make_embed,
    truncate,
)

SUGGESTIONS_KEY = "suggestions"
TODOS_KEY = "todos"
BIRTHDAYS_KEY = "birthdays"
COUNTING_KEY = "counting"

SUGGEST_STATUS = {
    "open": ("Open", E.CHAT, CYAN),
    "accepted": ("Accepted", E.TICK, EMERALD),
    "denied": ("Denied", E.CROSS, ROSE),
    "implemented": ("Implemented", E.SPARKLE, GOLD),
}


def _suggestion_embed(item: dict) -> discord.Embed:
    label, icon, color = SUGGEST_STATUS.get(item.get("status", "open"), SUGGEST_STATUS["open"])
    fields = [
        (f"{E.MEMBER} Suggested by", f"<@{item.get('author_id')}>", True),
        (f"{E.CLOCK} Created", str(item.get("created", ""))[:19].replace("T", " "), True),
        (f"{E.CHART} Status", f"{icon} **{label}**", True),
    ]
    if item.get("note"):
        fields.append((f"{E.CLIPBOARD} Staff note", truncate(item["note"], 1024), False))
    return fancy_embed(
        f"{E.SUGGESTION} Suggestion #{item.get('id')} — {label}",
        truncate(item.get("text", ""), 3500),
        badge=icon,
        color=color,
        fields=fields,
        footer=f"Ally Community • react {E.THUMBS_UP} or {E.THUMBS_DOWN} to vote",
    )


class Community(commands.Cog, name="Community"):
    """Suggestions, to-do lists, birthdays and the counting game."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self._birthday_task: asyncio.Task | None = None

    async def cog_load(self) -> None:
        self._birthday_task = asyncio.create_task(self._birthday_loop())

    async def cog_unload(self) -> None:
        if self._birthday_task is not None:
            self._birthday_task.cancel()

    # =====================================================================
    # Suggestions
    # =====================================================================
    def _suggest_store(self) -> dict:
        data = load_json(SUGGESTIONS_KEY, {})
        return data if isinstance(data, dict) else {}

    @commands.command(name="suggestchannel", help="Set the channel where suggestions are posted.", usage="suggestchannel <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def suggestchannel(self, ctx: commands.Context, channel: discord.TextChannel | None = None) -> None:
        store = self._suggest_store()
        key = str(ctx.guild.id)
        entry = store.setdefault(key, {"channel_id": 0, "next_id": 1, "items": {}})
        if channel is None:
            current = ctx.guild.get_channel(int(entry.get("channel_id", 0)))
            return await ctx.send(
                embed=fancy_embed(
                    f"{E.SUGGESTION} Suggestions settings",
                    f"Suggestions channel: {current.mention if current else 'Not set'}\n"
                    f"Total suggestions: **{len(entry.get('items', {}))}**",
                    badge=E.SUGGESTION,
                    color=VIOLET,
                    author=ctx.author,
                    footer="Ally Community • suggestions",
                )
            )
        entry["channel_id"] = channel.id
        save_json(SUGGESTIONS_KEY, store)
        await ctx.send(
            embed=fancy_embed(
                "Suggestions channel set",
                f"New suggestions will be posted in {channel.mention}.",
                badge=E.SUGGESTION,
                color=EMERALD,
                author=ctx.author,
                footer="Ally Community • suggestions",
            )
        )

    @commands.command(name="suggest", help="Submit a suggestion to the suggestions channel.", usage="suggest <text>")
    @commands.guild_only()
    async def suggest(self, ctx: commands.Context, *, text: str) -> None:
        text = text.strip()
        if len(text) < 4:
            return await ctx.send(embed=error_embed("Too short", "Give a little more detail in your suggestion."))
        store = self._suggest_store()
        entry = store.setdefault(str(ctx.guild.id), {"channel_id": 0, "next_id": 1, "items": {}})
        channel = ctx.guild.get_channel(int(entry.get("channel_id", 0)))
        if not isinstance(channel, discord.TextChannel):
            return await ctx.send(embed=error_embed("Suggestions not set up", "Staff need to run `suggestchannel #channel` first."))
        number = int(entry.get("next_id", 1))
        item = {
            "id": number,
            "author_id": ctx.author.id,
            "author_name": str(ctx.author),
            "text": text[:1800],
            "status": "open",
            "note": "",
            "created": iso_now(),
            "channel_id": channel.id,
            "message_id": 0,
        }
        try:
            message = await channel.send(embed=_suggestion_embed(item))
            await message.add_reaction(E.THUMBS_UP)
            await message.add_reaction(E.THUMBS_DOWN)
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't post in {channel.mention}."))
        item["message_id"] = message.id
        entry.setdefault("items", {})[str(number)] = item
        entry["next_id"] = number + 1
        store[str(ctx.guild.id)] = entry
        save_json(SUGGESTIONS_KEY, store)
        await ctx.send(
            embed=fancy_embed(
                f"{E.SUGGESTION} Suggestion #{number} submitted",
                f"Your suggestion was posted in {channel.mention}.\n[Jump to suggestion]({message.jump_url})",
                badge=E.SUGGESTION,
                color=CYAN,
                author=ctx.author,
                footer="Ally Community • suggestions",
            )
        )

    @commands.command(name="suggestions", help="List suggestions, optionally filtered by status.", usage="suggestions [open|accepted|denied|implemented]")
    @commands.guild_only()
    async def suggestions(self, ctx: commands.Context, status: str = "all") -> None:
        entry = self._suggest_store().get(str(ctx.guild.id), {})
        items = list((entry.get("items") or {}).values())
        status = status.lower()
        if status != "all":
            if status not in SUGGEST_STATUS:
                return await ctx.send(embed=error_embed("Invalid status", "Use `open`, `accepted`, `denied`, `implemented` or `all`."))
            items = [item for item in items if item.get("status") == status]
        items.sort(key=lambda item: int(item.get("id", 0)), reverse=True)
        if not items:
            return await ctx.send(embed=fancy_embed("Suggestions", "No suggestions found for that filter.", badge=E.SUGGESTION, color=BRAND, author=ctx.author, footer="Ally Community • suggestions"))
        lines = []
        for item in items[:20]:
            label, icon, _ = SUGGEST_STATUS.get(item.get("status", "open"), SUGGEST_STATUS["open"])
            lines.append(f"{icon} **#{item.get('id')}** [{label}] — {truncate(item.get('text', ''), 80)}")
        await ctx.send(
            embed=fancy_embed(
                f"{E.SUGGESTION} Suggestions ({len(items)})",
                truncate("\n".join(lines), 4000),
                badge=E.SUGGESTION,
                color=VIOLET,
                author=ctx.author,
                footer="Ally Community • suggestresolve <id>",
            )
        )

    @commands.command(name="suggestresolve", help="Update a suggestion's status and optional note.", usage="suggestresolve <id> <status> [note]")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def suggestresolve(self, ctx: commands.Context, number: int, status: str, *, note: str = "") -> None:
        status = status.lower()
        if status not in SUGGEST_STATUS:
            return await ctx.send(embed=error_embed("Invalid status", "Use `open`, `accepted`, `denied` or `implemented`."))
        store = self._suggest_store()
        entry = store.get(str(ctx.guild.id), {})
        item = (entry.get("items") or {}).get(str(number))
        if item is None:
            return await ctx.send(embed=error_embed("Suggestion not found", f"No suggestion **#{number}** exists."))
        item["status"] = status
        if note:
            item["note"] = note[:500]
        item["resolved_by"] = ctx.author.id
        save_json(SUGGESTIONS_KEY, store)
        label, icon, color = SUGGEST_STATUS[status]
        channel = ctx.guild.get_channel(int(item.get("channel_id", 0)))
        if isinstance(channel, discord.TextChannel) and item.get("message_id"):
            try:
                message = await channel.fetch_message(int(item["message_id"]))
                await message.edit(embed=_suggestion_embed(item))
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
        await ctx.send(
            embed=fancy_embed(
                f"{icon} Suggestion #{number} marked {label}",
                f"{truncate(item.get('text', ''), 500)}" + (f"\n\n**Note:** {truncate(note, 400)}" if note else ""),
                badge=icon,
                color=color,
                author=ctx.author,
                footer="Ally Community • resolved",
            )
        )

    # =====================================================================
    # To-do lists
    # =====================================================================
    def _todo_store(self) -> dict:
        data = load_json(TODOS_KEY, {})
        return data if isinstance(data, dict) else {}

    def _user_todos(self, store: dict, guild_id: int, user_id: int) -> list[dict]:
        todos = store.get(str(guild_id), {}).get(str(user_id), [])
        return todos if isinstance(todos, list) else []

    def _save_todos(self, store: dict, guild_id: int, user_id: int, todos: list[dict]) -> None:
        guild_data = store.setdefault(str(guild_id), {})
        guild_data[str(user_id)] = todos
        save_json(TODOS_KEY, store)

    @commands.group(name="todo", aliases=["todos"], help="Keep a personal to-do list in this server.", invoke_without_command=True)
    @commands.guild_only()
    async def todo(self, ctx: commands.Context) -> None:
        todos = self._user_todos(self._todo_store(), ctx.guild.id, ctx.author.id)
        open_items = [t for t in todos if not t.get("done")]
        done_items = [t for t in todos if t.get("done")]
        lines = [f"{E.CHECK if t.get('done') else E.BULLET} `#{t['id']}` {t['text']}" for t in todos[:20]]
        await ctx.send(
            embed=fancy_embed(
                f"{E.CLIPBOARD} Your to-do list",
                truncate("\n".join(lines) or "Your list is empty. Add something with `todo add <text>`.", 4000),
                badge=E.CLIPBOARD,
                color=BRAND,
                author=ctx.author,
                fields=[
                    (f"{E.HOURGLASS} Open", f"`{len(open_items)}`", True),
                    (f"{E.TICK} Done", f"`{len(done_items)}`", True),
                    ("Commands", "`todo add <text>` • `todo list` • `todo done <id>`\n`todo remove <id>` • `todo clear`", False),
                ],
                footer="Ally Community • todo",
            )
        )

    @todo.command(name="add", help="Add a task to your to-do list.", usage="todo add <text>")
    @commands.guild_only()
    async def todo_add(self, ctx: commands.Context, *, text: str) -> None:
        store = self._todo_store()
        todos = self._user_todos(store, ctx.guild.id, ctx.author.id)
        if len(todos) >= 25:
            return await ctx.send(embed=error_embed("List full", "You can keep up to **25** to-dos. Remove some first."))
        next_id = max((int(t.get("id", 0)) for t in todos), default=0) + 1
        todos.append({"id": next_id, "text": text.strip()[:300], "done": False, "created": iso_now()})
        self._save_todos(store, ctx.guild.id, ctx.author.id, todos)
        await ctx.send(
            embed=fancy_embed(
                "To-do added",
                f"`#{next_id}` {truncate(text.strip(), 300)}",
                badge=E.PLUS,
                color=EMERALD,
                author=ctx.author,
                fields=[(f"{E.CLIPBOARD} Total", f"`{len(todos)}` task(s)", True)],
                footer="Ally Community • todo add",
            )
        )

    @todo.command(name="list", help="List your to-dos with their IDs.", usage="todo list")
    @commands.guild_only()
    async def todo_list(self, ctx: commands.Context) -> None:
        todos = self._user_todos(self._todo_store(), ctx.guild.id, ctx.author.id)
        lines = [f"{E.CHECK if t.get('done') else E.BULLET} `#{t['id']}` {t['text']}" for t in todos]
        await ctx.send(
            embed=fancy_embed(
                f"{E.CLIPBOARD} To-dos ({len(todos)})",
                truncate("\n".join(lines) or "Nothing here yet. Use `todo add <text>`.", 4000),
                badge=E.CLIPBOARD,
                color=CYAN,
                author=ctx.author,
                footer="Ally Community • todo list",
            )
        )

    @todo.command(name="done", help="Mark a to-do as done (or undo it).", usage="todo done <id>")
    @commands.guild_only()
    async def todo_done(self, ctx: commands.Context, todo_id: int) -> None:
        store = self._todo_store()
        todos = self._user_todos(store, ctx.guild.id, ctx.author.id)
        item = next((t for t in todos if int(t.get("id", 0)) == todo_id), None)
        if item is None:
            return await ctx.send(embed=error_embed("Not found", f"You don't have a to-do with ID `#{todo_id}`."))
        item["done"] = not item.get("done", False)
        self._save_todos(store, ctx.guild.id, ctx.author.id, todos)
        state = "completed" if item["done"] else "reopened"
        await ctx.send(
            embed=fancy_embed(
                f"To-do {state}",
                f"{E.CHECK if item['done'] else E.REFRESH} `#{todo_id}` {item['text']}",
                badge=E.CHECK if item["done"] else E.REFRESH,
                color=EMERALD if item["done"] else AMBER,
                author=ctx.author,
                footer="Ally Community • todo done",
            )
        )

    @todo.command(name="remove", help="Remove a to-do by ID.", usage="todo remove <id>")
    @commands.guild_only()
    async def todo_remove(self, ctx: commands.Context, todo_id: int) -> None:
        store = self._todo_store()
        todos = self._user_todos(store, ctx.guild.id, ctx.author.id)
        item = next((t for t in todos if int(t.get("id", 0)) == todo_id), None)
        if item is None:
            return await ctx.send(embed=error_embed("Not found", f"You don't have a to-do with ID `#{todo_id}`."))
        todos.remove(item)
        self._save_todos(store, ctx.guild.id, ctx.author.id, todos)
        await ctx.send(embed=fancy_embed("To-do removed", f"Removed `#{todo_id}` {item['text']}", badge=E.TRASH, color=ROSE, author=ctx.author, footer="Ally Community • todo remove"))

    @todo.command(name="clear", help="Clear completed to-dos (or everything with 'all').", usage="todo clear [all]")
    @commands.guild_only()
    async def todo_clear(self, ctx: commands.Context, mode: str = "done") -> None:
        store = self._todo_store()
        todos = self._user_todos(store, ctx.guild.id, ctx.author.id)
        if mode.lower() == "all":
            removed = len(todos)
            kept: list[dict] = []
        else:
            kept = [t for t in todos if not t.get("done")]
            removed = len(todos) - len(kept)
        if not removed:
            return await ctx.send(embed=error_embed("Nothing to clear", "No matching to-dos to remove." if mode.lower() != "all" else "Your list is already empty."))
        self._save_todos(store, ctx.guild.id, ctx.author.id, kept)
        await ctx.send(embed=fancy_embed("To-dos cleared", f"Removed **{removed}** to-do(s). **{len(kept)}** remaining.", badge=E.TRASH, color=VIOLET, author=ctx.author, footer="Ally Community • todo clear"))

    # =====================================================================
    # Birthdays
    # =====================================================================
    def _birthday_store(self) -> dict:
        data = load_json(BIRTHDAYS_KEY, {})
        return data if isinstance(data, dict) else {}

    @commands.group(name="birthday", aliases=["bday"], help="Set and view member birthdays.", invoke_without_command=True)
    @commands.guild_only()
    async def birthday(self, ctx: commands.Context) -> None:
        entry = self._birthday_store().get(str(ctx.guild.id), {})
        users = entry.get("users", {})
        own = users.get(str(ctx.author.id))
        own_text = f"**{own['day']:02d}/{own['month']:02d}**" if own else "Not set — use `birthday set DD-MM`"
        channel = ctx.guild.get_channel(int(entry.get("channel_id", 0))) if entry.get("channel_id") else None
        await ctx.send(
            embed=fancy_embed(
                f"{E.GIFT} Birthday settings",
                f"Your birthday: {own_text}\nAnnouncement channel: {channel.mention if channel else 'Not set'}",
                badge=E.GIFT,
                color=NEON_PINK,
                author=ctx.author,
                fields=[
                    ("Commands", "`birthday set DD-MM[-YYYY]`\n`birthday remove`\n`birthday list`\n`birthday upcoming`\n`birthday channel <#channel>`", False)
                ],
                footer="Ally Community • birthdays",
            )
        )

    @birthday.command(name="set", help="Set your birthday as DD-MM or DD-MM-YYYY.", usage="birthday set <DD-MM>")
    @commands.guild_only()
    async def birthday_set(self, ctx: commands.Context, value: str) -> None:
        match = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})(?:[-/.](\d{4}))?", value.strip())
        if not match:
            return await ctx.send(embed=error_embed("Invalid date", "Use `DD-MM` or `DD-MM-YYYY`, e.g. `25-12` or `25-12-2004`."))
        day, month = int(match.group(1)), int(match.group(2))
        year = int(match.group(3)) if match.group(3) else None
        try:
            date(year or 2000, month, day)
        except ValueError:
            return await ctx.send(embed=error_embed("Invalid date", "That isn't a real calendar date."))
        if year and not 1900 <= year <= date.today().year:
            return await ctx.send(embed=error_embed("Invalid year", "Enter a realistic birth year."))
        store = self._birthday_store()
        entry = store.setdefault(str(ctx.guild.id), {"channel_id": 0, "users": {}})
        entry.setdefault("users", {})[str(ctx.author.id)] = {"day": day, "month": month, "year": year}
        save_json(BIRTHDAYS_KEY, store)
        await ctx.send(
            embed=fancy_embed(
                f"{E.GIFT} Birthday saved",
                f"Your birthday is now set to **{day:02d}/{month:02d}**" + (f"/{year}" if year else ""),
                badge=E.GIFT,
                color=EMERALD,
                author=ctx.author,
                fields=[(f"{E.CHANNEL} Announcements", f"<#{entry['channel_id']}>" if entry.get("channel_id") else "Staff can set one with `birthday channel #channel`", True)],
                footer="Ally Community • birthdays",
            )
        )

    @birthday.command(name="remove", help="Remove your saved birthday.", usage="birthday remove")
    @commands.guild_only()
    async def birthday_remove(self, ctx: commands.Context) -> None:
        store = self._birthday_store()
        entry = store.get(str(ctx.guild.id), {})
        removed = entry.get("users", {}).pop(str(ctx.author.id), None)
        if removed is None:
            return await ctx.send(embed=error_embed("Not set", "You haven't set a birthday."))
        store[str(ctx.guild.id)] = entry
        save_json(BIRTHDAYS_KEY, store)
        await ctx.send(embed=fancy_embed("Birthday removed", "Your birthday has been removed from this server.", badge=E.TRASH, color=AMBER, author=ctx.author, footer="Ally Community • birthdays"))

    @birthday.command(name="channel", help="Set the birthday announcement channel.", usage="birthday channel <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def birthday_channel(self, ctx: commands.Context, channel: discord.TextChannel) -> None:
        store = self._birthday_store()
        entry = store.setdefault(str(ctx.guild.id), {"channel_id": 0, "users": {}})
        entry["channel_id"] = channel.id
        save_json(BIRTHDAYS_KEY, store)
        await ctx.send(embed=fancy_embed("Birthday channel set", f"Birthdays will be announced in {channel.mention} (UTC).", badge=E.CALENDAR, color=OCEAN, author=ctx.author, footer="Ally Community • birthdays"))

    @birthday.command(name="list", help="List members with saved birthdays.", usage="birthday list")
    @commands.guild_only()
    async def birthday_list(self, ctx: commands.Context) -> None:
        users = self._birthday_store().get(str(ctx.guild.id), {}).get("users", {})
        if not users:
            return await ctx.send(embed=fancy_embed("Birthdays", "No birthdays saved yet.", badge=E.GIFT, color=BRAND, author=ctx.author, footer="Ally Community • birthdays"))
        ordered = sorted(users.items(), key=lambda item: (item[1]["month"], item[1]["day"]))
        lines = [f"{E.GIFT} <@{uid}> — **{data['day']:02d}/{data['month']:02d}**" + (f"/{data['year']}" if data.get("year") else "") for uid, data in ordered[:40]]
        await ctx.send(embed=fancy_embed(f"{E.GIFT} Birthdays ({len(users)})", truncate("\n".join(lines), 4000), badge=E.GIFT, color=NEON_PINK, author=ctx.author, footer="Ally Community • birthday list"))

    @birthday.command(name="upcoming", help="Show birthdays in the next 30 days.", usage="birthday upcoming")
    @commands.guild_only()
    async def birthday_upcoming(self, ctx: commands.Context) -> None:
        users = self._birthday_store().get(str(ctx.guild.id), {}).get("users", {})
        today = datetime.now(timezone.utc).date()
        upcoming = []
        for uid, data in users.items():
            for year in (today.year, today.year + 1):
                try:
                    when = date(year, data["month"], data["day"])
                except ValueError:
                    continue
                delta = (when - today).days
                if 0 <= delta <= 30:
                    upcoming.append((delta, uid, data, when))
                    break
        if not upcoming:
            return await ctx.send(embed=fancy_embed("Upcoming birthdays", "No birthdays in the next 30 days.", badge=E.CALENDAR, color=BRAND, author=ctx.author, footer="Ally Community • birthdays"))
        upcoming.sort(key=lambda item: item[0])
        lines = [f"{E.GIFT} <@{uid}> — **{'Today!' if delta == 0 else f'in {delta} day(s)'}** ({when.strftime('%d %b')})" for delta, uid, data, when in upcoming]
        await ctx.send(embed=fancy_embed(f"{E.CALENDAR} Upcoming birthdays", "\n".join(lines), badge=E.CALENDAR, color=GOLD, author=ctx.author, footer="Ally Community • birthdays"))

    async def _birthday_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(600)
                await self._announce_birthdays()
        except asyncio.CancelledError:
            pass

    async def _announce_birthdays(self) -> None:
        store = self._birthday_store()
        if not store:
            return
        today = datetime.now(timezone.utc).date()
        stamp = today.isoformat()
        changed = False
        for guild_id, entry in store.items():
            if not isinstance(entry, dict) or not entry.get("channel_id") or entry.get("last_announced") == stamp:
                continue
            guild = self.bot.get_guild(int(guild_id))
            if guild is None:
                continue
            channel = guild.get_channel(int(entry["channel_id"]))
            if not isinstance(channel, discord.TextChannel):
                continue
            celebrants = [uid for uid, data in (entry.get("users") or {}).items() if int(data.get("day", 0)) == today.day and int(data.get("month", 0)) == today.month]
            if not celebrants:
                continue
            mentions = " ".join(f"<@{uid}>" for uid in celebrants[:20])
            embed = fancy_embed(
                f"{E.PARTY} Happy birthday!",
                f"Today is a special day — join us in wishing {mentions} a fantastic birthday! {E.GIFT}",
                badge=E.PARTY,
                color=NEON_PINK,
                thumbnail=guild.icon,
                footer="Ally Community • birthday announcements",
            )
            try:
                await channel.send(embed=embed)
                entry["last_announced"] = stamp
                changed = True
            except (discord.Forbidden, discord.HTTPException):
                pass
        if changed:
            save_json(BIRTHDAYS_KEY, store)

    # =====================================================================
    # Counting game
    # =====================================================================
    def _counting_store(self) -> dict:
        data = load_json(COUNTING_KEY, {})
        return data if isinstance(data, dict) else {}

    @commands.group(name="counting", help="Set up a counting game channel.", invoke_without_command=True)
    @commands.guild_only()
    async def counting(self, ctx: commands.Context) -> None:
        entry = self._counting_store().get(str(ctx.guild.id), {})
        channel = ctx.guild.get_channel(int(entry.get("channel_id", 0))) if entry.get("channel_id") else None
        await ctx.send(
            embed=fancy_embed(
                f"{E.INFINITY} Counting game",
                f"Channel: {channel.mention if channel else 'Not configured'}\n"
                f"Current count: **{entry.get('current', 0)}** • Best streak: **{entry.get('best', 0)}**",
                badge=E.INFINITY,
                color=AURORA,
                author=ctx.author,
                fields=[("Commands", "`counting channel <#channel>`\n`counting disable`\n`counting status`\n`counting reset`", False)],
                footer="Ally Community • counting",
            )
        )

    @counting.command(name="channel", help="Choose the counting game channel.", usage="counting channel <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def counting_channel(self, ctx: commands.Context, channel: discord.TextChannel) -> None:
        store = self._counting_store()
        entry = store.setdefault(str(ctx.guild.id), {"channel_id": 0, "current": 0, "last_user_id": 0, "best": 0})
        entry["channel_id"] = channel.id
        save_json(COUNTING_KEY, store)
        await ctx.send(embed=fancy_embed("Counting channel set", f"Start counting in {channel.mention}! The next number is **1**.", badge=E.INFINITY, color=AURORA, author=ctx.author, footer="Ally Community • counting"))

    @counting.command(name="disable", help="Turn off the counting game.", usage="counting disable")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def counting_disable(self, ctx: commands.Context) -> None:
        store = self._counting_store()
        entry = store.get(str(ctx.guild.id))
        if not entry or not entry.get("channel_id"):
            return await ctx.send(embed=error_embed("Not configured", "The counting game isn't active."))
        entry["channel_id"] = 0
        save_json(COUNTING_KEY, store)
        await ctx.send(embed=fancy_embed("Counting disabled", "Messages in the counting channel are now ignored.", badge=E.INFINITY, color=BRAND, author=ctx.author, footer="Ally Community • counting"))

    @counting.command(name="status", help="Show the counting game status.", usage="counting status")
    @commands.guild_only()
    async def counting_status(self, ctx: commands.Context) -> None:
        entry = self._counting_store().get(str(ctx.guild.id), {})
        channel = ctx.guild.get_channel(int(entry.get("channel_id", 0))) if entry.get("channel_id") else None
        holder = entry.get("record_holder")
        await ctx.send(
            embed=fancy_embed(
                f"{E.INFINITY} Counting status",
                f"**Current count:** {entry.get('current', 0)}\n**Next number:** {int(entry.get('current', 0)) + 1}\n**Best streak:** {entry.get('best', 0)}",
                badge=E.INFINITY,
                color=AURORA,
                author=ctx.author,
                fields=[
                    (f"{E.CHANNEL} Channel", channel.mention if channel else "Not configured", True),
                    (f"{E.CROWN} Record holder", f"<@{holder}>" if holder else "None", True),
                ],
                footer="Ally Community • counting",
            )
        )

    @counting.command(name="reset", help="Reset the current counting streak.", usage="counting reset")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def counting_reset(self, ctx: commands.Context) -> None:
        store = self._counting_store()
        entry = store.setdefault(str(ctx.guild.id), {"channel_id": 0, "current": 0, "last_user_id": 0, "best": 0})
        entry["current"] = 0
        entry["last_user_id"] = 0
        save_json(COUNTING_KEY, store)
        await ctx.send(embed=fancy_embed("Counting reset", "The count is back to **0** — next number is **1**.", badge=E.REFRESH, color=GOLD, author=ctx.author, footer="Ally Community • counting"))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        content = (message.content or "").strip()
        if not re.fullmatch(r"\d{1,9}", content):
            return
        store = self._counting_store()
        entry = store.get(str(message.guild.id))
        if not entry or int(entry.get("channel_id", 0)) != message.channel.id:
            return
        number = int(content)
        current = int(entry.get("current", 0))
        last_user = int(entry.get("last_user_id", 0))
        next_number = current + 1
        if number == next_number and message.author.id != last_user:
            entry["current"] = number
            entry["last_user_id"] = message.author.id
            if number > int(entry.get("best", 0)):
                entry["best"] = number
                entry["record_holder"] = message.author.id
            save_json(COUNTING_KEY, store)
            try:
                await message.add_reaction(E.CHECK_MARK)
            except discord.HTTPException:
                pass
            if number % 100 == 0:
                await message.channel.send(embed=fancy_embed(f"{E.PARTY} {number}!", f"{message.author.mention} reached **{number}**! Next up: **{number + 1}**", badge=E.PARTY, color=GOLD, footer="Ally Community • counting"))
            return
        if number != next_number and message.author.id == last_user:
            reason = "You can't count twice in a row."
        elif number != next_number:
            reason = f"Expected **{next_number}**, got **{number}**."
        else:
            reason = "You can't count twice in a row."
        best = int(entry.get("best", 0))
        entry["current"] = 0
        entry["last_user_id"] = 0
        save_json(COUNTING_KEY, store)
        await message.channel.send(
            embed=fancy_embed(
                f"{E.CROSS} Count ruined!",
                f"{message.author.mention} {reason}\n\nThe count resets to **0** — next number is **1**.\nBest streak: **{best}**",
                badge=E.CROSS,
                color=ROSE,
                author=message.author,
                footer="Ally Community • counting",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Community(bot))
