# Changelog

All notable changes to Ally are documented here.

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
