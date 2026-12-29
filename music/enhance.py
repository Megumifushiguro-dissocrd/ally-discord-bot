"""Enhancement presets — ffmpeg audio filter chains applied before opus encoding.

`!enhance <preset>` picks one; the filter chain is injected into the encoder so
every track is "enhanced, then played" in a single ffmpeg pass.
"""

from __future__ import annotations

PRESETS: dict[str, str] = {
    # name: (description, ffmpeg -af chain)
    "none": ("Plain playback — no processing", ""),
    "soft": ("Gentle loudness normalisation (recommended)", "loudnorm=I=-16:TP=-1.5:LRA=11"),
    "loud": ("Club-loud normalisation", "loudnorm=I=-9:TP=-1.0:LRA=9"),
    "bass": ("Bass boost + soft normalise", "bass=g=6:f=110,loudnorm=I=-15:TP=-1.5:LRA=12"),
    "nightcore": ("Sped-up nightcore pitch", "asetrate=48000*1.25,aresample=48000"),
    "vapor": ("Dreamy echo + vibrato", "aecho=0.8:0.7:60:0.4,vibrato=f=6:d=0.15"),
    "crystal": ("Noise gate + clarity lift", "afftdn=nf=-25,treble=g=3:f=8000"),
}

DEFAULT_PRESET = "soft"


def preset_names() -> list[str]:
    return list(PRESETS)


def describe(name: str) -> str:
    entry = PRESETS.get(name)
    return entry[1] if entry else "Unknown preset"


def normalize(name: str) -> str:
    name = (name or "").strip().lower()
    return name if name in PRESETS else DEFAULT_PRESET


def filter_chain(name: str, volume_pct: int = 100) -> str:
    """Build the full -af chain: enhancement preset first, then volume gain."""
    parts: list[str] = []
    chain = PRESETS.get(normalize(name), ("", ""))[1]
    if chain:
        parts.append(chain)
    if volume_pct != 100:
        gain = max(0.0, min(2.0, volume_pct / 100.0))
        parts.append(f"volume={gain:.2f}")
    return ",".join(parts)


def is_valid(name: str) -> bool:
    return (name or "").strip().lower() in PRESETS