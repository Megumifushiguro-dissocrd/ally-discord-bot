# Music — YouTube → .opus at voice-channel bitrate

**Made by Neel Madanlal.**

Ally's music system follows the exact pipeline requested:

```
1. REQUEST   yt-dlp fetches the song from YouTube (bestaudio, opus preferred)
2. KBPS      the encode bitrate is set from the VOICE CHANNEL's bitrate
             (auto mode: 64 kbps VC → 64 kbps opus; clamped 24–384)
3. ENHANCE   ffmpeg filter chain runs in the same pass
             (soft / loud / bass / nightcore / vapor / crystal / none)
4. PLAY      discord.py 2.7 FFmpegOpusAudio streams it over davey-encrypted voice
```

## Stack

| Piece | Role |
|---|---|
| `discord.py[voice]>=2.7` | Voice client, `FFmpegOpusAudio`, `play(after=...)` |
| `davey>=0.1.7,<0.2` | Discord voice encryption (DAVE protocol) — used automatically by discord.py |
| `yt-dlp` | YouTube search + audio download |
| `imageio-ffmpeg` | Ships the ffmpeg binary (no system install needed) |
| `aiohttp` | Shared HTTP session |
| `psutil` | Host stats shown by `!allyinfo` |

`ffmpeg` is resolved by `music/ffmpeg.py`: `imageio_ffmpeg.get_ffmpeg_exe()` first, system `ffmpeg` second.

## Commands

| Command | What it does |
|---|---|
| `!play <song\|url\|station>` | Search (button picker) or play a direct URL/radio stream |
| `!join` / `!leave` (`!dc`) | Connect / disconnect |
| `!np` | Now-playing **v2 card** with ⏯ ⏭ 🔁 🔀 🧾 ⏹ buttons |
| `!pause` / `!resume` / `!skip` / `!stop` | Playback control (stop asks via ✅/❌ buttons) |
| `!queue` | Paginated queue with ◀ ▶ buttons |
| `!loop <off\|track\|queue>` | Loop modes |
| `!shuffle`, `!remove <n>`, `!clear`, `!volume <0-200>` | Queue & gain control |
| `!enhance <preset\|list>` | Enhancement presets (see below) |
| `!kbps <auto\|24-384>` | Bitrate: auto follows the VC; a fixed value locks it |
| `!radio <station\|list\|url>` | Internet radio (SomaFM stations built in + any stream URL) |
| `!notes <melody>` | Chiptune: `!notes C4:1 E4:1 G4:2` (pure-Python synth → opus) |
| `!autoplay <on\|off>` | Related-track radio when the queue drains |
| `!247 <on\|off>` | Stay connected permanently |
| `!dj <role\|off>` | Role allowed to control music |
| `!history`, `!musicconfig` | Recently played / full config panel |

## Enhancement presets

| Preset | Filter chain |
|---|---|
| `none` | passthrough (already-opus sources stream-copy — zero loss) |
| `soft` (default) | `loudnorm=I=-16:TP=-1.5:LRA=11` |
| `loud` | club-loud normalisation |
| `bass` | bass shelf + soft normalise |
| `nightcore` | `asetrate=48000*1.25` pitch/speed lift |
| `vapor` | echo + vibrato |
| `crystal` | noise gate + treble lift |

Volume (`!volume`) is applied as an encoding gain — it takes effect from the next
encoded track (pure-opus passthrough keeps the original level).

## Permissions & safety

- Players must be in Ally's voice channel, hold the **DJ** role, **Manage Server**, or own the server — the same rules guard every button.
- The bot joins `self_deaf=True` and never records anything; audio is streamed and cached only under `data/music_cache/` (gitignored).
- Idle disconnect after 5 minutes unless `247 on` or someone is listening.

## Buttons (Components v2)

The now-playing card, search picker, queue pager and confirm dialogs are all
`discord.ui.LayoutView` containers — see [COMPONENTS.md](COMPONENTS.md).