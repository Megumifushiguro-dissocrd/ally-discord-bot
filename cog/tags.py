"""Custom server tags: save reusable snippets and call them by name."""

from __future__ import annotations

import json
import re

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    BRAND,
    CYAN,
    GOLD,
    OCEAN,
    VIOLET,
    error_embed,
    fancy_embed,
    iso_now,
    make_embed,
    truncate,
)

TAGS_KEY = "tags"
NAME_RE = re.compile(r"^[a-z0-9_-]{1,32}$")


def _normalize(name: str) -> str:
    return name.strip().lower().lstrip("!").replace(" ", "-")


class Tags(commands.Cog, name="Tags"):
    """Reusable text snippets stored per server."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _guild_tags(self, guild_id: int) -> dict:
        store = load_json(TAGS_KEY, {})
        tags = store.get(str(guild_id), {})
        return tags if isinstance(tags, dict) else {}

    def _save_guild_tags(self, guild_id: int, tags: dict) -> None:
        store = load_json(TAGS_KEY, {})
        store[str(guild_id)] = tags
        save_json(TAGS_KEY, store)

    @commands.group(name="tag", aliases=["tags"], help="Create and use custom server tags.", invoke_without_command=True)
    @commands.guild_only()
    async def tag(self, ctx: commands.Context) -> None:
        tags = self._guild_tags(ctx.guild.id)
        names = sorted(tags)[:30]
        lines = [f"`{name}` — *{truncate(tags[name].get('content', ''), 60)}*" for name in names]
        await ctx.send(
            embed=fancy_embed(
                f"{E.TAG} Server tags ({len(tags)})",
                truncate("\n".join(lines) or "No tags yet. Create one with `tag create <name> <content>`.", 4000),
                badge=E.TAG,
                color=VIOLET,
                author=ctx.author,
                fields=[
                    (
                        f"{E.TOOLS} Commands",
                        "`tag create <name> <content>`\n`tag view <name>` • `tag edit <name> <content>`\n`tag delete <name>` • `tag search <text>`\n`tag info <name>` • `tag claim <name>`\n`tag list` • `tag export`",
                        False,
                    )
                ],
                footer="Ally Tags • mention-free reusable snippets",
            )
        )

    @tag.command(name="create", help="Create a new tag.", usage="tag create <name> <content>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def tag_create(self, ctx: commands.Context, name: str, *, content: str) -> None:
        key = _normalize(name)
        if not NAME_RE.match(key):
            return await ctx.send(embed=error_embed("Invalid tag name", "Use 1–32 lowercase letters, numbers, `-` or `_`."))
        tags = self._guild_tags(ctx.guild.id)
        if key in tags:
            return await ctx.send(embed=error_embed("Tag exists", f"`{key}` already exists. Use `tag edit {key} <content>`."))
        tags[key] = {"content": content[:1900], "author_id": ctx.author.id, "author_name": str(ctx.author), "uses": 0, "created": iso_now()}
        self._save_guild_tags(ctx.guild.id, tags)
        await ctx.send(
            embed=fancy_embed(
                f"{E.TAG} Tag created: {key}",
                f"> {truncate(content, 600)}",
                badge=E.TAG,
                color=OCEAN,
                author=ctx.author,
                fields=[(f"{E.TAG} Use it", f"`tag view {key}`", True), (f"{E.TAG} Total tags", f"`{len(tags)}`", True)],
                footer="Ally Tags • saved",
            )
        )

    @tag.command(name="view", help="Show a tag's content.", usage="tag view <name>")
    @commands.guild_only()
    async def tag_view(self, ctx: commands.Context, name: str) -> None:
        key = _normalize(name)
        tags = self._guild_tags(ctx.guild.id)
        item = tags.get(key)
        if item is None:
            return await ctx.send(embed=error_embed("Tag not found", f"No tag named `{key}`. Try `tag list`."))
        item["uses"] = int(item.get("uses", 0)) + 1
        self._save_guild_tags(ctx.guild.id, tags)
        await ctx.send(
            embed=fancy_embed(
                f"{E.TAG} {key}",
                item.get("content") or "*empty*",
                badge=E.TAG,
                color=BRAND,
                author=ctx.author,
                fields=[
                    (f"{E.MEMBER} Created by", f"<@{item.get('author_id')}>" if item.get("author_id") else "Unknown", True),
                    (f"{E.CHART} Uses", f"`{item['uses']}`", True),
                ],
                footer="Ally Tags • tag view <name>",
            )
        )

    @tag.command(name="edit", help="Replace a tag's content.", usage="tag edit <name> <content>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def tag_edit(self, ctx: commands.Context, name: str, *, content: str) -> None:
        key = _normalize(name)
        tags = self._guild_tags(ctx.guild.id)
        item = tags.get(key)
        if item is None:
            return await ctx.send(embed=error_embed("Tag not found", f"No tag named `{key}`."))
        item["content"] = content[:1900]
        item["edited"] = iso_now()
        item["edited_by"] = ctx.author.id
        self._save_guild_tags(ctx.guild.id, tags)
        await ctx.send(
            embed=fancy_embed(
                f"{E.PEN} Tag updated: {key}",
                f"> {truncate(content, 600)}",
                badge=E.PEN,
                color=CYAN,
                author=ctx.author,
                footer="Ally Tags • edited",
            )
        )

    @tag.command(name="delete", help="Delete a tag.", usage="tag delete <name>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def tag_delete(self, ctx: commands.Context, name: str) -> None:
        key = _normalize(name)
        tags = self._guild_tags(ctx.guild.id)
        removed = tags.pop(key, None)
        if removed is None:
            return await ctx.send(embed=error_embed("Tag not found", f"No tag named `{key}`."))
        self._save_guild_tags(ctx.guild.id, tags)
        await ctx.send(
            embed=fancy_embed(
                f"{E.TRASH} Tag deleted: {key}",
                f"Removed tag content ({len(removed.get('content', ''))} characters).",
                badge=E.TRASH,
                color=GOLD,
                author=ctx.author,
                footer="Ally Tags • deleted",
            )
        )

    @tag.command(name="list", help="List every tag in this server.", usage="tag list")
    @commands.guild_only()
    async def tag_list(self, ctx: commands.Context) -> None:
        tags = self._guild_tags(ctx.guild.id)
        if not tags:
            return await ctx.send(embed=fancy_embed("Server tags", "No tags yet.", badge=E.TAG, color=BRAND, author=ctx.author, footer="Ally Tags"))
        names = sorted(tags)
        lines = [f"`{name}` • {tags[name].get('uses', 0)} uses • by <@{tags[name].get('author_id')}>" for name in names[:40]]
        await ctx.send(
            embed=fancy_embed(
                f"{E.TAG} Tags ({len(tags)})",
                truncate("\n".join(lines), 4000),
                badge=E.TAG,
                color=VIOLET,
                author=ctx.author,
                footer="Ally Tags • tag view <name>",
            )
        )

    @tag.command(name="search", help="Search tags by name or content.", usage="tag search <query>")
    @commands.guild_only()
    async def tag_search(self, ctx: commands.Context, *, query: str) -> None:
        query_low = query.lower().strip()
        matches = [
            (name, item)
            for name, item in sorted(self._guild_tags(ctx.guild.id).items())
            if query_low in name.lower() or query_low in str(item.get("content", "")).lower()
        ]
        if not matches:
            return await ctx.send(embed=error_embed("No matches", f"No tags match **{query}**."))
        lines = [f"{E.SEARCH} `{name}` — {truncate(item.get('content', ''), 100)}" for name, item in matches[:20]]
        await ctx.send(
            embed=fancy_embed(
                f"{E.SEARCH} Tag search: {query}",
                truncate("\n".join(lines), 4000),
                badge=E.SEARCH,
                color=CYAN,
                author=ctx.author,
                footer=f"Ally Tags • {len(matches)} match(es)",
            )
        )

    @tag.command(name="info", help="Show metadata about a tag.", usage="tag info <name>")
    @commands.guild_only()
    async def tag_info(self, ctx: commands.Context, name: str) -> None:
        key = _normalize(name)
        item = self._guild_tags(ctx.guild.id).get(key)
        if item is None:
            return await ctx.send(embed=error_embed("Tag not found", f"No tag named `{key}`."))
        await ctx.send(
            embed=fancy_embed(
                f"{E.INFO} Tag info — {key}",
                f"**Content length:** `{len(item.get('content', ''))}` characters",
                badge=E.INFO,
                color=GOLD,
                author=ctx.author,
                fields=[
                    (f"{E.MEMBER} Author", f"<@{item.get('author_id')}>" if item.get("author_id") else "Unknown", True),
                    (f"{E.CHART} Uses", f"`{item.get('uses', 0)}`", True),
                    (f"{E.CLOCK} Created", str(item.get("created", "Unknown"))[:19].replace("T", " "), True),
                    (f"{E.PEN} Edited", str(item.get("edited", "Never"))[:19].replace("T", " "), True),
                ],
                footer="Ally Tags • metadata",
            )
        )

    @tag.command(name="claim", help="Take ownership of a tag.", usage="tag claim <name>")
    @commands.guild_only()
    async def tag_claim(self, ctx: commands.Context, name: str) -> None:
        key = _normalize(name)
        tags = self._guild_tags(ctx.guild.id)
        item = tags.get(key)
        if item is None:
            return await ctx.send(embed=error_embed("Tag not found", f"No tag named `{key}`."))
        previous = item.get("author_id")
        item["author_id"] = ctx.author.id
        item["author_name"] = str(ctx.author)
        self._save_guild_tags(ctx.guild.id, tags)
        await ctx.send(
            embed=fancy_embed(
                f"{E.CROWN} Tag claimed: {key}",
                f"Ownership moved from <@{previous}> to {ctx.author.mention}." if previous else f"{ctx.author.mention} now owns `{key}`.",
                badge=E.CROWN,
                color=GOLD,
                author=ctx.author,
                footer="Ally Tags • claimed",
            )
        )

    @tag.command(name="export", help="Export all server tags as JSON.", usage="tag export")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def tag_export(self, ctx: commands.Context) -> None:
        tags = self._guild_tags(ctx.guild.id)
        if not tags:
            return await ctx.send(embed=error_embed("Nothing to export", "This server has no tags."))
        data = json.dumps(tags, indent=2, ensure_ascii=False)
        if len(data) > 1800:
            return await ctx.send(
                embed=fancy_embed(
                    "Export too large",
                    f"Your tags export is **{len(data):,}** characters (Discord limit is 2,000).",
                    badge=E.PACKAGE,
                    color=GOLD,
                    author=ctx.author,
                    fields=[(f"{E.TAG} Tags", f"`{len(tags)}` tags", True), (f"{E.CHART} Size", f"`{len(data):,}` chars", True)],
                    footer="Ally Tags • export",
                )
            )
        await ctx.send(
            embed=fancy_embed(
                f"{E.PACKAGE} Tags export ({len(tags)})",
                f"```json\n{data}\n```",
                badge=E.PACKAGE,
                color=OCEAN,
                author=ctx.author,
                footer="Ally Tags • export",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Tags(bot))
