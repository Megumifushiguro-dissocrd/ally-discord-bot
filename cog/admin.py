"""Server admin tools: prefixes, autoroles, announcements, nicknames, role colours, emoji import and config overview."""

from __future__ import annotations

import re

import aiohttp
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
    make_embed,
    parse_color,
    parse_duration,
    truncate,
)

AUTOROLE_KEY = "autorole"
USER_AGENT = "NeoSearchEngine1.0/MozillaAndroind+11.9"
EMOJI_RE = re.compile(r"<(a?):([a-zA-Z0-9_]{2,32}):(\d+)>")


class Admin(commands.Cog, name="Admin"):
    """Powerful server administration commands."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # =====================================================================
    # Prefix management
    # =====================================================================
    @commands.command(name="prefix", help="Show the command prefixes for this server.", usage="prefix")
    async def prefix(self, ctx: commands.Context) -> None:
        default_prefix = getattr(self.bot, "prefix", "!")
        if ctx.guild is not None and hasattr(self.bot, "guild_prefix"):
            custom = self.bot.guild_prefix(ctx.guild.id)
        else:
            custom = default_prefix
        mention = self.bot.user.mention if self.bot.user else "@Ally"
        await ctx.send(
            embed=fancy_embed(
                f"{E.PREFIX} Prefixes",
                f"**Server prefix:** `{custom}`\n**Mention prefix:** `{mention} <command>`\n**Default prefix:** `{default_prefix}`",
                badge=E.PREFIX,
                color=BRAND,
                author=ctx.author,
                fields=[
                    (f"{E.TOOLS} Examples", f"`{custom}help`\n`{mention} help`\n`{custom}ban @user spamming`", False),
                    (f"{E.GEAR} Change it", "Staff with **Manage Server** can use `setprefix <new>` or `resetprefix`.", False),
                ],
                footer="Ally Admin • prefixes",
            )
        )

    @commands.command(name="setprefix", help="Set a custom command prefix for this server.", usage="setprefix <prefix>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def setprefix(self, ctx: commands.Context, prefix: str) -> None:
        prefix = prefix.strip()
        if not 1 <= len(prefix) <= 5 or any(ch.isspace() for ch in prefix) or "<@" in prefix:
            return await ctx.send(embed=error_embed("Invalid prefix", "Use 1–5 characters with no spaces or mentions. Example: `setprefix ?`"))
        setter = getattr(self.bot, "set_guild_prefix", None)
        if setter is None:
            return await ctx.send(embed=error_embed("Unsupported", "This bot build doesn't support per-server prefixes."))
        setter(ctx.guild.id, prefix)
        await ctx.send(
            embed=fancy_embed(
                "Server prefix updated",
                f"Commands now use `{prefix}` in **{ctx.guild.name}**.\nTry `{prefix}help` or `{prefix}ping`.",
                badge=E.PREFIX,
                color=EMERALD,
                author=ctx.author,
                fields=[(f"{E.INFO} Mention commands", "`@Ally help` keeps working regardless of prefix.", False)],
                footer="Ally Admin • setprefix",
            )
        )

    @commands.command(name="resetprefix", help="Reset this server's prefix to the default.", usage="resetprefix")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def resetprefix(self, ctx: commands.Context) -> None:
        resetter = getattr(self.bot, "reset_guild_prefix", None)
        if resetter is None:
            return await ctx.send(embed=error_embed("Unsupported", "This bot build doesn't support per-server prefixes."))
        resetter(ctx.guild.id)
        default_prefix = getattr(self.bot, "prefix", "!")
        await ctx.send(
            embed=fancy_embed(
                "Prefix reset",
                f"The server prefix is back to the default: `{default_prefix}`.",
                badge=E.REFRESH,
                color=OCEAN,
                author=ctx.author,
                footer="Ally Admin • resetprefix",
            )
        )

    # =====================================================================
    # Autoroles
    # =====================================================================
    def _autoroles(self, guild_id: int) -> list[int]:
        store = load_json(AUTOROLE_KEY, {})
        roles = store.get(str(guild_id), [])
        return [int(r) for r in roles] if isinstance(roles, list) else []

    def _save_autoroles(self, guild_id: int, role_ids: list[int]) -> None:
        store = load_json(AUTOROLE_KEY, {})
        store[str(guild_id)] = role_ids
        save_json(AUTOROLE_KEY, store)

    def _autorole_embed(self, guild: discord.Guild) -> discord.Embed:
        role_ids = self._autoroles(guild.id)
        roles = [guild.get_role(rid) for rid in role_ids]
        mention = " ".join(r.mention for r in roles if r is not None) or "No autoroles configured."
        return fancy_embed(
            f"{E.ROLE} Autoroles ({len(role_ids)})",
            f"New members automatically receive:\n{mention}",
            badge=E.ROLE,
            color=VIOLET,
            thumbnail=guild.icon,
            fields=[
                ("Commands", "`autorole add <role>` • `autorole remove <role>`\n`autorole list` • `autorole reset`", False),
            ],
            footer="Ally Admin • autorole",
        )

    @commands.group(name="autorole", aliases=["autoroles"], help="Automatically give roles to new members.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def autorole(self, ctx: commands.Context) -> None:
        await ctx.send(embed=self._autorole_embed(ctx.guild))

    @autorole.command(name="add", help="Add a role to the autorole list.", usage="autorole add <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def autorole_add(self, ctx: commands.Context, *, role: discord.Role) -> None:
        if role.is_default() or role.managed:
            return await ctx.send(embed=error_embed("Invalid role", "That role can't be assigned automatically."))
        if role >= ctx.guild.me.top_role:
            return await ctx.send(embed=error_embed("Role too high", f"My highest role is not above **{role.name}**."))
        if isinstance(ctx.author, discord.Member) and ctx.author.id != ctx.guild.owner_id and ctx.author.top_role <= role:
            return await ctx.send(embed=error_embed("Role too high", f"Your highest role is not above **{role.name}**."))
        role_ids = self._autoroles(ctx.guild.id)
        if role.id in role_ids:
            return await ctx.send(embed=error_embed("Already added", f"{role.mention} is already an autorole."))
        if len(role_ids) >= 10:
            return await ctx.send(embed=error_embed("Limit reached", "You can configure up to **10** autoroles."))
        role_ids.append(role.id)
        self._save_autoroles(ctx.guild.id, role_ids)
        await ctx.send(embed=fancy_embed("Autorole added", f"New members will receive {role.mention}.", badge=E.ROLE, color=EMERALD, author=ctx.author, fields=[(f"{E.LIST} Total", f"`{len(role_ids)}/10`", True)], footer="Ally Admin • autorole"))

    @autorole.command(name="remove", help="Remove a role from the autorole list.", usage="autorole remove <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def autorole_remove(self, ctx: commands.Context, *, role: discord.Role) -> None:
        role_ids = self._autoroles(ctx.guild.id)
        if role.id not in role_ids:
            return await ctx.send(embed=error_embed("Not configured", f"{role.mention} isn't an autorole."))
        role_ids.remove(role.id)
        self._save_autoroles(ctx.guild.id, role_ids)
        await ctx.send(embed=fancy_embed("Autorole removed", f"New members will no longer receive {role.mention}.", badge=E.TRASH, color=AMBER, author=ctx.author, footer="Ally Admin • autorole"))

    @autorole.command(name="list", help="List all configured autoroles.", usage="autorole list")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def autorole_list(self, ctx: commands.Context) -> None:
        await ctx.send(embed=self._autorole_embed(ctx.guild))

    @autorole.command(name="reset", help="Remove all autoroles for this server.", usage="autorole reset")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def autorole_reset(self, ctx: commands.Context) -> None:
        if not self._autoroles(ctx.guild.id):
            return await ctx.send(embed=error_embed("Nothing to reset", "No autoroles are configured."))
        self._save_autoroles(ctx.guild.id, [])
        await ctx.send(embed=fancy_embed("Autoroles cleared", "New members will no longer receive automatic roles.", badge=E.TRASH, color=BRAND, author=ctx.author, footer="Ally Admin • autorole"))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if member.bot:
            return
        role_ids = self._autoroles(member.guild.id)
        if not role_ids:
            return
        roles = []
        me = member.guild.me
        for rid in role_ids[:10]:
            role = member.guild.get_role(rid)
            if role is not None and not role.managed and role < me.top_role:
                roles.append(role)
        if not roles:
            return
        try:
            await member.add_roles(*roles, reason="Ally autorole")
        except (discord.Forbidden, discord.HTTPException):
            pass

    # =====================================================================
    # Announcements and channel controls
    # =====================================================================
    @commands.command(name="announce", help="Post a rich announcement embed in a channel.", usage="announce <#channel> <title> | <text>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(send_messages=True, embed_links=True)
    async def announce(self, ctx: commands.Context, channel: discord.TextChannel, *, content: str) -> None:
        if "|" not in content:
            return await ctx.send(embed=error_embed("Format", "Use `announce #channel <title> | <text>`."))
        title, text = (part.strip() for part in content.split("|", 1))
        if not title or not text:
            return await ctx.send(embed=error_embed("Missing content", "Both a title and announcement text are required."))
        embed = fancy_embed(
            title,
            text,
            badge=E.MEGAPHONE,
            color=gradient_color(title + str(ctx.guild.id)),
            author=ctx.author,
            thumbnail=ctx.guild.icon,
            fields=[(f"{E.SERVERS} Server", ctx.guild.name, True), (f"{E.MEGAPHONE} Posted in", channel.mention, True)],
            footer=f"{ctx.guild.name} Announcements",
        )
        try:
            message = await channel.send(embed=embed)
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't send messages in {channel.mention}."))
        await ctx.send(
            embed=fancy_embed(
                "Announcement posted",
                f"Your announcement is live in {channel.mention}.\n[Jump to announcement]({message.jump_url})",
                badge=E.TICK,
                color=EMERALD,
                author=ctx.author,
                footer="Ally Admin • announce",
            )
        )

    @commands.command(name="nickname", aliases=["nick"], help="Change or reset a member's nickname.", usage="nickname <member> [name]")
    @commands.guild_only()
    @commands.has_permissions(manage_nicknames=True)
    @commands.bot_has_permissions(manage_nicknames=True)
    async def nickname(self, ctx: commands.Context, member: discord.Member, *, name: str | None = None) -> None:
        if member.id == ctx.guild.owner_id and ctx.author.id != ctx.guild.owner_id:
            return await ctx.send(embed=error_embed("Can't rename owner", "Only the server owner can change their own nickname."))
        if member.id != ctx.author.id and member.top_role >= ctx.guild.me.top_role:
            return await ctx.send(embed=error_embed("Role too high", f"I can't edit **{member.display_name}**'s nickname because their top role is not below mine."))
        new_nick = (name or "").strip() or None
        if new_nick and len(new_nick) > 32:
            return await ctx.send(embed=error_embed("Too long", "Nicknames can be at most **32** characters."))
        try:
            await member.edit(nick=new_nick, reason=f"{ctx.author} ({ctx.author.id}): nickname change")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't change that member's nickname."))
        await ctx.send(
            embed=fancy_embed(
                "Nickname updated",
                f"**{member}**'s nickname is now `{new_nick}`." if new_nick else f"Reset **{member}**'s nickname.",
                badge=E.PEN,
                color=CYAN,
                author=ctx.author,
                target=member,
                footer="Ally Admin • nickname",
            )
        )

    @commands.command(name="rolecolor", aliases=["rolecolour"], help="Set or reset a role's colour.", usage="rolecolor <role> <#hex|reset>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolecolor(self, ctx: commands.Context, role: discord.Role, value: str) -> None:
        if role.is_default() or role.managed:
            return await ctx.send(embed=error_embed("Can't edit role", "That role can't be edited manually."))
        if role >= ctx.guild.me.top_role:
            return await ctx.send(embed=error_embed("Role too high", f"My highest role is not above **{role.name}**."))
        if value.lower() in {"reset", "none", "default"}:
            colour = discord.Colour.default()
            label = "default"
        else:
            parsed = parse_color(value)
            if parsed is None:
                return await ctx.send(embed=error_embed("Invalid colour", "Use a hex colour like `#FF66CC` or `reset`."))
            colour = discord.Colour(parsed)
            label = f"`#{parsed:06X}`"
        try:
            await role.edit(colour=colour, reason=f"{ctx.author} ({ctx.author.id}): role colour")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't edit that role."))
        await ctx.send(
            embed=fancy_embed(
                "Role colour updated",
                f"{role.mention} colour set to {label}.",
                badge=E.WAND,
                color=colour.value or BRAND,
                author=ctx.author,
                fields=[(f"{E.ROLE} Role", role.mention, True), (f"{E.GOLD} Colour", label, True)],
                footer="Ally Admin • rolecolor",
            )
        )

    @commands.command(name="emojiadd", help="Copy a custom emoji into this server.", usage="emojiadd <emoji> [name]")
    @commands.guild_only()
    @commands.has_permissions(manage_expressions=True)
    @commands.bot_has_permissions(manage_expressions=True)
    async def emojiadd(self, ctx: commands.Context, emoji: str, name: str | None = None) -> None:
        match = EMOJI_RE.fullmatch(emoji.strip())
        if not match:
            return await ctx.send(embed=error_embed("Invalid emoji", "Provide a custom emoji like `<:party:123456789012345678>` or `<a:spin:123456789012345678>`."))
        animated, emoji_name, emoji_id = match.group(1) == "a", match.group(2), match.group(3)
        final_name = (name or emoji_name).strip()
        if not re.fullmatch(r"[a-zA-Z0-9_]{2,32}", final_name):
            return await ctx.send(embed=error_embed("Invalid name", "Emoji names must be 2–32 letters, numbers or underscores."))
        if len(ctx.guild.emojis) >= ctx.guild.emoji_limit:
            return await ctx.send(embed=error_embed("Emoji slots full", f"This server already has **{ctx.guild.emoji_limit}** emojis."))
        # Check whether this emoji already exists here.
        if any(e.id == int(emoji_id) for e in ctx.guild.emojis):
            return await ctx.send(embed=error_embed("Already added", f"This server already has `:{emoji_name}:`."))
        url = f"https://cdn.discordapp.com/emojis/{emoji_id}.{'gif' if animated else 'png'}?size=128"
        data: bytes
        session = getattr(self.bot, "session", None)
        temporary = session is None
        if session is None:
            session = aiohttp.ClientSession()
        try:
            async with session.get(url, headers={"User-Agent": USER_AGENT}) as resp:
                if resp.status != 200:
                    return await ctx.send(embed=error_embed("Download failed", f"Discord returned HTTP **{resp.status}** for that emoji."))
                data = await resp.read()
        except (aiohttp.ClientError, TimeoutError):
            return await ctx.send(embed=error_embed("Download failed", "I couldn't download that emoji right now."))
        finally:
            if temporary:
                await session.close()
        if len(data) > 256 * 1024:
            return await ctx.send(embed=error_embed("File too large", "Emojis must be under **256 KB**."))
        try:
            created = await ctx.guild.create_custom_emoji(name=final_name, image=data, reason=f"Emoji copied by {ctx.author} ({ctx.author.id})")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I need **Manage Expressions** to add emojis."))
        except discord.HTTPException as exc:
            return await ctx.send(embed=error_embed("Couldn't add emoji", truncate(str(exc), 300)))
        await ctx.send(
            embed=fancy_embed(
                "Emoji added",
                f"Added {created} as `:{created.name}:`.",
                badge=E.EMOJI,
                color=EMERALD,
                author=ctx.author,
                thumbnail=created.url,
                fields=[(f"{E.ID} ID", f"`{created.id}`", True), (f"{E.SPARKLE} Animated", "Yes" if created.animated else "No", True)],
                footer="Ally Admin • emojiadd",
            )
        )

    @commands.command(name="createinvite", aliases=["invitecreate"], help="Create an invite for the current channel.", usage="createinvite [uses] [duration]")
    @commands.guild_only()
    @commands.has_permissions(create_instant_invite=True)
    @commands.bot_has_permissions(create_instant_invite=True)
    async def createinvite(self, ctx: commands.Context, uses: int = 0, duration: str = "0") -> None:
        if uses < 0 or uses > 100:
            return await ctx.send(embed=error_embed("Invalid uses", "Uses must be between **0** (unlimited) and **100**."))
        max_age = 0
        if duration not in {"0", "never"}:
            delta = parse_duration(duration)
            if delta is None:
                return await ctx.send(embed=error_embed("Invalid duration", "Use `30m`, `1h`, `1d` or `0` for never."))
            max_age = max(1, min(int(delta.total_seconds()), 604800))
        try:
            invite = await ctx.channel.create_invite(max_uses=uses, max_age=max_age, reason=f"Invite created by {ctx.author} ({ctx.author.id})")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I need **Create Invite** in this channel."))
        await ctx.send(
            embed=fancy_embed(
                f"{E.LINK} Invite created",
                f"**{invite.url}**\nReact/DM this link to invite people to **{ctx.guild.name}**.",
                badge=E.LINK,
                color=OCEAN,
                author=ctx.author,
                fields=[
                    (f"{E.CHANNEL} Channel", ctx.channel.mention, True),
                    (f"{E.USERS} Max uses", f"`{uses or '∞'}`", True),
                    (f"{E.CLOCK} Expires", f"<t:{int(invite.expires_at.timestamp())}:R>" if invite.expires_at else "Never", True),
                ],
                footer="Ally Admin • createinvite",
            )
        )

    @commands.command(name="topic", help="Set or clear the current channel's topic.", usage="topic <text|clear>")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def topic(self, ctx: commands.Context, *, text: str) -> None:
        channel = ctx.channel
        if not isinstance(channel, discord.TextChannel):
            return await ctx.send(embed=error_embed("Unsupported channel", "Topics only work on text channels."))
        new_topic = None if text.lower().strip() in {"clear", "none", "reset"} else text.strip()[:1024]
        try:
            await channel.edit(topic=new_topic, reason=f"{ctx.author} ({ctx.author.id}): topic update")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't edit this channel's topic."))
        await ctx.send(
            embed=fancy_embed(
                "Channel topic updated",
                f"> {truncate(new_topic, 500)}" if new_topic else "The channel topic is now empty.",
                badge=E.PEN,
                color=CYAN,
                author=ctx.author,
                fields=[(f"{E.CHANNEL} Channel", channel.mention, True)],
                footer="Ally Admin • topic",
            )
        )

    @commands.command(name="channelname", help="Rename the current channel.", usage="channelname <new name>")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def channelname(self, ctx: commands.Context, *, name: str) -> None:
        channel = ctx.channel
        if not isinstance(channel, discord.TextChannel):
            return await ctx.send(embed=error_embed("Unsupported channel", "Renaming works on text channels here."))
        clean = re.sub(r"\s+", "-", name.strip().lower())
        if not 1 <= len(clean) <= 100:
            return await ctx.send(embed=error_embed("Invalid name", "Channel names must be 1–100 characters."))
        old = channel.name
        try:
            await channel.edit(name=clean, reason=f"{ctx.author} ({ctx.author.id}): channel renamed")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", "I can't rename this channel."))
        except discord.HTTPException as exc:
            return await ctx.send(embed=error_embed("Rename failed", truncate(str(exc), 300)))
        await ctx.send(embed=fancy_embed("Channel renamed", f"`{old}` → `{clean}`", badge=E.TAG, color=VIOLET, author=ctx.author, footer="Ally Admin • channelname"))

    @commands.command(name="serverconfig", help="Overview of every configured system in this server.", usage="serverconfig")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def serverconfig(self, ctx: commands.Context) -> None:
        gid = ctx.guild.id
        g = ctx.guild

        def channel_mention(channel_id: object) -> str:
            try:
                ch = g.get_channel(int(channel_id)) if channel_id else None
            except (TypeError, ValueError):
                ch = None
            return ch.mention if ch else "Not set"

        prefix = self.bot.guild_prefix(gid) if hasattr(self.bot, "guild_prefix") else getattr(self.bot, "prefix", "!")
        welcome = load_json("welcome", {}).get(str(gid), {})
        modlog = load_json("modlog", {}).get(str(gid))
        starboard = load_json("starboard", {}).get(str(gid), {})
        suggestions = load_json("suggestions", {}).get(str(gid), {})
        counting = load_json("counting", {}).get(str(gid), {})
        birthdays = load_json("birthdays", {}).get(str(gid), {})
        level_roles = load_json("level_roles", {}).get(str(gid), {})
        tags = load_json("tags", {}).get(str(gid), {})
        autoroles = self._autoroles(gid)
        embed = fancy_embed(
            f"{E.GEAR} Server configuration — {g.name}",
            "A quick readout of everything Ally has stored for this server.",
            badge=E.GEAR,
            color=gradient_color(gid),
            author=ctx.author,
            thumbnail=g.icon,
            fields=[
                (f"{E.PREFIX} Prefix", f"`{prefix}`", True),
                (f"{E.ROLE} Autoroles", f"`{len(autoroles)}` role(s)", True),
                (f"{E.TAG} Tags", f"`{len(tags)}` tag(s)", True),
                (f"{E.WELCOME} Welcome", f"Channel: {channel_mention(welcome.get('channel_id'))}\nEnabled: **{'Yes' if welcome.get('enabled', bool(welcome.get('channel_id'))) and welcome.get('channel_id') else 'No'}**", True),
                (f"{E.CASE} ModLog", channel_mention(modlog), True),
                (f"{E.STAR} Starboard", f"Channel: {channel_mention(starboard.get('channel_id'))}\nThreshold: `{starboard.get('threshold', 3)}`", True),
                (f"{E.SUGGESTION} Suggestions", channel_mention(suggestions.get('channel_id')), True),
                (f"{E.INFINITY} Counting", channel_mention(counting.get('channel_id')), True),
                (f"{E.GIFT} Birthdays", channel_mention(birthdays.get('channel_id')), True),
                (f"{E.LEVEL} Level roles", f"`{len(level_roles)}` configured", True),
            ],
            footer=f"Ally Admin • serverconfig • prefix {prefix}help",
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Admin(bot))
