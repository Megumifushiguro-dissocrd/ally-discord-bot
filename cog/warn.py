"""Warning system with JSON storage: warn, warnings, delwarn, clearwarnings."""

import json
import os
from datetime import datetime, timezone

import discord
from discord.ext import commands

import emoji as E
from utils import (
    BRAND,
    DARK,
    INFO,
    WARNING,
    error_embed,
    hierarchy_problem,
    make_embed,
    mod_embed,
    success_embed,
    warn_embed,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
WARN_FILE = os.path.join(DATA_DIR, "warnings.json")


def _load() -> dict:
    try:
        with open(WARN_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = WARN_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, WARN_FILE)


class Warn(commands.Cog, name="Warn"):
    """Warn members and keep track of every warning."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="warn", help="Warn a member.", usage="warn <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    async def warn(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            return await ctx.send(embed=error_embed("Can't warn", problem))

        data = _load()
        guild_data = data.setdefault(str(ctx.guild.id), {})
        warns = guild_data.setdefault(str(member.id), [])
        warn_id = (max((w.get("id", 0) for w in warns), default=0) + 1)
        warns.append(
            {
                "id": warn_id,
                "reason": reason,
                "moderator": str(ctx.author),
                "moderator_id": ctx.author.id,
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        )
        _save(data)

        try:
            await member.send(
                embed=make_embed(
                    f"{E.WARN} You were warned",
                    f"You received a warning in **{ctx.guild.name}**.",
                    color=WARNING,
                    fields=[
                        (f"{E.LIST} Reason", reason, False),
                        (f"{E.INFO} Warning ID", f"#{warn_id} (total: {len(warns)})", False),
                    ],
                    footer=f"{ctx.guild.name} Moderation",
                )
            )
        except (discord.Forbidden, discord.HTTPException):
            pass

        embed = mod_embed(
            "Member Warned",
            E.WARN,
            member,
            ctx.author,
            reason,
            extra=[(f"{E.INFO} Warning", f"#{warn_id} • total **{len(warns)}**", False)],
        )
        await ctx.send(embed=embed)
        try:
            from cog.modlog import record_case

            await record_case(self.bot, ctx.guild, "warn", member, ctx.author, reason, extra=f"warning #{warn_id} (total {len(warns)})")
        except Exception as exc:  # noqa: BLE001
            print(f"Modlog record failed (warn): {exc}", flush=True)

    @commands.command(name="warnings", help="List a member's warnings.", usage="warnings <member>")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    async def warnings(self, ctx: commands.Context, member: discord.Member) -> None:
        data = _load()
        warns = data.get(str(ctx.guild.id), {}).get(str(member.id), [])
        if not warns:
            return await ctx.send(
                embed=success_embed("No warnings", f"**{member}** has no warnings. {E.SPARKLE}")
            )

        fields = []
        for w in warns[:10]:
            when = w.get("time", "")[:10]
            fields.append((f"{E.WARN} Warning #{w.get('id', '?')} • {when}", f"{w.get('reason', 'No reason')}\n— {w.get('moderator', 'Unknown')}", False))
        if len(warns) > 10:
            fields.append(("…", f"and {len(warns) - 10} more warning(s).", False))

        embed = make_embed(
            f"{E.WARN} Warnings — {member}",
            f"**{len(warns)}** warning(s) in this server.",
            color=WARNING,
            thumbnail=member.display_avatar,
            fields=fields,
            footer="Ally Moderation • warnings",
        )
        await ctx.send(embed=embed)

    @commands.command(name="delwarn", help="Delete one warning by ID.", usage="delwarn <member> <warning_id>")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    async def delwarn(self, ctx: commands.Context, member: discord.Member, warn_id: int) -> None:
        data = _load()
        warns = data.get(str(ctx.guild.id), {}).get(str(member.id), [])
        match = next((w for w in warns if w.get("id") == warn_id), None)
        if match is None:
            return await ctx.send(embed=error_embed("Not found", f"**{member}** has no warning #{warn_id}."))

        warns.remove(match)
        _save(data)
        await ctx.send(
            embed=success_embed(
                "Warning deleted",
                f"Removed warning #{warn_id} from **{member}**.",
                fields=[(f"{E.LIST} Removed reason", match.get("reason", "No reason"), False)],
            )
        )

    @commands.command(name="clearwarnings", help="Clear all warnings of a member.", usage="clearwarnings <member>")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def clearwarnings(self, ctx: commands.Context, member: discord.Member) -> None:
        data = _load()
        warns = data.get(str(ctx.guild.id), {}).pop(str(member.id), [])
        if not warns:
            return await ctx.send(embed=error_embed("Nothing to clear", f"**{member}** has no warnings."))
        _save(data)
        await ctx.send(
            embed=success_embed("Warnings cleared", f"Removed **{len(warns)}** warning(s) from **{member}**.")
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Warn(bot))
