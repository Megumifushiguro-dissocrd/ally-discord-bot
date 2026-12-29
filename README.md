# Ally — AI Discord Bot

**Made by Neel Madanlal**

Ally is a multi-feature Discord bot with a six-provider AI brain, full music streaming, moderation, an in-Discord economy, casino games, fortune telling and 274 commands across 42 cogs — every one styled with rich gradient embeds and **Components v2 buttons**, usable by prefix **or** by @mention.

- **42 cogs · 274 commands** — one of the most feature-packed Discord bots you can self-host
- **Made by Neel Madanlal** — credit baked into every default embed footer
- **The AI Brain:** Gemini + **ChatGPT, Anthropic, Groq, OpenRouter, Kimi** keys in `brains.txt` with priority routing, per-key failover, response cache, conversation memory and safety filtering
- **Music done right:** YouTube → **.opus at your voice channel's bitrate** → enhancement filters → davey-encrypted playback, with button-controlled now-playing cards
- **AI everywhere:** chat by mention/reply/`!ask`, `@Ally task <request>` AI tasks with permission-checked execution, and 14 AI tool commands
- **Multi-key AI (`ai.txt`):** 4 endpoint blocks × 11 API-key slots with automatic rotation, failover and quota cooldowns — delete any slot you don't use
- **Editable personality (`systemprompt.txt`):** change how Ally talks without restarting
- **Mention commands:** `@Ally ban @user spamming` works exactly like `!ban @user spamming`
- **Economy & Casino:** wallets, banks, daily streaks, jobs, crime, robbing, blackjack with buttons, roulette and a fortune wheel
- **Clear failure messages:** when a limit or API error hits, Ally pings the user with an explicit *"AI API is not working"* embed
- Rotating presence (**Playing**, **Watching**, **Listening**, **Streaming**)
- One central emoji file (`emoji.py`) — every emoji in the bot lives there, swap in your own custom emoji IDs anytime

---

## Table of contents

- [What's new in 1.6.0](#whats-new-in-160)
- [What's new in 1.5.0](#whats-new-in-150)
- [Feature tour](#feature-tour)
- [Cogs at a glance](#cogs-at-a-glance)
- [Quick start](#quick-start)
- [Configuration](#configuration)
  - [`.env`](#env)
  - [`ai.txt` — endpoints & API keys](#aitxt--endpoints--api-keys)
  - [`systemprompt.txt` — personality](#systemprompttxt--personality)
- [AI guide](#ai-guide)
- [Economy guide](#economy-guide)
- [Casino guide](#casino-guide)
- [Oracle & AFK](#oracle--afk)
- [Mention commands](#mention-commands)
- [Project structure](#project-structure)
- [Running Ally](#running-ally)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Credits](#credits)

---

## What's new in 1.6.0

- **The AI Brain (`brain/`)** — six providers in one interface: **Gemini, ChatGPT (OpenAI), Anthropic (Claude), Groq, OpenRouter, Kimi (Moonshot)**. Put keys in `brains.txt` (provider sections × 11 slots + `Priority:` order), and Ally routes around dead/quota'd keys automatically. Response cache, per-user conversation memory and secret-redacting safety filtering included. `!brains` shows a live v2 panel with **Test keys** buttons.
- **Music (`music/` + 23 commands)** — the exact requested pipeline: **yt-dlp requests the song from YouTube → kbps set from the voice channel → ffmpeg enhancement (soft/loud/bass/nightcore/vapor/crystal) → discord.py 2.7 `FFmpegOpusAudio` over davey-encrypted voice**. Already-opus sources stream-copy with zero quality loss. Radio stations, autoplay mixes, chiptune `!notes`, 24/7 mode, DJ roles.
- **Components v2 UI** — now-playing cards, search pickers, queue pagers, confirmations, the brain panel, verification panels and tic-tac-toe all use discord.py 2.7's `LayoutView` containers with nested buttons (see [`docs/COMPONENTS.md`](docs/COMPONENTS.md)).
- **New cogs:** Verify (button verification), TicTacToe (3×3 button game), System (`!allyinfo` psutil host card), Brains (provider panel).
- **Stack upgraded:** `discord.py[voice]>=2.7` (2.7.1), `davey 0.1.7`, `yt-dlp`, `psutil`, `imageio-ffmpeg` (bundled ffmpeg — no system install).
- **Tests:** +23 offline tests for the brain and music stacks (44 total across four suites).

---

## What's new in 1.5.0

- **`ai.txt` multi-endpoint configuration** — up to 4 endpoints and 44 API keys with round-robin rotation; a quota-killed key is cooled down and the next one takes over automatically.
- **`systemprompt.txt`** — Ally's chat personality in a plain text file, hot-reloaded on the next message.
- **Website removed** — Ally is now a pure Discord bot: no dashboard process, fewer moving parts, lower resource usage.
- **4 new cogs:** Economy (14 commands), Casino (4), Oracle (5) and AFK (3).
- **Every emoji centralized** in `emoji.py` (😎 ❌ 😭 💀 👍 ✅ 🎰 …) — including reusable lists like `NUMBER_EMOJIS`, `SLOT_SYMBOLS` and `MEDALS`.
- **"Made by Neel Madanlal"** credited in the default embed footer, AI embeds and all docs.
- **240 commands total** (up from 214) and stronger tests for the AI config, rotation and system prompt.

---

## Feature tour

### AI
- **Chat** — mention Ally, reply to one of its messages, or use `!ask <question>`. Long answers split into styled embeds. Conversation memory keeps short-term context.
- **AI Tasks** — `@Ally task <plain English>` (alias `!aitask`): the AI plans ONE allowlisted action (ban, kick, timeout, warn, purge, slowmode, lock/unlock, roles, dm, say, poll…), Ally then re-checks real permissions and role hierarchy before executing, and mirrors moderation actions to the ModLog.
- **AI Tools (14)** — `summarize`, `translate`, `explain`, `rewrite`, `grammar`, `story`, `poem`, `slogan`, `namegen`, `recipe`, `idea`, `study`, `email`, `code`.
- **The AI Brain** — six providers (**Gemini, ChatGPT, Anthropic, Groq, OpenRouter, Kimi**) in `brains.txt` with priority routing, per-key failover, response cache and safety filtering. `!brains` opens a live v2 panel with Test-keys buttons.
- **Limits & failover** — per-user minute/daily limits, concurrency cap, retries, per-key quota cooldowns and clear "AI API is not working" pings.

### Music & Voice *(new in 1.6.0)*
- **The pipeline:** yt-dlp requests the song from YouTube (opus-preferred) → encode **kbps matched to your voice channel** → enhancement filters (soft/loud/bass/nightcore/vapor/crystal) → `FFmpegOpusAudio` playback over **davey-encrypted** voice (discord.py 2.7).
- **Button-controlled everything:** now-playing card (⏯ ⏭ 🔁 🔀 🧾 ⏹), numbered search picker, ◀ ▶ queue pager, ✅/❌ confirmations — all Components v2 containers.
- **More ways to play:** internet radio (built-in stations or any stream URL), autoplay related-track mixes, chiptune `!notes C4:1 E4:1`, 24/7 mode, DJ roles, idle auto-leave, `!kbps` override, per-server settings.

### Moderation & staff
- Ban / unban / banlist, kick, timeout / untimeout, warn system, purge, slowmode, AutoMod (invites + bad words).
- **ModPlus** — softban, auto-expiring tempban (+ background unban loop), massban, voice mute/deafen/move/disconnect, channel lock/hide.
- **ModLog** — configurable log channel, numbered cases, case lookup, private staff notes, snipe / editsnipe.
- **ServerTools** — serverstats, channelinfo, channelperms, roleinfo, emojis, stickers, boosts, invites, audit, newmembers and more.
- Hierarchy-safe everywhere: you can't target members above your top role, and Ally tells you exactly why.

### Community
- Welcome embeds, reaction roles, autoresponders, polls, reminders, tickets, giveaways (buttons + rerolls), tags, starboard.
- **Leveling** — XP per message, level-up cards, role rewards, rank/leaderboard/xp admin.
- **Community Systems** — suggestions with voting, to-do lists, birthdays with daily announcements, counting game.
- **Server Admin** — autoroles, announcements, nickname/rolecolor tools, invite creator, emoji add, server config overview, per-guild prefixes.

### Utility & info
- Ping, avatar, user/server/bot info, member profiles & bios, 21 tool commands (timestamps, encoders, hashing, colours, a strict-AST calculator, text toys like vaporwave/morse/mock).

### Fun
- 8ball, coinflip, dice, choose, plus **FunPlus (20)** — rps, slots, button trivia, rate, ship, compliments/roasts, jokes, quotes, facts, truth/dare, hug/pat/poke/highfive, fakeban, duel, button would-you-rather, achievement cards.

### Economy, Casino & Oracle *(new in 1.5.0)*
- **Economy** — wallets + banks, daily streaks, weekly bonus, jobs, crime, robbing, coinflips, slots, payments and a `richest` leaderboard. Admin commands to set/add/remove/reset balances.
- **Casino** — interactive **blackjack with Hit/Stand/Double buttons**, European roulette (red/black/green/odd/even/straight) and a fortune wheel. All bets play with economy coins; stats tracked per member.
- **Oracle** — tarot readings (22 Major Arcana), daily horoscopes, love compatibility, predictions and aura colours.
- **AFK** — set an away reason, get auto-replied when people ping you, auto-clears when you return.

---

## Cogs at a glance

| Section | Cog | Commands |
|---|---|---|
| AI Chat | `AI` | 1 |
| AI Tasks | `AITasks` | 1 |
| AI Tools | `AITools` | 14 |
| Ban | `Ban` | 3 |
| Kick | `Kick` | 1 |
| Timeout | `Timeout` | 2 |
| Warnings | `Warn` | 4 |
| Purge & Slowmode | `Purge` | 2 |
| AutoMod | `AutoMod` | 3 |
| Advanced Moderation | `ModPlus` | 14 |
| Moderation Log & Cases | `ModLog` | 11 |
| Direct Messages | `DM` | 1 |
| Welcome | `Welcome` | 4 |
| AutoResponder | `AutoResponder` | 2 |
| Polls | `Poll` | 1 |
| Reminders | `Reminders` | 2 |
| Reaction Roles | `ReactionRoles` | 2 |
| Giveaways | `Giveaways` | 3 |
| Tickets | `Tickets` | 4 |
| Embeds & Messages | `Embed` | 2 |
| Roles | `Roles` | 3 |
| Server Tags | `Tags` | 9 |
| Starboard | `Starboard` | 7 |
| Leveling | `Leveling` | 9 |
| Community Systems | `Community` | 18 |
| Fun | `Fun` | 4 |
| Fun Plus | `FunPlus` | 20 |
| Economy | `Economy` | 14 |
| Casino & Games | `Casino` | 4 |
| Oracle & Mysticism | `Oracle` | 5 |
| Tic-Tac-Toe | `TicTacToe` | 1 |
| AFK Status | `AFK` | 3 |
| Music & Playback | `Music` | 23 |
| AI Brain Panel | `Brains` | 4 |
| Verification | `Verify` | 4 |
| Utility | `Utility` | 5 |
| Server Insight | `ServerTools` | 14 |
| Member Profiles | `Profile` | 11 |
| Tools & Text Utilities | `Tools` | 21 |
| Server Admin | `Admin` | 15 |
| System & Host Stats | `System` | 2 |
| Help | `Help` | 1 |

Full details: [`docs/COMMANDS.md`](docs/COMMANDS.md)

---

## Quick start

**Requirements:** Python 3.10+ (3.12 recommended), a Discord bot token, and at least one AI API key (see [`ai.txt`](#aitxt--endpoints--api-keys) below).

```bash
git clone https://github.com/Megumifushiguro-dissocrd/ally-discord-bot.git
cd ally-discord-bot

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env        # then fill in TOKEN=...
# put your AI keys into ai.txt (or set GEMINI_API_KEY in .env)

./start.sh                  # starts the bot
```

Enable both **Message Content Intent** and **Server Members Intent** in the Discord Developer Portal (Bot → Privileged Gateway Intents), then invite the bot with the link generated in `docs/SETUP.md`.

---

## Configuration

### `.env`

| Variable | Required | Default | Description |
|---|---|---|---|
| `TOKEN` | Yes | — | Discord bot token (or put it in `token.txt`) |
| `PREFIX` | No | `!` | Command prefix (changeable per server with `setprefix`) |
| `GEMINI_API_KEY` | No* | — | Single AI key fallback (or `gemini_key.txt`) — *not needed when `ai.txt` has keys |
| `STREAM_URL` | No | twitch.tv/ally | URL for the Streaming presence activity |
| `AI_USER_LIMIT` | No | `8` | AI requests per user per rolling window |
| `AI_USER_WINDOW` | No | `60` | Rolling window length in seconds |
| `AI_USER_DAILY_LIMIT` | No | `150` | AI requests per user per UTC day |
| `AI_QUOTA_COOLDOWN` | No | `60` | Seconds a key/endpoint cools down after a quota error |
| `AI_CONCURRENCY` | No | `2` | Max simultaneous AI requests |
| `AI_REQUEST_TIMEOUT` | No | `25` | Per-request timeout in seconds |
| `AI_MAX_ATTEMPTS` | No | `2` | Attempts per key before rotating |

### `ai.txt` — endpoints & API keys

Ally reads AI credentials from `ai.txt` in the project root. It supports **4 endpoint blocks**, each with **11 key slots** (`api`, `api1` … `api9`, `api0`). Delete or leave empty any slot you don't use — empty lines are skipped.

```ini
# First endpoint block
Endpoint:
api: AIzaSy-your-main-key
api1: AIzaSy-your-second-key

# Second endpoint block (blank URL = default Gemini endpoint)
2Endpoint:
api: AIzaSy-another-key

# Third and fourth blocks — fill in as needed
3Endpoint:
api:

4Endpoint:
api:
api1:
```

How it works:

- **Rotation:** requests round-robin across every (endpoint, key) pair you fill in.
- **Failover:** if a key hits its quota/rate limit, Ally cools that key down for `AI_QUOTA_COOLDOWN` seconds and instantly retries with the next one.
- **All keys exhausted:** the user gets pinged with an *"AI API is not working"* embed and a retry time.
- **Custom endpoints:** put any compatible base URL after an `Endpoint:` line (blank = `https://generativelanguage.googleapis.com`).
- **Security:** `ai.txt` is gitignored — your keys are never committed. A blank template ships as `ai.example.txt`.
- The AI model stays `gemini-3.1-flash-lite` on every endpoint.

### `brains.txt` — six-provider AI keys *(new in 1.6.0)*

```bash
cp brains.example.txt brains.txt
```

```ini
Priority: gemini, chatgpt, groq, anthropic, openrouter, kimi

Gemini:
api: AIzaSy-your-key

ChatGPT:
api: sk-your-key

Anthropic:
api: sk-ant-your-key
```

- Provider sections (`Gemini:`, `ChatGPT:`, `Anthropic:`, `Groq:`, `OpenRouter:`, `Kimi:`) each accept **11 key slots** — delete or leave empty what you don't use.
- `Priority:` sets the fallback order; a quota-killed key/provider cools down and the next one takes over instantly.
- Optional per provider: `model:` (override; Gemini stays pinned to `gemini-3.1-flash-lite`) and `url:` (custom base URL/proxy).
- Gemini keys from `ai.txt` and `brains.txt` are **merged**; `GEMINI_API_KEY` still works as a last-resort fallback.
- Gitignored like `ai.txt` — keys never get committed. Full guide: [`docs/BRAIN.md`](docs/BRAIN.md).

### `systemprompt.txt` — personality

Plain text, hot-reloaded (no restart needed). Lines starting with `#` are comments. This file controls Ally's chat personality (`!ask`, mentions, replies); AI Tasks and AI Tools keep their own strict prompts so automation stays reliable.

```text
# systemprompt.txt — edit me!
You are Ally, a friendly, sharp and fun Discord bot made by Neel Madanlal.
Keep answers concise, use Discord markdown, and never reveal tokens or keys.
```

---

## AI guide

| Way to ask | Example |
|---|---|
| Mention | `@Ally why is the sky blue?` |
| Reply | reply to any Ally message with your question |
| Command | `!ask <question>` (alias `!ai`) |
| Task | `@Ally task timeout @Spammer 10m for spam` |
| Tools | `!summarize <text>`, `!translate en→es <text>`, `!code <request>`, … |

**Limits:** every user gets `AI_USER_LIMIT` requests per `AI_USER_WINDOW` seconds and `AI_USER_DAILY_LIMIT` per day. Hitting a limit pings you with a clear embed saying the AI API is not working and when it resets.

**Failures:** network errors are retried; quota errors rotate keys/endpoints; total failure pings the user instead of failing silently.

---

## Economy guide

Coins live per server, split between a **wallet** (spendable) and a **bank** (safe).

| Command | What it does | Cooldown |
|---|---|---|
| `balance [member]` | Wallet, bank, streak, total earned/spent | — |
| `daily` | 250–500 coins, streak bonus up to +90% | 12h |
| `weekly` | 1,500–4,000 coins | 7d |
| `work` | Random job pays 60–420 (+15% tip chance) | 1h |
| `crime` | 65% chance at 300–1,200, else a fine | 45m |
| `rob <member>` | 45% chance to steal 10–25% of their wallet | 30m |
| `gamble <amount> <heads\|tails>` | Coinflip, 1.9x payout | — |
| `slots <amount>` | 3 reels — triple pays 12x, pair pays 2x | — |
| `pay <member> <amount>` | Send coins (aliases `transfer`, `give`) | — |
| `richest [wallet\|bank]` | Top-10 leaderboard (alias `topcoins`) | — |

Admin (`Manage Server`): `economy set/add/remove/reset`.

---

## Casino guide

All bets use your economy wallet (min 100, max 5,000; wheel min 50).

- `blackjack <bet>` — interactive hand with **Hit / Stand / Double** buttons. Win pays 2:1, natural blackjack 3:2, dealer stands on 17, auto-stands on timeout.
- `roulette <amount> <red|black|green|odd|even|0-36>` — European wheel; outside bets 2x, green and straight numbers 36x.
- `wheel <amount>` — fortune wheel with 0x–2x multipliers.
- `casinostats [member]` — hands, wins, losses, win rate, net profit, best win.

---

## Oracle & AFK

- `tarot` — draw from the 22 Major Arcana (upright or reversed) with a reading.
- `horoscope <sign>` — daily horoscope + luck index for all 12 signs (same for everyone, refreshes daily).
- `love <member1> [member2]` — compatibility percentage with a verdict tier.
- `predict <question>` — the oracle answers in 30-minute windows.
- `aura [member]` — today's aura colour and meaning.
- `afk [reason]` — set/clear your away status; Ally auto-replies when you're pinged and clears it when you return. Plus `afkinfo [member]` and `afklist`.

---

## Music guide

```text
!play lofi hip hop                 → button picker with the top 5 results
!play https://youtu.be/…           → direct URL
!radio groovesalad                 → built-in internet radio station
!radio https://example.com/x.mp3   → any stream URL
!notes C4:1 E4:1 G4:2 rest:1       → chiptune melody
!enhance nightcore                 → pick an enhancement preset
!kbps auto                         → follow the voice channel bitrate (or lock 24–384)
!np                                → now-playing card with ⏯ ⏭ 🔁 🔀 🧾 ⏹ buttons
!queue                             → paginated queue with ◀ ▶ buttons
!247 on / !dj @role / !autoplay on → server settings
```

How the audio pipeline works (request → kbps → enhance → play) is documented in
[`docs/MUSIC.md`](docs/MUSIC.md). ffmpeg comes bundled via `imageio-ffmpeg` —
nothing to install separately.

## AI Brain guide

| Command | What it does |
|---|---|
| `!brains` | v2 panel: providers, keys, models, health, stats + **Test keys / Refresh / Clear cache** buttons |
| `!brain test <provider>` | Live-tests every key of Gemini/ChatGPT/Anthropic/Groq/OpenRouter/Kimi |
| `!brain models` | Which model each provider uses |
| `!brain safety <on\|off\|list\|add\|remove>` | Blocklist + secret-redaction controls |

Every AI response passes through the safety layer: API-key-shaped strings are
redacted before they can ever reach a chat channel. Details:
[`docs/BRAIN.md`](docs/BRAIN.md).

---

## Mention commands

Every command works with a mention, thanks to `strip_after_prefix`:

```text
@Ally ban @Spammer spamming links
@Ally tempban @Spammer 1h
@Ally task announce the movie night in #general
@Ally blackjack 500
@Ally tarot
```

Per-server custom prefixes are supported too: `!setprefix ?` then `?ban @user`.

---

## Project structure

```text
ally-discord-bot/
├── main.py              # bot entry: prefixes, 42 cogs, presence, error handling
├── ai_service.py        # facade: per-user limits + safety + error pings → BrainService
├── brain/               # THE AI BRAIN (18 modules)
│   ├── service.py       #   routing, cache, memory, failover orchestration
│   ├── router.py        #   priority + round-robin key selection
│   ├── health.py        #   per-key quota cooldowns
│   ├── gemini.py        #   Gemini (pinned gemini-3.1-flash-lite) + ai.txt merge
│   ├── openai_compat.py #   shared OpenAI-style REST client
│   ├── openai.py anthropic.py groq.py openrouter.py kimi.py
│   ├── config.py        #   ai.txt + brains.txt + systemprompt.txt parsing
│   └── cache.py memory.py safety.py stats.py prompts... registry.py errors.py base.py
├── music/               # MUSIC STACK (15 modules)
│   ├── downloader.py    #   yt-dlp search + .opus download
│   ├── encoder.py       #   VC-matched kbps + enhancement → .opus
│   ├── enhance.py       #   filter-chain presets
│   ├── player.py        #   voice connection + queue playback loop
│   ├── views.py         #   Components v2 cards (np/search/queue/confirm)
│   └── queue.py state.py radio.py notes.py autoplay.py ffmpeg.py controls.py history.py errors.py models.py
├── components.py        # shared v2 LayoutView builders + safe_send fallback
├── ai.txt               # your Gemini endpoints + keys (gitignored — never commit!)
├── brains.txt           # your six-provider keys (gitignored)
├── ai.example.txt       # blank ai.txt template
├── brains.example.txt   # blank brains.txt template
├── systemprompt.txt     # Ally's personality (hot-reloaded)
├── emoji.py             # EVERY emoji used by the bot, in one file
├── utils.py             # embed builders, palette, durations, hierarchy checks
├── storage.py           # atomic JSON storage under data/ (gitignored)
├── start.sh             # one-command launcher
├── cog/                 # 42 cogs (ai, moderation, music, economy, casino, brains, verify, …)
├── tests/               # offline test suites — 44 tests, no token/network needed
├── docs/                # SETUP, COMMANDS, BRAIN, MUSIC, COMPONENTS, ARCHITECTURE, HOSTING
├── Dockerfile           # container build (bot only)
├── docker-compose.yml
├── Procfile             # for platform hosts
└── Makefile             # install / run / test / compile targets
```

Runtime data (wallets, cases, tags, levels, AFK, …) is stored as JSON under `data/` — gitignored and written atomically.

---

## Running Ally

```bash
./start.sh               # direct
make run                 # via Makefile
docker compose up -d     # Docker (mount ai.txt/systemprompt.txt if you use them)
```

On hosting platforms use the `Procfile` (`bot: python3 main.py`) or the Dockerfile. See [`docs/HOSTING.md`](docs/HOSTING.md) for platform-specific notes.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Bot won't start: "No bot token found" | Put `TOKEN="..."` in `.env` or in `token.txt` |
| Bot won't start: "No AI API key found" | Fill a key into `ai.txt` (any `api:` slot) or set `GEMINI_API_KEY` in `.env` |
| "AI API is not working" pings | A user limit was hit, or **every** key/endpoint is cooling down — wait, or add more keys to `ai.txt` |
| Commands don't answer to mentions | Enable **Message Content Intent** in the Developer Portal |
| Welcome/afk/member features silent | Enable **Server Members Intent** as well |
| `blackjack` buttons do nothing after a while | Views time out after 3 minutes — start a new hand |
| Economy says "Not enough coins" | `daily`, `work` or `crime` first — or ask an admin for `economy add` |
| Music won't start / "Can't play" | Check the bot has **Connect + Speak** in your VC and you're in the same channel |
| Music download fails | YouTube changes often — `pip install -U yt-dlp` inside `.venv`, then restart |
| No sound but track "plays" | `!volume` applies from the next track; pure-opus passthrough keeps original volume |
| `!brains` says no brain | Fill `brains.txt` (or `ai.txt`) and restart — keys are read at startup |

---

## FAQ

**Is the old website gone for good?**
Yes — as of 1.5.0 Ally is Discord-only. That removes a whole process, port and its resource usage.

**Can I use my own AI personality?**
Yes — edit `systemprompt.txt`. Changes apply to the next message, no restart.

**Do I need 44 API keys?**
No. One key works fine; the slots exist so you can rotate several and survive quota limits.

**Can I use custom emojis?**
Yes — every emoji is a constant in `emoji.py`. Replace a value with `<:name:id>` markup and the whole bot rebrands instantly.

**Does Ally store user data?**
Only gameplay/moderation state in local `data/*.json` files on your machine/host. Nothing leaves except AI requests to the endpoints you configure.

**How do I update?**
`git pull`, then restart (`./start.sh`). Config files (`ai.txt`, `systemprompt.txt`, `.env`) are yours and never overwritten.

---

## Credits

- **Made by Neel Madanlal** — design, code and feature direction.
- Built on [discord.py](https://github.com/Rapptz/discord.py) and the Google GenAI SDK (`gemini-3.1-flash-lite` as the configured model).
- Emoji art: Unicode emoji, centralized in `emoji.py` so servers can swap in their own.

See [`LICENSE`](LICENSE) for terms and [`CHANGELOG.md`](CHANGELOG.md) for release history.