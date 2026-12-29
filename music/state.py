"""Per-guild music settings persisted in data/music.json."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from storage import load_json, save_json

MUSIC_KEY = "music"


@dataclass
class GuildMusicState:
    guild_id: int = 0
    text_channel_id: int = 0
    dj_role_id: int = 0
    twentyfour_seven: bool = False
    autoplay: bool = False
    enhance: str = "soft"
    kbps: int = 0  # 0 = auto (follow the voice channel bitrate)
    volume: int = 100

    def to_dict(self) -> dict[str, Any]:
        return {
            "text_channel_id": self.text_channel_id,
            "dj_role_id": self.dj_role_id,
            "twentyfour_seven": self.twentyfour_seven,
            "autoplay": self.autoplay,
            "enhance": self.enhance,
            "kbps": self.kbps,
            "volume": self.volume,
        }


def _store() -> dict[str, Any]:
    data = load_json(MUSIC_KEY, {})
    return data if isinstance(data, dict) else {}


def load_state(guild_id: int) -> GuildMusicState:
    raw = _store().get(str(guild_id)) or {}
    if not isinstance(raw, dict):
        raw = {}
    state = GuildMusicState(guild_id=guild_id)
    state.text_channel_id = int(raw.get("text_channel_id") or 0)
    state.dj_role_id = int(raw.get("dj_role_id") or 0)
    state.twentyfour_seven = bool(raw.get("twentyfour_seven"))
    state.autoplay = bool(raw.get("autoplay"))
    state.enhance = str(raw.get("enhance") or "soft")
    state.kbps = int(raw.get("kbps") or 0)
    state.volume = int(raw.get("volume") or 100)
    return state


def save_state(state: GuildMusicState) -> None:
    store = _store()
    store[str(state.guild_id)] = state.to_dict()
    save_json(MUSIC_KEY, store)


def update(guild_id: int, **fields: Any) -> GuildMusicState:
    state = load_state(guild_id)
    for key, value in fields.items():
        if hasattr(state, key):
            setattr(state, key, value)
    save_state(state)
    return state