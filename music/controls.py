"""Voice permission + control checks shared by commands and buttons."""

from __future__ import annotations

from typing import Any

import discord

from music.errors import MusicPermission, MusicUnavailable
from music.state import GuildMusicState


def user_voice_channel(member: discord.abc.Messageable | discord.Member | Any) -> discord.VoiceChannel | None:
    voice = getattr(member, "voice", None)
    return voice.channel if voice and voice.channel else None


def bot_voice_client(guild: discord.Guild) -> discord.VoiceClient | None:
    vc = getattr(guild, "voice_client", None)
    return vc if vc and vc.is_connected() else None


def can_join(ctx: Any) -> discord.VoiceChannel:
    """Where would the user like Ally to play? Raises explainable errors."""
    channel = user_voice_channel(ctx.author)
    if channel is None:
        raise MusicUnavailable("Join a voice channel first, then use the command again.")
    me = ctx.guild.me
    permissions = channel.permissions_for(me)
    if not permissions.connect:
        raise MusicUnavailable(f"I can't connect to **{channel.name}** — missing **Connect** permission.")
    if not permissions.speak:
        raise MusicUnavailable(f"I can't speak in **{channel.name}** — missing **Speak** permission.")
    return channel


def can_control(member: discord.Member, state: GuildMusicState, *, current_track: Any = None, bot_in_vc: bool = True) -> bool:
    """DJ role / manage-server / bot owner / same voice channel / track requester."""
    if member.guild_permissions.manage_guild:
        return True
    owner_id = getattr(getattr(member, "guild", None), "owner_id", 0)
    if owner_id and member.id == owner_id:
        return True
    if state.dj_role_id and any(role.id == state.dj_role_id for role in member.roles):
        return True
    if current_track is not None and getattr(current_track, "requested_by", 0) == member.id:
        return True
    if bot_in_vc:
        bot_channel = user_voice_channel(member)
        return bot_channel is not None and bot_channel.id == _bot_channel_id(member)
    return False


def _bot_channel_id(member: discord.Member) -> int:
    voice = getattr(member.guild, "voice_client", None)
    if voice and voice.channel:
        return voice.channel.id
    return -1


def require_control(ctx: Any, state: GuildMusicState, *, current_track: Any = None) -> None:
    if can_control(ctx.author, state, current_track=current_track):
        return
    raise MusicPermission(
        "You can't control playback — be in my voice channel, have the **DJ** role "
        "(set with `!dj @role`), or **Manage Server**."
    )


def require_same_channel(ctx: Any) -> None:
    mine = user_voice_channel(ctx.author)
    vc = bot_voice_client(ctx.guild) if ctx.guild else None
    if vc is None or vc.channel is None:
        raise MusicUnavailable("I'm not connected to a voice channel here.")
    if mine is None or mine.id != vc.channel.id:
        raise MusicPermission(f"You need to join **{vc.channel.name}** to control the music.")