# Changelog

All notable changes to Ally are documented here.

## [1.6.0] — 2026-12-29

### Added
- **The AI Brain (`brain/` package, 18 modules):** six-provider AI layer — **Gemini, ChatGPT (OpenAI), Anthropic (Claude), Groq, OpenRouter and Kimi (Moonshot)** — configured through `brains.txt` (4 blocks × 11 key slots style: provider sections, `Priority:` fallback order, per-provider `model:`/`url:` overrides). Round-robin + priority routing, per-key quota cooldowns with automatic failover, response cache (TTL, never caches JSON mode), per-user conversation memory, output safety (secret redaction + guild blocklists) and live stats. Gemini stays pinned to `gemini-3.1-flash-lite`; env/`ai.txt` keys merge with brains.txt keys.
- **Music system (`music/` package, 15 modules + `cog/music.py`, 23 commands):** the requested pipeline — **yt-dlp requests the song from YouTube (opus-preferred bestaudio) → encode kbps set from the voice channel's bitrate (auto, clamped 24–384, or `!kbps` lock) → enhancement filter chain (soft/loud/bass/nightcore/vapor/crystal/none) → play via discord.py 2.7 `FFmpegOpusAudio` over davey-encrypted voice**. Already-opus sources with no processing stream-copy (zero quality loss). Interactive **blackjack-style button UIs**: now-playing card (⏯ ⏭ 🔁 🔀 🧾 ⏹), numbered search picker, ◀ ▶ queue pager, ✅/❌ confirmations. Radio (built-in stations + any stream URL), autoplay via YouTube radio mixes, 24/7 mode, DJ role, chiptune `!notes` synthesiser, per-guild settings, idle disconnect, history.
- **Components v2 UI (`discord.ui.LayoutView`):** Container/Section/TextDisplay/Thumbnail cards with nested buttons across music, brains, verification, tic-tac-toe and system cogs; shared builders + `safe_send` fallback in `components.py`; documented in `docs/COMPONENTS.md` (incl. the 5-buttons-per-row rule).
- **Brains cog (4 commands):** `!brains` v2 panel with Test-keys/Refresh/Clear-cache buttons, `!brain test <provider>` live key probing, `!brain models`, `!brain safety` management.
- **Verify cog (4 commands):** button-based human verification panels (persistent v2 button, role hierarchy + permission safety, resend/status/disable).
- **TicTacToe cog:** full 3×3 button game with turn enforcement, win/draw detection, rematch and timeouts.
- **System cog (2 commands):** `!allyinfo` v2 card with psutil host vitals (CPU/RAM/disk with progress bars) + bot stats and a Refresh button; `!latency` gateway+host ping.
- **Dependencies:** `discord.py[voice]>=2.7` (2.7.1 in use), `davey>=0.1.7,<0.2`, `yt-dlp`, `psutil`, `imageio-ffmpeg` (bundled ffmpeg binary — no system install needed).
- **New emoji sets** in `emoji.py` (music/voice, brain/providers, verification, games) and `E.LOOP`.
- **Tests:** `tests/test_brain.py` (11 tests: config parsing, pinning, routing, cooldowns, classification, cache, safety, memory) and `tests/test_music.py` (12 tests: VC kbps, enhancement, queue/loop, notes synth, radio, state, v2 view rendering with the 5-button rule). Project tests updated to 42 cogs / 270+ commands.
- **Docs:** `docs/BRAIN.md`, `docs/MUSIC.md`, `docs/COMPONENTS.md`; README/SETUP/HOSTING/ARCHITECTURE updated.

### Changed
- Bot expanded from 37 cogs / 240 commands to **42 cogs / 274 commands**.
- `ai_service.py` is now a thin facade: per-user limits + safety + error pings in front of `BrainService`; all cogs keep the same `AIService.generate()` API (new optional `use_memory` for chat).
- `utils/components.py` moved to top-level `components.py` (utils is a module, not a package) and re-exported through `utils` imports in cogs.
- Music `leave` aliases changed (`disconnect` collided with ModPlus's voice command).
- `requirements.txt` rebuilt around the voice/music stack.

### Fixed
- Search picker and music card violated Discord's 5-buttons-per-ActionRow limit (would crash at runtime) — split into multiple rows and locked in with a rendering test.
- `BrainService` fallback key now always yields a working Gemini provider even when `brains.txt` is absent.
- `GeminiProvider.keys` exposes the merged ai.txt + brains.txt + env key list.
- Radio station matching normalises spaces/case ("Groove Salad" → groovesalad).

## [1.5.0] — 2026-12-29

### Added
- **`ai.txt` multi-endpoint AI configuration:** up to 4 endpoint blocks (`Endpoint:` … `4Endpoint:`) × 11 API-key slots (`api`, `api1`…`api9`, `api0`). Keys rotate round-robin; quota-hit keys cool down for `AI_QUOTA_COOLDOWN` and fail over automatically; empty/deleted slots are skipped; the file is gitignored and ships as a template (`ai.example.txt`).
- **`systemprompt.txt` personality file:** hot-reloaded (mtime-cached) system prompt for AI chat; `#` comment lines ignored; built-in default kept as fallback.
- **Economy cog (14 commands):** wallets + banks, `daily` with streak bonuses, `weekly`, `work` (random jobs + tips), `crime`, `rob`, `gamble` coinflips, `slots`, `pay`, `richest` leaderboard, and `economy set/add/remove/reset` admin commands. Exports shared `credit`/`debit`/`get_account` helpers.
- **Casino cog (4 commands):** interactive **blackjack** with Hit/Stand/Double buttons (dealer AI, 3:2 naturals, timeout auto-stand), European **roulette** (outside/green/straight bets), fortune **wheel**, and per-member `casinostats`. All bets use economy coins.
- **Oracle cog (5 commands):** `tarot` (22 Major Arcana, upright/reversed), daily `horoscope` for all 12 signs, `love` compatibility tiers, `predict`, `aura`.
- **AFK cog (3 commands):** `afk [reason]` with auto-reply when pinged/replied (per-pair cooldown), auto-clear on return, `afkinfo`, `afklist`.
- **Emoji centralization:** every emoji in the bot now lives in `emoji.py` — added face/reaction emoji (😎 ❌ 😭 💀 👍 ✅ …), game/economy emoji, card suits and reusable lists (`NUMBER_EMOJIS`, `SLOT_SYMBOLS`, `MEDALS`, `ROCK_PAPER_SCISSORS`, `CARD_SUITS`). All inline emoji literals across cogs were replaced with constants.
- **"Made by Neel Madanlal"** credit: default embed footer (`FOOTER_BRAND`), AI chat/error embeds, AI system prompt and all documentation.

### Changed
- **Website removed — Discord bot only:** deleted `web.py`, `dashboard.json` and the whole `web/` directory (16 files); removed the status-writer loop from `main.py`; `start.sh`, `Makefile`, `Procfile`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `docs/HOSTING.md`, `docs/SETUP.md`, `docs/ARCHITECTURE.md`, `CONTRIBUTING.md` and `SECURITY.md` updated for a single-process bot.
- Bot expanded from 33 cogs / 214 commands to **37 cogs / 240 commands**.
- `AIService` now rotates credentials from `ai.txt` (falling back to `GEMINI_API_KEY`), retries across keys before failing, and only pings "AI API is not working" when every configured key/endpoint is exhausted.
- Startup now accepts either `ai.txt` keys or `GEMINI_API_KEY`; clear error message when neither exists.
- README rewritten (much larger): feature tour, per-cog command table, ai.txt/systemprompt.txt configuration guides, economy/casino/oracle/AFK guides, troubleshooting and FAQ.
- Tests rebuilt for the bot-only architecture: ai.txt parsing, key rotation/cooldown, system-prompt loading, new-cog command registry and credit-branding checks added; web/dashboard tests removed.

## [1.4.0] — 2026-12-29

### Added
- **Mention commands:** every prefix command now works as `@Ally <command> ...` (e.g. `@Ally ban @user spamming`) alongside natural-language AI mentions and replies. Added per-guild custom prefixes (`prefix`, `setprefix`, `resetprefix`) and `strip_after_prefix` handling.
- **Shared AI service (`ai_service.py`):** single `gemini-3.1-flash-lite` client with per-user minute and daily limits, concurrency semaphore, request timeout, retries, quota/rate-limit cooldown, JSON parsing and live stats. On any limit or API failure Ally **pings the invoking user** with an embedded **"AI API is not working"** / limit-reached message (`send_ai_error`).
- **AI Tasks (`cog/ai_tasks.py`):** `task` / `aitask` (and `@Ally task <request>`) lets Gemini plan an allowlisted server action (ban, unban, kick, timeout, untimeout, warn, purge, slowmode, lock/unlock, add/remove role, dm, say, poll) and executes it only after real permission, role-hierarchy and argument validation. Moderation tasks are mirrored to ModLog.
- **AI Tools (`cog/ai_tools.py`):** 14 commands — `summarize`, `translate`, `explain`, `rewrite`, `grammar`, `story`, `poem`, `slogan`, `namegen`, `recipe`, `idea`, `study`, `email`, `code`.
- **Advanced moderation (`cog/modplus.py`):** `softban`, `tempban` with automatic expiry loop, `tempbans`, `massban`, `voicemute`, `voiceunmute`, `deafen`, `undeafen`, `move`, `disconnect`, `lock`, `unlock`, `hide`, `unhide`.
- **Moderation log & cases (`cog/modlog.py`):** configurable log channel, numbered cases, `case`, `cases`, private staff `note` add/list/clear, `snipe`, `editsnipe`, `clearsnipe`. Existing ban/kick/timeout/warn actions now record cases.
- **Server insight (`cog/server_tools.py`):** `servericon`, `serverbanner`, `serverstats`, `membercount`, `channelinfo`, `channelperms`, `roleinfo`, `roleslist`, `emojis`, `stickers`, `boosts`, `invites`, `audit`, `newmembers`.
- **Member profiles (`cog/profile.py`):** `profile`, `banner`, `badges`, `memberroles`, `accountage`, `joined`, `compare`, `permissions`, `bio` set/view/clear — integrated with leveling.
- **Tools (`cog/tools.py`):** `timestamp`, `countdown`, `encode`, `decode`, `hash`, `snowflake`, `color`, `uuid`, `password`, `calc` (strict AST safe evaluator), `time`, `textstats`, `reverse`, `clap`, `mock`, `vaporwave`, `binary`, `unbinary`, `morse`, `unmorse`, `urlencode`.
- **Fun Plus (`cog/fun_plus.py`):** `rps`, `slot`, interactive button `trivia`, `rate`, `ship`, `compliment`, `roast`, `joke`, `quote`, `fact`, `truth`, `dare`, `hug`, `pat`, `poke`, `highfive`, `fakeban`, `duel`, interactive button `wyr`, `achievement`.
- **Server tags (`cog/tags.py`):** `tag` create/view/edit/delete/list/search/info/claim/export.
- **Starboard (`cog/starboard.py`):** highlight messages reaching a reaction threshold, with configurable channel/emoji/threshold and ignored channels.
- **Leveling (`cog/leveling.py`):** per-message XP with cooldown, gradient level-up cards, role rewards, `rank`, `leaderboard`, `xp` add/remove/set/reset, `levelrole` add/remove/list.
- **Community systems (`cog/community.py`):** suggestions with voting and resolution, personal `todo` lists, birthdays with daily announcements, and a counting game with anti-double-count rules and milestones.
- **Server admin (`cog/admin.py`):** autoroles with join listener, `announce` embeds, `nickname`, `rolecolor`, `emojiadd`, `createinvite`, `topic`, `channelname` and `serverconfig` overview.
- **"Insane" embed toolkit (`utils.py`, `emoji.py`):** gradient palette, `fancy_embed`, `mod_embed` enhancements, `stat_fields`, progress bars, humanised numbers, pagination, colour parsing, role checks and dozens of new palette/tool emoji constants.
- **Atomic storage (`storage.py`):** shared `load_json`, `save_json`, `update_json`, `delete_file` under `data/`.
- Dashboard AI service panel and live `/api/status` fields (`version`, `mention`, `ai`); commands page now refreshes live from the bot status.
- Expanded offline tests (mention/per-guild prefix, AI limit pings, safe evaluator, JSON parsing, tempban retry, 33-cog load check).

### Changed
- Bot expanded from 20 cogs / 50 commands to **33 cogs / 214 commands**.
- `main.py` registers all 33 cogs, exposes per-guild prefixes and uses the server prefix in missing-argument errors.
- `cog/help.py` categorises every cog, shows mention-command examples and totals.
- `web/features.html`, `web/_web.html`, `web/dashboard.html`, `web/dashboard.js`, `web/commands.html`, `web/commands.js`, `README.md`, `docs/COMMANDS.md`, `docs/SETUP.md` and `docs/ARCHITECTURE.md` updated for the expansion.
- Tests neutralise `write_status` so offline checks never overwrite the live `status.json`.

## [1.3.0] — 2026-12-29

### Added
- **Liquid Glass UI overhaul** in a new `web/glass.css` design system:
  - Frosted translucent surfaces with specular top highlights and layered glass shadows on every card, bar, tile, chat window and control.
  - SVG fractal-noise **grain texture** on the backdrop and glass surfaces.
  - Animated aurora backdrop, fine grid mask and film-grain overlay.
  - Floating glass header capsule with active glass-pill navigation.
  - Pointer-following spotlight glow on cards, command rows, server cards and config rows (fine pointers only).
  - Animated gradient hero text, sheen-sweeping buttons, staggered rise-in cards, custom scrollbar and selection colors.
  - Full `prefers-reduced-motion` support and responsive glass navigation on mobile.
- `dashboard.js` and `servers.js` now only re-render when data actually changes.

### Changed
- Styles moved out of `_web.js` into `web/glass.css` (63 tracked files).

## [1.2.0] — 2026-12-29

### Added
- `dashboard.json` with `host`, `port`, `url` and `title`; `web.py` reads it and exposes it at `/api/config`.
- New cogs: `automod`, `autoresponder`, `poll`, `reminders`, `reactionroles`, `giveaway`, `ticket`, `embed`, `fun`, `roles` (20 cogs total).
- New web pages and assets: `web/features.html`, `web/commands.html`, `web/commands.js`, `web/home.js`, `web/dashboard.js`, `web/servers.js`, `web/favicon.svg`, `web/logo.svg`, `web/manifest.json`, `web/robots.txt`, `web/404.html`.
- Hosting files: `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `Procfile`, `runtime.txt`, `Makefile`, `start.sh`.
- Documentation set under `docs/` plus `README.md`, `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`.
- Offline test scripts in `tests/`.
- Dashboard "Hosting target" panel and nav links between every page.

### Changed
- Repository expanded from 22 to 60+ tracked files.
- `web.py` serves explicit pages/assets plus a styled 404 handler and uses `access_log=None` for lighter phone/hosting usage.
- Shared `_web.js` now loads `/api/config`, exposes `escapeHtml`, and improves mobile navigation.

## [1.1.0] — 2026-12-29

### Added
- Rebuilt `main.py` around cogs with prefix commands and rotating Playing/Watching/Listening/Streaming presence.
- Moderation and utility cogs: `ban`, `kick`, `timeout`, `dm`, `warn`, `welcome`, `purge`, `utility`, `help`, `ai`.
- Central `emoji.py` variables and styled embed helpers in `utils.py`.
- Multi-page dashboard (`web/dashboard.html`, `web/servers.html`, `web/_web.html`) sharing `web/_web.js`.
- `.env` / `.env.example` support via `python-dotenv`.

## [1.0.0] — 2026-12-29

### Added
- Initial Ally Discord bot answering mentions and replies with Gemini `gemini-3.1-flash-lite`.
- Basic `web.py` status server and single-page `dashboard.html`.
