# Changelog

All notable changes to Ally are documented here.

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
