# Architecture

Ally is split into a Discord bot process and a lightweight web dashboard process that communicate through `status.json` on disk.

## High-level flow

```text
Discord Gateway ──► main.py (Ally commands.Bot)
                        │ loads cog/* via setup_hook()
                        │ rotates presence every 15s
                        │ writes status.json every 10s
                        │
Gemini API / web  ◄──── cog/ai.py (gemini-3.1-flash-lite + retries/fallbacks)
                        │
                        ▼
                 status.json ◄──────── web.py (aiohttp on dashboard.json host:port)
                                            │ /api/status, /api/config
                                            │ HTML pages + JS/CSS/SVG assets
                                            ▼
                                         Browser (web/*.html, glass.css, _web.js)
```

## Bot process — `main.py`

- **Loader:** re-execs with `.venv/bin/python` if available.
- **Configuration:** reads `.env` via `python-dotenv`; ignores placeholder values; falls back to `token.txt` / `gemini_key.txt`.
- **`Ally(commands.Bot)`:** sets prefix, intents (message content + members), disables default help, restricts mentions.
- **`setup_hook`:** opens a shared `aiohttp.ClientSession`, loads all 20 extensions from `COG_NAMES`, starts presence and status loops.
- **Presence loop:** cycles Playing → Watching → Listening → Streaming every 15 seconds.
- **Status loop:** writes `status.json.tmp` then atomically replaces `status.json` with bot identity, stats, commands and guild list.
- **Error handler:** converts command errors into styled error embeds.

### Cogs

| Cog | File | Responsibility |
|---|---|---|
| AI | `cog/ai.py` | Mentions/replies/`!ask`, Gemini retries, web fallback, answer splitting |
| Ban | `cog/ban.py` | `ban`, `unban`, `banlist` |
| Kick | `cog/kick.py` | `kick` |
| Timeout | `cog/timeout.py` | `timeout`, `untimeout` with duration parsing |
| DM | `cog/dm.py` | Styled direct messages |
| Warn | `cog/warn.py` | Warnings + JSON storage |
| Welcome | `cog/welcome.py` | Join listener + welcome config |
| Purge | `cog/purge.py` | Bulk delete, per-user purge, slowmode |
| Utility | `cog/utility.py` | Ping, avatar, user/server/bot info |
| Help | `cog/help.py` | Grouped help pages |
| AutoMod | `cog/automod.py` | Invite + bad-word filtering |
| AutoResponder | `cog/autoresponder.py` | Trigger → reply automation |
| Poll | `cog/poll.py` | Numbered reaction polls |
| Reminders | `cog/reminders.py` | Persisted personal reminders |
| ReactionRoles | `cog/reactionroles.py` | Raw reaction add/remove → role changes |
| Giveaways | `cog/giveaway.py` | Button giveaways, scheduling, rerolls |
| Tickets | `cog/ticket.py` | Ticket panel, private channels, close button |
| Embed | `cog/embed.py` | `say`, `embed` |
| Fun | `cog/fun.py` | 8ball, coinflip, dice, choose |
| Roles | `cog/roles.py` | Role add/remove/info with hierarchy safety |

### Shared modules

- `emoji.py` — one place for every emoji constant used in embeds and UI. Replace values with custom emoji markup (e.g. `<:tick:123>`) to rebrand.
- `utils.py` — `make_embed`, `success_embed`, `error_embed`, `warn_embed`, `info_embed`, `mod_embed`, duration parsing/formatting, hierarchy checks.

### Runtime data — `data/` (gitignored)

JSON files written by cogs as needed:

- `data/warnings.json`
- `data/welcome.json`
- `data/automod.json`
- `data/autoresponders.json`
- `data/reminders.json`
- `data/reactionroles.json`
- `data/giveaways.json`
- `data/tickets.json`

Writes use a temp file plus `os.replace` for atomic updates.

## Web process — `web.py`

- Loads `dashboard.json`; `PORT` env var overrides the port; falls back to defaults on missing/invalid JSON.
- Builds an `aiohttp` application with explicit routes for pages, JS, SVG, manifest, robots and APIs, then a catch-all 404 handler.
- `/api/status` reads `status.json` and marks `online: false` if `updated` is older than 35 seconds.
- `/api/config` returns `dashboard.json` values (`host`, `port`, `url`, `title`).
- HTML `_page` handler substitutes `{{TITLE}}` and `{{URL}}` if present.
- Serves `/glass.css` alongside the other assets and runs with `access_log=None` to reduce noise and CPU on phones/small hosts.

### Front-end assets — `web/`

- `_web.html`, `features.html`, `commands.html`, `dashboard.html`, `servers.html`, `404.html` — linked pages sharing the same header/footer structure and the `/glass.css` stylesheet.
- `glass.css` — Liquid Glass design system: frosted translucent surfaces, SVG grain texture, specular highlights, aurora/grid backdrop, pointer spotlight glow, rise/sheen animations, responsive layout and reduced-motion support.
- `_web.js` — polls `/api/status`, loads `/api/config`, fills `data-field`, `data-config`, `data-invite` elements, marks the active nav link, tracks pointer spotlight, exposes helpers (`escapeHtml`, `fmtUptime`, `num`, `inviteUrl`, `start`, `tick`).
- `home.js` — landing-page dynamic tweaks and footer status for static pages.
- `dashboard.js` — live stats, cog chips, searchable command list.
- `servers.js` — server cards and empty state with invite button.
- `commands.js` — static curated command data for the commands page.
- `favicon.svg`, `logo.svg`, `manifest.json`, `robots.txt` — branding and metadata.

## Adding a new cog

1. Create `cog/mycog.py` with a `commands.Cog` and `async def setup(bot)`.
2. Use `utils` embed helpers and `emoji` constants.
3. Add `"mycog"` to `COG_NAMES` in `main.py`.
4. Update `web/commands.js` and `docs/COMMANDS.md` if it adds user-facing commands.
5. Run `make compile && make test`.

## Design constraints

- Only `gemini-3.1-flash-lite` is used for AI responses (no model fallback list).
- Every database/config write is atomic (`.tmp` + `os.replace`).
- Dashboard default bind is `127.0.0.1`; secrets are never exposed through the web API.
