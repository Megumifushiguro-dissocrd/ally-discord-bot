"""Starboard: pin the best messages to a highlight channel when they get enough stars."""

from __future__ import annotations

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
    gradient_color,
    make_embed,
    truncate,
)

STARBOARD_KEY = "starboard"


class Starboard(commands.Cog, name="Starboard"):
    """Highlight messages that receive enough star reactions."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _config(self, guild_id: int) -> dict:
        store = load_json(STARBOARD_KEY, {})
        config = store.get(str(guild_id), {})
        return config if isinstance(config, dict) else {}

    def _save(self, guild_id: int, config: dict) -> None:
        store = load_json(STARBOARD_KEY, {})
        store[str(guild_id)] = config
        save_json(STARBOARD_KEY, store)

    def _settings_embed(self, guild: discord.Guild) -> discord.Embed:
        config = self._config(guild.id)
        channel = guild.get_channel(int(config.get("channel_id", 0))) if config.get("channel_id") else None
        ignored = [f"<#{cid}>" for cid in config.get("ignored", []) if guild.get_channel(int(cid))]
        return fancy_embed(
            "Starboard settings",
            "Messages that reach the star threshold are posted to the starboard channel.",
            badge=E.STAR,
            color=GOLD,
            thumbnail=guild.icon,
            fields=[
                (f"{E.CHANNEL} Channel", channel.mention if channel else "Not configured — use `starboard setup #channel`", True),
                (f"{E.STAR} Emoji", f"`{config.get('emoji', '⭐')}`", True),
                (f"{E.TARGET} Threshold", f"`{config.get('threshold', 3)}` reactions", True),
                (f"{E.EYE_OFF} Ignored channels", " ".join(ignored) or "None", False),
                (f"{E.CHART} Highlighted posts", f"`{len(config.get('posts', {}))}`", True),
                (f"{E.TOOLS} Commands", "`starboard setup <#channel> [threshold]`\n`starboard threshold <n>` • `starboard emoji <emoji>`\n`starboard ignore <#channel>` • `starboard unignore <#channel>`\n`starboard disable` • `starboard status`", False),
            ],
            footer="Ally Starboard",
        )

    @commands.group(name="starboard", help="Configure the starboard highlight channel.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard(self, ctx: commands.Context) -> None:
        await ctx.send(embed=self._settings_embed(ctx.guild))

    @starboard.command(name="status", help="Show the current starboard configuration.", usage="starboard status")
    @commands.guild_only()
    async def starboard_status(self, ctx: commands.Context) -> None:
        await ctx.send(embed=self._settings_embed(ctx.guild))

    @starboard.command(name="setup", help="Set the starboard channel and optional threshold.", usage="starboard setup <#channel> [threshold]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard_setup(self, ctx: commands.Context, channel: discord.TextChannel, threshold: int = 3) -> None:
        threshold = max(1, min(threshold, 25))
        config = self._config(ctx.guild.id)
        config["channel_id"] = channel.id
        config["threshold"] = threshold
        config.setdefault("emoji", "⭐")
        config.setdefault("ignored", [])
        config.setdefault("posts", {})
        self._save(ctx.guild.id, config)
        await ctx.send(
            embed=fancy_embed(
                "Starboard enabled",
                f"Messages with **{threshold}** {config['emoji']} reactions will be highlighted in {channel.mention}.",
                badge=E.STAR,
                color=OCEAN,
                author=ctx.author,
                fields=[(f"{E.CHANNEL} Channel", channel.mention, True), (f"{E.TARGET} Threshold", f"`{threshold}`", True)],
                footer="Ally Starboard • setup",
            )
        )
        try:
            await channel.send(embed=fancy_embed("Starboard is live", f"React with {config['emoji']} on a message to highlight it here once it reaches **{threshold}** reactions.", badge=E.STAR, color=GOLD, thumbnail=ctx.guild.icon, footer=f"{ctx.guild.name} Starboard"))
        except (discord.Forbidden, discord.HTTPException):
            pass

    @starboard.command(name="disable", help="Turn off the starboard for this server.", usage="starboard disable")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard_disable(self, ctx: commands.Context) -> None:
        config = self._config(ctx.guild.id)
        if not config:
            return await ctx.send(embed=error_embed("Not configured", "The starboard isn't configured."))
        config.pop("channel_id", None)
        self._save(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Starboard disabled", "New messages will no longer be highlighted.", badge=E.STAR, color=BRAND, author=ctx.author, footer="Ally Starboard"))

    @starboard.command(name="threshold", help="Change how many reactions are needed.", usage="starboard threshold <number>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard_threshold(self, ctx: commands.Context, threshold: int) -> None:
        threshold = max(1, min(threshold, 25))
        config = self._config(ctx.guild.id)
        config["threshold"] = threshold
        self._save(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Threshold updated", f"Messages now need **{threshold}** reactions to reach the starboard.", badge=E.TARGET, color=CYAN, author=ctx.author, fields=[(f"{E.STAR} Emoji", f"`{config.get('emoji', '⭐')}`", True)], footer="Ally Starboard"))

    @starboard.command(name="emoji", help="Change the reaction emoji used by the starboard.", usage="starboard emoji <emoji>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard_emoji(self, ctx: commands.Context, emoji: str) -> None:
        config = self._config(ctx.guild.id)
        config["emoji"] = emoji.strip()[:60]
        self._save(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Starboard emoji updated", f"The starboard now watches for {config['emoji']} reactions.", badge=E.STAR, color=VIOLET, author=ctx.author, footer="Ally Starboard"))

    @starboard.command(name="ignore", help="Ignore a channel from the starboard.", usage="starboard ignore <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard_ignore(self, ctx: commands.Context, channel: discord.TextChannel) -> None:
        config = self._config(ctx.guild.id)
        ignored = config.setdefault("ignored", [])
        if channel.id not in ignored:
            ignored.append(channel.id)
        self._save(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Channel ignored", f"{channel.mention} will not post to the starboard.", badge=E.EYE_OFF, color=BRAND, author=ctx.author, footer="Ally Starboard"))

    @starboard.command(name="unignore", help="Allow a channel to post to the starboard again.", usage="starboard unignore <#channel>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def starboard_unignore(self, ctx: commands.Context, channel: discord.TextChannel) -> None:
        config = self._config(ctx.guild.id)
        ignored = config.setdefault("ignored", [])
        if channel.id not in ignored:
            return await ctx.send(embed=error_embed("Not ignored", f"{channel.mention} isn't on the ignore list."))
        ignored.remove(channel.id)
        self._save(ctx.guild.id, config)
        await ctx.send(embed=fancy_embed("Channel unignored", f"{channel.mention} can post to the starboard again.", badge=E.EYE, color=OCEAN, author=ctx.author, footer="Ally Starboard"))

    # ---- listeners ---------------------------------------------------------
    def _matches_emoji(self, payload: discord.RawReactionActionEvent, wanted: str) -> bool:
        if wanted.startswith("<") and wanted.endswith(">"):
            return str(payload.emoji) == wanted or (payload.emoji.id is not None and str(payload.emoji.id) in wanted)
        return str(payload.emoji) == wanted

    async def _count_reactions(self, message: discord.Message, emoji_str: str) -> int:
        for reaction in message.reactions:
            if str(reaction.emoji) == emoji_str:
                return max(0, reaction.count - (1 if reaction.me else 0))
        return 0

    async def _remove_post(self, guild: discord.Guild, config: dict, message_id: int) -> None:
        board_channel = guild.get_channel(int(config.get("channel_id", 0)))
        post_id = (config.get("posts") or {}).get(str(message_id))
        if post_id and isinstance(board_channel, discord.TextChannel):
            try:
                post = await board_channel.fetch_message(int(post_id))
                await post.delete()
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
        (config.get("posts") or {}).pop(str(message_id), None)

    async def _handle(self, payload: discord.RawReactionActionEvent, added: bool) -> None:
        if payload.guild_id is None:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return
        config = self._config(guild.id)
        board_id = config.get("channel_id")
        if not board_id:
            return
        if payload.channel_id == int(board_id) or payload.channel_id in set(config.get("ignored", [])):
            return
        emoji_str = config.get("emoji", "⭐")
        if not self._matches_emoji(payload, emoji_str):
            return
        threshold = int(config.get("threshold", 3))
        channel = guild.get_channel(payload.channel_id)
        if not isinstance(channel, (discord.TextChannel, discord.Thread)):
            return
        try:
            message = await channel.fetch_message(payload.message_id)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            return
        if message.author.bot:
            return
        count = await self._count_reactions(message, emoji_str)
        posts = config.setdefault("posts", {})
        existing_id = posts.get(str(message.id))

        if added and count >= threshold and not existing_id:
            board_channel = guild.get_channel(int(board_id))
            if not isinstance(board_channel, discord.TextChannel):
                return
            jump = message.jump_url
            embed = fancy_embed(
                f"{E.STAR} {count} stars",
                truncate(message.content or "*No text content*", 3500),
                badge=E.STAR,
                color=GOLD if count < threshold * 2 else gradient_color(message.id),
                author=message.author,
                footer=f"Starboard • {discord.utils.format_dt(message.created_at, 'R')}",
            )
            if message.attachments:
                first = message.attachments[0]
                if first.content_type and first.content_type.startswith("image/"):
                    embed.set_image(url=first.url)
                embed.add_field(name=f"{E.LINK} Attachments", value="\n".join(f"[{a.filename}]({a.url})" for a in message.attachments[:5]), inline=False)
            embed.add_field(name=f"{E.LINK} Original", value=f"[Jump to message]({jump}) in {channel.mention}", inline=False)
            try:
                post = await board_channel.send(content=f"{emoji_str} **{count}** • {channel.mention}", embed=embed)
                posts[str(message.id)] = post.id
                self._save(guild.id, config)
            except (discord.Forbidden, discord.HTTPException):
                pass
        elif existing_id and count < threshold:
            await self._remove_post(guild, config, message.id)
            self._save(guild.id, config)
        elif existing_id and added:
            board_channel = guild.get_channel(int(board_id))
            if isinstance(board_channel, discord.TextChannel):
                try:
                    post = await board_channel.fetch_message(int(existing_id))
                    embed = post.embeds[0] if post.embeds else discord.Embed(description=truncate(message.content or "", 3500))
                    embed.title = f"{E.STAR} {count} stars"
                    embed.set_footer(text=f"Starboard • {discord.utils.format_dt(message.created_at, 'R')}")
                    await post.edit(content=f"{emoji_str} **{count}** • {channel.mention}", embed=embed)
                except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                    pass

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        await self._handle(payload, True)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent) -> None:
        await self._handle(payload, False)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Starboard(bot))
