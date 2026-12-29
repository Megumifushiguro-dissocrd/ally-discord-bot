"""Extra moderation tools: softban, tempban, massban, voice controls and channel locks."""

from __future__ import annotations

import asyncio
import time

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    BRAND,
    CRIMSON,
    ERROR,
    GOLD,
    OCEAN,
    ROSE,
    SUCCESS,
    VIOLET,
    error_embed,
    fancy_embed,
    format_duration,
    format_duration_left,
    hierarchy_problem,
    make_embed,
    mod_embed,
    parse_duration,
    success_embed,
)

TEMPBANS_KEY = "tempbans"


def _tempbans() -> list[dict]:
    data = load_json(TEMPBANS_KEY, [])
    return data if isinstance(data, list) else []


async def _dm(member: discord.Member, title: str, description: str, fields: list[tuple[str, str, bool]], color: int) -> None:
    try:
        await member.send(embed=make_embed(title, description, color=color, fields=fields, footer=f"{member.guild.name} Moderation"))
    except (discord.Forbidden, discord.HTTPException):
        pass


class ModPlus(commands.Cog, name="ModPlus"):
    """Advanced moderation: softban, tempban, massban, voice moderation and locks."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self._tempban_task: asyncio.Task | None = None

    async def cog_load(self) -> None:
        self._tempban_task = asyncio.create_task(self._tempban_loop())

    async def cog_unload(self) -> None:
        if self._tempban_task is not None:
            self._tempban_task.cancel()

    # ---- tempban scheduler ------------------------------------------------
    async def _tempban_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(20)
                await self._process_due_tempbans()
        except asyncio.CancelledError:
            pass

    async def _process_due_tempbans(self) -> None:
        entries = _tempbans()
        if not entries:
            return
        now = time.time()
        remaining: list[dict] = []
        changed = False
        for entry in entries:
            if entry.get("unban_at", 0) > now:
                remaining.append(entry)
                continue
            guild = self.bot.get_guild(int(entry.get("guild_id", 0)))
            if guild is not None:
                try:
                    await guild.unban(discord.Object(id=int(entry["user_id"])), reason="Ally tempban expired")
                except discord.NotFound:
                    pass
                except (discord.Forbidden, discord.HTTPException) as exc:
                    print(f"Tempban unban failed for {entry.get('user_id')}: {exc}", flush=True)
                    remaining.append(entry)
                    changed = True
                    continue
                try:
                    from cog.modlog import record_case

                    await record_case(self.bot, guild, "unban", entry.get("user_name", entry["user_id"]), self.bot.user, "Tempban expired")
                except Exception:  # noqa: BLE001
                    pass
            changed = True
        if changed:
            save_json(TEMPBANS_KEY, remaining)

    # ---- bans -------------------------------------------------------------
    @commands.command(name="softban", help="Ban and immediately unban a member to delete recent messages.", usage="softban <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def softban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            return await ctx.send(embed=error_embed("Can't softban", problem))
        await _dm(member, f"{E.BAN} You were softbanned", f"You were softbanned from **{ctx.guild.name}** (messages cleaned up, ban lifted).", [(f"{E.LIST} Reason", reason, False)], CRIMSON)
        try:
            await member.ban(reason=f"{ctx.author} ({ctx.author.id}): softban • {reason}", delete_message_seconds=86400)
            await ctx.guild.unban(member, reason=f"{ctx.author} ({ctx.author.id}): softban unban")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't softban that member."))
        except discord.HTTPException as exc:
            return await ctx.send(embed=error_embed("Softban failed", str(exc)))
        await ctx.send(
            embed=mod_embed(
                "Member Softbanned",
                E.BAN,
                member,
                ctx.author,
                reason,
                color=CRIMSON,
                extra=[(f"{E.PURGE} Cleanup", "Messages from the last 24 hours removed", True)],
            )
        )
        await self._record(ctx, "softban", member, reason, "softban")

    @commands.command(name="tempban", help="Temporarily ban a member; they are unbanned automatically.", usage="tempban <member> <duration> [reason]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def tempban(self, ctx: commands.Context, member: discord.Member, duration: str, *, reason: str = "No reason provided") -> None:
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            return await ctx.send(embed=error_embed("Can't tempban", problem))
        delta = parse_duration(duration)
        if delta is None:
            return await ctx.send(embed=error_embed("Invalid duration", "Use formats like `30m`, `2h`, `1d` or `1w`."))
        if delta.total_seconds() > 365 * 86400:
            return await ctx.send(embed=error_embed("Too long", "Tempbans can be at most **365 days**."))
        await _dm(member, f"{E.BAN} You were temporarily banned", f"You are banned from **{ctx.guild.name}** for **{format_duration(delta)}**.", [(f"{E.LIST} Reason", reason, False)], CRIMSON)
        try:
            await member.ban(reason=f"{ctx.author} ({ctx.author.id}): tempban {format_duration(delta)} • {reason}", delete_message_seconds=0)
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't ban that member."))
        entries = [e for e in _tempbans() if not (e.get("guild_id") == ctx.guild.id and e.get("user_id") == member.id)]
        entries.append(
            {
                "guild_id": ctx.guild.id,
                "user_id": member.id,
                "user_name": str(member),
                "unban_at": time.time() + delta.total_seconds(),
                "reason": reason,
                "moderator_id": ctx.author.id,
            }
        )
        save_json(TEMPBANS_KEY, entries)
        await ctx.send(
            embed=mod_embed(
                "Member Tempbanned",
                E.TIMEOUT,
                member,
                ctx.author,
                reason,
                color=GOLD,
                extra=[(f"{E.CLOCK} Unban in", f"**{format_duration(delta)}**", True)],
            )
        )
        await self._record(ctx, "tempban", member, reason, f"expires in {format_duration(delta)}")

    @commands.command(name="tempbans", help="List active temporary bans in this server.", usage="tempbans")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    async def tempbans(self, ctx: commands.Context) -> None:
        entries = [e for e in _tempbans() if e.get("guild_id") == ctx.guild.id and e.get("unban_at", 0) > time.time()]
        if not entries:
            return await ctx.send(embed=fancy_embed("Temporary bans", "No active tempbans in this server.", badge=E.TIMEOUT, color=BRAND, footer="Ally ModPlus"))
        lines = []
        for entry in sorted(entries, key=lambda e: e.get("unban_at", 0))[:25]:
            left = int(entry.get("unban_at", 0) - time.time())
            lines.append(f"{E.BAN} **{entry.get('user_name', entry.get('user_id'))}** (`{entry.get('user_id')}`) — unban in **{format_duration_left(left)}** • {entry.get('reason', 'No reason')}")
        embed = fancy_embed(f"Temporary bans ({len(entries)})", "\n".join(lines), badge=E.TIMEOUT, color=GOLD, footer="Ally ModPlus • tempbans", author=ctx.author)
        await ctx.send(embed=embed)

    @commands.command(name="massban", help="Ban up to 25 user IDs at once (comma-separated).", usage="massban <id1,id2,...> [reason]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def massban(self, ctx: commands.Context, ids_text: str, *, reason: str = "No reason provided") -> None:
        raw_ids = [part.strip() for part in ids_text.replace(",", " ").split() if part.strip()]
        ids: list[int] = []
        for raw in raw_ids:
            if raw.isdigit():
                ids.append(int(raw))
        if not ids:
            return await ctx.send(embed=error_embed("No IDs", "Give me comma-separated user IDs, e.g. `massban 123456789012345678,987654321098765432 raiding`."))
        if len(ids) > 25:
            return await ctx.send(embed=error_embed("Too many IDs", "Massban supports at most **25** IDs at once."))
        done: list[str] = []
        failed: list[str] = []
        for user_id in dict.fromkeys(ids):
            if user_id in {ctx.author.id, self.bot.user.id if self.bot.user else None, ctx.guild.owner_id}:
                failed.append(f"`{user_id}` (protected)")
                continue
            try:
                await ctx.guild.ban(discord.Object(id=user_id), reason=f"{ctx.author} ({ctx.author.id}): massban • {reason}", delete_message_seconds=0)
                done.append(f"`{user_id}`")
            except discord.HTTPException:
                failed.append(f"`{user_id}`")
        embed = fancy_embed(
            f"{E.BAN} Massban results",
            f"**Banned:** {len(done)} • **Failed:** {len(failed)}",
            badge=E.BAN,
            color=SUCCESS if done and not failed else (GOLD if done else ERROR),
            author=ctx.author,
            fields=[
                (f"{E.TICK} Banned", ", ".join(done) or "None", False),
                (f"{E.CROSS} Failed", ", ".join(failed) or "None", False),
                (f"{E.LIST} Reason", reason, False),
            ],
            footer="Ally ModPlus • massban",
        )
        await ctx.send(embed=embed)
        try:
            from cog.modlog import record_case

            await record_case(self.bot, ctx.guild, "massban", "Multiple users", ctx.author, reason, extra=f"{len(done)} banned: {', '.join(done)[:180]}")
        except Exception:  # noqa: BLE001
            pass

    # ---- voice moderation --------------------------------------------------
    async def _voice_member(self, ctx: commands.Context, member: discord.Member):
        problem = hierarchy_problem(ctx.author, member, ctx.guild.me)
        if problem:
            await ctx.send(embed=error_embed("Can't moderate", problem))
            return False
        return True

    @commands.command(name="voicemute", help="Server-mute a member in voice.", usage="voicemute <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(mute_members=True)
    @commands.bot_has_permissions(mute_members=True)
    async def voicemute(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        if not await self._voice_member(ctx, member):
            return
        if member.voice is None:
            return await ctx.send(embed=error_embed("Not in voice", f"**{member}** is not connected to a voice channel."))
        try:
            await member.edit(mute=True, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't server-mute that member."))
        await ctx.send(embed=fancy_embed("Member voice-muted", f"Server-muted **{member}** in voice.", badge=E.MUTE, color=VIOLET, author=ctx.author, target=member, fields=[(f"{E.LIST} Reason", reason, False)], footer="Ally ModPlus • voice"))

    @commands.command(name="voiceunmute", help="Remove a server mute from a member.", usage="voiceunmute <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(mute_members=True)
    @commands.bot_has_permissions(mute_members=True)
    async def voiceunmute(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        if not await self._voice_member(ctx, member):
            return
        try:
            await member.edit(mute=False, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't unmute that member."))
        await ctx.send(embed=fancy_embed("Member voice-unmuted", f"Removed the server mute from **{member}**.", badge=E.MIC if hasattr(E, "MIC") else E.WAVE, color=SUCCESS, author=ctx.author, target=member, fields=[(f"{E.LIST} Reason", reason, False)], footer="Ally ModPlus • voice"))

    @commands.command(name="deafen", help="Server-deafen a member in voice.", usage="deafen <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(deafen_members=True)
    @commands.bot_has_permissions(deafen_members=True)
    async def deafen(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        if not await self._voice_member(ctx, member):
            return
        if member.voice is None:
            return await ctx.send(embed=error_embed("Not in voice", f"**{member}** is not connected to a voice channel."))
        try:
            await member.edit(deafen=True, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't server-deafen that member."))
        await ctx.send(embed=fancy_embed("Member deafened", f"Server-deafened **{member}** in voice.", badge=E.DEAFEN, color=VIOLET, author=ctx.author, target=member, fields=[(f"{E.LIST} Reason", reason, False)], footer="Ally ModPlus • voice"))

    @commands.command(name="undeafen", help="Remove a server deafen from a member.", usage="undeafen <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(deafen_members=True)
    @commands.bot_has_permissions(deafen_members=True)
    async def undeafen(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        if not await self._voice_member(ctx, member):
            return
        try:
            await member.edit(deafen=False, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't undeafen that member."))
        await ctx.send(embed=fancy_embed("Member undeafened", f"Removed the server deafen from **{member}**.", badge=E.WAVE, color=SUCCESS, author=ctx.author, target=member, fields=[(f"{E.LIST} Reason", reason, False)], footer="Ally ModPlus • voice"))

    @commands.command(name="move", help="Move a member to another voice channel.", usage="move <member> <#voice-channel>")
    @commands.guild_only()
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def move(self, ctx: commands.Context, member: discord.Member, channel: discord.VoiceChannel) -> None:
        if not await self._voice_member(ctx, member):
            return
        if member.voice is None or member.voice.channel is None:
            return await ctx.send(embed=error_embed("Not in voice", f"**{member}** is not connected to a voice channel."))
        if member.voice.channel.id == channel.id:
            return await ctx.send(embed=error_embed("Already there", f"**{member}** is already in {channel.mention}."))
        previous_channel = member.voice.channel
        try:
            await member.move_to(channel, reason=f"{ctx.author} ({ctx.author.id}): move")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't move that member."))
        await ctx.send(embed=fancy_embed("Member moved", f"Moved **{member}** to {channel.mention}.", badge=E.MOVE, color=OCEAN, author=ctx.author, target=member, fields=[(f"{E.CHANNEL} From", previous_channel.mention, True), (f"{E.CHANNEL} To", channel.mention, True)], footer="Ally ModPlus • voice"))

    @commands.command(name="disconnect", help="Disconnect a member from their voice channel.", usage="disconnect <member> [reason]")
    @commands.guild_only()
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def disconnect(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided") -> None:
        if not await self._voice_member(ctx, member):
            return
        if member.voice is None or member.voice.channel is None:
            return await ctx.send(embed=error_embed("Not in voice", f"**{member}** is not connected to a voice channel."))
        previous = member.voice.channel.mention
        try:
            await member.move_to(None, reason=f"{ctx.author} ({ctx.author.id}): {reason}")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't disconnect that member."))
        await ctx.send(embed=fancy_embed("Member disconnected", f"Disconnected **{member}** from {previous}.", badge=E.GHOST, color=ROSE, author=ctx.author, target=member, fields=[(f"{E.LIST} Reason", reason, False)], footer="Ally ModPlus • voice"))

    # ---- channel locks -----------------------------------------------------
    async def _overwrite(self, ctx: commands.Context, channel: discord.TextChannel | None, *, label: str, permissions: dict, color: int, badge: str, reason: str, icon: str) -> None:
        channel = channel or ctx.channel
        if not isinstance(channel, discord.TextChannel):
            return await ctx.send(embed=error_embed("Unsupported channel", "This only works on text channels."))
        try:
            await channel.set_permissions(channel.guild.default_role, reason=f"{ctx.author} ({ctx.author.id}): {reason}", **permissions)
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't edit permissions in {channel.mention}."))
        await ctx.send(
            embed=fancy_embed(
                f"Channel {label}",
                f"**{channel.mention}** has been **{label.lower()}** by {ctx.author.mention}.",
                badge=badge,
                color=color,
                author=ctx.author,
                fields=[(f"{icon} Channel", channel.mention, True), (f"{E.LIST} Reason", reason, False)],
                footer="Ally ModPlus • channel controls",
            )
        )

    @commands.command(name="lock", help="Lock a text channel so @everyone can't send messages.", usage="lock [#channel] [reason]")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def lock(self, ctx: commands.Context, channel: discord.TextChannel | None = None, *, reason: str = "Channel locked") -> None:
        await self._overwrite(ctx, channel, label="Locked", permissions={"send_messages": False}, color=GOLD, badge=E.LOCKED, reason=reason, icon=E.LOCKED)

    @commands.command(name="unlock", help="Unlock a locked text channel.", usage="unlock [#channel] [reason]")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def unlock(self, ctx: commands.Context, channel: discord.TextChannel | None = None, *, reason: str = "Channel unlocked") -> None:
        await self._overwrite(ctx, channel, label="Unlocked", permissions={"send_messages": None}, color=SUCCESS, badge=E.UNLOCKED, reason=reason, icon=E.UNLOCKED)

    @commands.command(name="hide", help="Hide a channel from @everyone.", usage="hide [#channel] [reason]")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def hide(self, ctx: commands.Context, channel: discord.TextChannel | None = None, *, reason: str = "Channel hidden") -> None:
        await self._overwrite(ctx, channel, label="Hidden", permissions={"view_channel": False}, color=VIOLET, badge=E.EYE_OFF, reason=reason, icon=E.EYE_OFF)

    @commands.command(name="unhide", help="Make a hidden channel visible again.", usage="unhide [#channel] [reason]")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def unhide(self, ctx: commands.Context, channel: discord.TextChannel | None = None, *, reason: str = "Channel visible") -> None:
        await self._overwrite(ctx, channel, label="Unhidden", permissions={"view_channel": None}, color=OCEAN, badge=E.EYE, reason=reason, icon=E.EYE)

    async def _record(self, ctx: commands.Context, action: str, target: discord.abc.User, reason: str, extra: str) -> None:
        try:
            from cog.modlog import record_case

            await record_case(self.bot, ctx.guild, action, target, ctx.author, reason, extra=extra)
        except Exception as exc:  # noqa: BLE001
            print(f"Modlog record failed ({action}): {exc}", flush=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ModPlus(bot))
