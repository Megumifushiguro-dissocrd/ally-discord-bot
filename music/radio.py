"""Internet radio: built-in station list + any user-supplied stream URL.

Radio streams play live through ffmpeg → opus at the VC-matched bitrate
(no download, no enhancement — streams are already mixed).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from music.models import Track

# Public, generally reachable streams (SomaFM etc.). Servers can always add
# their own via `!radio <url>` — no config needed.
STATIONS: dict[str, str] = {
    "groovesalad": "https://ice1.somafm.com/groovesalad-128-mp3",
    "dronezone": "https://ice1.somafm.com/dronezone-128-mp3",
    "spacestation": "https://ice1.somafm.com/spacestation-128-mp3",
    "defcon": "https://ice1.somafm.com/defcon-128-mp3",
    "fluid": "https://ice1.somafm.com/fluid-128-mp3",
    "lush": "https://ice1.somafm.com/lush-128-mp3",
    "thecave": "https://ice1.somafm.com/thecave-128-mp3",
    "metal": "https://ice1.somafm.com/metal-128-mp3",
}


@dataclass
class StationInfo:
    name: str
    url: str


def station_names() -> list[str]:
    return sorted(STATIONS)


def resolve(query: str) -> Track | None:
    """Resolve a station name or a direct stream URL into a Track."""
    query = (query or "").strip()
    if not query:
        return None
    lowered = query.lower()
    if lowered in STATIONS:
        return Track(title=f"📻 {lowered.title()} Radio", url=STATIONS[lowered], source="radio", duration=0)
    compact = re.sub(r"[\s\-_]", "", lowered)
    for name, url in STATIONS.items():
        name_compact = re.sub(r"[\s\-_]", "", name)
        if compact == name_compact or compact == name_compact + "radio" or compact == name_compact + "fm":
            return Track(title=f"📻 {name.title()} Radio", url=url, source="radio", duration=0)
    if lowered.startswith(("http://", "https://")):
        title = query.split("/")[-1][:60] or "Radio stream"
        return Track(title=f"📻 {title}", url=query, source="radio", duration=0)
    return None


def is_station(query: str) -> bool:
    return resolve(query) is not None