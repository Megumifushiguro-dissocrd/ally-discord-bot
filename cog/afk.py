"""AFK: set an away status, get auto-replies when people ping you, clear on return."""

from __future__ import annotations

import time
from datetime import timedelta

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import format_duration, info_embed, success_embed, warn_embed

AFK_KEY = "afk"
NOTIFY_COOLDOWN = 300  # seconds between auto-replies for the same pair


def _store() -> dict[str, dict]:
    data = load_json(AFK_KEY, {})
    return data if isinstance(data, dict) else {}


def _save(store: dict) -> None:
    save_json(AFK_KEY, store)


def _since_text(since: float) -> str:
    return format_duration(timedelta(seconds=max(0, int(time.time() - since))))


class AFK(commands.Cog, name="AFK"):
    """Away status with automatic replies when someone mentions you."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self._notified: dict[tuple[int, int], float] = {}

    # ---- commands -------------------------------------------------------------
    @commands.command(name="afk", help="Set your AFK status (no reason = clear it).", usage="afk [reason]", aliases=["away"])
    async def afk(self, ctx: commands.Context, *, reason: str = "") -> None:
        store = _store()
        key = str(ctx.author.id)
        if not reason:
            if key not in store:
                return await ctx.send(embed=warn_embed("Not AFK", "You don't have an AFK status set.", footer="Ally AFK"))
            store.pop(key, None)
            _save(store)
            return await ctx.send(embed=success_embed("Welcome back!", "Your AFK status was removed.", footer="Ally AFK"))
        store[key] = {
            "reason": reason[:300],
            "since": time.time(),
            "guild_id": ctx.guild.id if ctx.guild else 0,
            "name": str(ctx.author),
        }
        _save(store)
        await ctx.send(
            embed=info_embed(
                "AFK set",
                f"{E.AFK} You are now AFK: **{reason[:200]}**\nI'll tell people who ping you. Send a message any time to clear it.",
                footer="Ally AFK",
            )
        )

    @commands.command(name="afkinfo", help="Check whether a member is AFK.", usage="afkinfo [member]", aliases=["afkcheck"])
    @commands.guild_only()
    async def afkinfo(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        target = member or ctx.author
        entry = _store().get(str(target.id))
        if not entry:
            return await ctx.send(embed=info_embed(f"{target.display_name} is active", "No AFK status set.", footer="Ally AFK"))
        await ctx.send(
            embed=info_embed(
                f"{target.display_name} is AFK",
                f"{E.AFK} **Reason:** {entry.get('reason', '—')}\n**For:** {_since_text(float(entry.get('since', 0)))}",
                footer="Ally AFK",
            )
        )

    @commands.command(name="afklist", help="List members currently AFK.")
    @commands.guild_only()
    async def afklist(self, ctx: commands.Context) -> None:
        store = _store()
        rows = []
        for user_id, entry in store.items():
            member = ctx.guild.get_member(int(user_id)) if user_id.isdigit() else None
            if member is None or member.bot:
                continue
            rows.append(f"{E.AFK} **{member.display_name}** — {entry.get('reason', '—')} (since {_since_text(float(entry.get('since', 0)))})")
        if not rows:
            return await ctx.send(embed=info_embed("Nobody is AFK", "Everyone here is active right now.", footer="Ally AFK"))
        rows.sort()
        await ctx.send(
            embed=info_embed(
                f"AFK right now ({len(rows)})",
                "\n".join(rows[:25]),
                footer="Ally AFK",
            )
        )

    # ---- listeners --------------------------------------------------------------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        store = _store()
        key = str(message.author.id)

        # Clear the sender's own AFK when they talk.
        if key in store:
            store.pop(key, None)
            _save(store)

        # Notify about AFK members who were mentioned or replied to.
        targets = {m.id: m for m in message.mentions}
        if message.reference is not None and message.reference.resolved is not None:
            referenced = message.reference.resolved
            author = getattr(referenced, "author", None)
            if author is not None and not author.bot:
                targets.setdefault(author.id, author)
        if not targets:
            return

        now = time.time()
        notified = []
        for user_id in targets:
            if user_id == message.author.id:
                continue
            entry = store.get(str(user_id))
            if not entry:
                continue
            pair = (message.author.id, user_id)
            if now - self._notified.get(pair, 0.0) < NOTIFY_COOLDOWN:
                continue
            self._notified[pair] = now
            notified.append(
                f"{E.AFK} **{entry.get('name', f'<@{user_id}>')}** is AFK: {entry.get('reason', '—')} "
                f"(for {_since_text(float(entry.get('since', 0)))})"
            )
        if notified:
            # Prune old pairs so the dict cannot grow forever.
            if len(self._notified) > 500:
                cutoff = now - NOTIFY_COOLDOWN * 4
                self._notified = {p: t for p, t in self._notified.items() if t >= cutoff}
            try:
                await message.reply("\n".join(notified[:3]), mention_author=False)
            except discord.HTTPException:
                pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AFK(bot))