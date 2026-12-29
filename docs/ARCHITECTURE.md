# Architecture

Ally is split into a Discord bot process and a lightweight web dashboard process that communicate through `status.json` on disk. Version 1.4.0 expands the bot from 20 cogs / 50 commands to **33 cogs / 214 commands**, with shared AI infrastructure, mention commands and atomic storage.

## High-level flow

```text
Discord Gateway ──► main.py (Ally commands.Bot)
                        │ prefixes: per-guild, default and @mention
                        │ loads 33 cog/* extensions via setup_hook()
                        │ rotates presence every 15s
                        │ writes status.json every 10s (commands, cogs, AI stats)
                        │
                        ▼
             ai_service.py (shared AIService)
                        │ model: gemini-3.1-flash-lite only
                        │ per-user minute + daily limits, concurrency semaphore
                        │ retries, quota cooldown, stats, send_ai_error() user pings
                        │
                        ├── cog/ai.py       (mention/reply/!ask chat)
                        ├── cog/ai_tasks.py (@Ally task / !task planner + executor)
                        └── cog/ai_tools.py (14 AI writing/study/coding commands)
                        │
                        ▼
   storage.py (data/*.json) ◄── new cogs: modlog, tags, starboard, leveling, community, admin...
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
- **`Ally(commands.Bot)`:** sets prefix, `strip_after_prefix=True`, case-insensitive commands, intents (message content + members), disables default help, restricts mentions.
- **Prefixes — `get_prefix()`:** returns `[per-guild prefix?, default prefix, "<@id>", "<@!id>"]`. Any prefix command therefore also works with a mention, e.g. `@Ally ban @user spamming`. Per-guild prefixes are stored in `data/settings.json` via `setprefix` / `resetprefix`.
- **`setup_hook`:** opens a shared `aiohttp.ClientSession`, constructs `AIService`, loads all 33 extensions from `COG_NAMES`, starts presence and status loops.
- **Presence loop:** cycles Playing → Watching → Listening → Streaming every 15 seconds.
- **Status loop:** writes `status.json.tmp` then atomically replaces `status.json` with identity, stats, version, mention handle, AI service snapshot, commands (with `{name, help, usage, cog}`) and guild list.
- **`all_commands_flat()`:** flattens groups + subcommands for help, status and tests.
- **Error handler:** converts command errors into styled error embeds, showing the server's custom prefix in missing-argument hints.

### Cogs (33)

| Cog | File | Responsibility |
|---|---|---|
| AI | `cog/ai.py` | Mentions/replies/`!ask`, ignores mention commands so they dispatch normally, Gemini answers in split embeds |
| AITasks | `cog/ai_tasks.py` | `task` (`@Ally task` / `!task` / `aitask`): AI plans one allowlisted action; Ally enforces permissions, hierarchy and argument checks before executing, mirrors moderation cases to ModLog |
| AITools | `cog/ai_tools.py` | `summarize`, `translate`, `explain`, `rewrite`, `grammar`, `story`, `poem`, `slogan`, `namegen`, `recipe`, `idea`, `study`, `email`, `code` |
| Ban | `cog/ban.py` | `ban`, `unban`, `banlist`; records cases |
| Kick | `cog/kick.py` | `kick`; records cases |
| Timeout | `cog/timeout.py` | `timeout`, `untimeout`; records cases |
| DM | `cog/dm.py` | Styled direct messages |
| Warn | `cog/warn.py` | Warnings + JSON storage; records cases |
| Welcome | `cog/welcome.py` | Join listener + welcome config |
| Purge | `cog/purge.py` | Bulk delete, per-user purge, slowmode |
| Utility | `cog/utility.py` | Ping, avatar, user/server/bot info |
| Help | `cog/help.py` | Categorised overview, `help all`, single-command detail |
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
| ModPlus | `cog/modplus.py` | `softban`, auto-expiring `tempban` (+ background unban loop), `tempbans`, `massban`, voice mute/unmute/deafen/undeafen/move/disconnect, `lock`/`unlock`/`hide`/`unhide`; records cases |
| ModLog | `cog/modlog.py` | `modlog` setup/disable/status, numbered `case`/`cases`, `note` add/list/clear, `snipe`/`editsnipe`/`clearsnipe`; exports `record_case()` and `case_embed()` |
| ServerTools | `cog/server_tools.py` | `servericon`, `serverbanner`, `serverstats`, `membercount`, `channelinfo`, `channelperms`, `roleinfo`, `roleslist`, `emojis`, `stickers`, `boosts`, `invites`, `audit`, `newmembers` |
| Profile | `cog/profile.py` | `profile`, `banner`, `badges`, `memberroles`, `accountage`, `joined`, `compare`, `permissions`, `bio` set/view/clear; shows level when available |
| Tools | `cog/tools.py` | `timestamp`, `countdown`, `encode`, `decode`, `hash`, `snowflake`, `color`, `uuid`, `password`, `calc` (strict AST safe evaluator), `time`, `textstats`, `reverse`, `clap`, `mock`, `vaporwave`, `binary`, `unbinary`, `morse`, `unmorse`, `urlencode` |
| FunPlus | `cog/fun_plus.py` | `rps`, `slot`, `trivia` (buttons), `rate`, `ship`, `compliment`, `roast`, `joke`, `quote`, `fact`, `truth`, `dare`, `hug`, `pat`, `poke`, `highfive`, `fakeban`, `duel`, `wyr` (buttons), `achievement` |
| Tags | `cog/tags.py` | `tag` create/view/edit/delete/list/search/info/claim/export |
| Starboard | `cog/starboard.py` | `starboard` status/setup/disable/threshold/emoji/ignore/unignore + raw reaction listeners |
| Leveling | `cog/leveling.py` | XP per message with cooldown, level-up embeds & roles, `rank`, `leaderboard`, `xp` add/remove/set/reset, `levelrole` add/remove/list; exports `get_user_level()` |
| Community | `cog/community.py` | `suggestchannel`, `suggest`, `suggestions`, `suggestresolve`; `todo` add/list/done/remove/clear; `birthday` set/remove/channel/list/upcoming + daily announcement task; `counting` channel/disable/status/reset + counting-game listener |
| Admin | `cog/admin.py` | `prefix`, `setprefix`, `resetprefix`, `autorole` add/remove/list/reset + join listener, `announce`, `nickname`, `rolecolor`, `emojiadd`, `createinvite`, `topic`, `channelname`, `serverconfig` |

### Shared modules

- `ai_service.py` — single Gemini client (`gemini-3.1-flash-lite`), rolling per-user minute window + daily limit, concurrency semaphore, request timeout, retry, quota/rate-limit cooldown, live `snapshot()` stats and `send_ai_error()` which pings the invoking user with an explicit **"AI API is not working"** / limit-reached embed. `parse_json_object()` parses JSON plans tolerantly.
- `storage.py` — atomic JSON persistence under `data/` (`load_json`, `save_json`, `update_json`, `delete_file`); writes go to a `.tmp` file then `os.replace`.
- `emoji.py` — one place for every emoji constant used in embeds and UI. Replace values with custom emoji markup (e.g. `<:tick:123>`) to rebrand.
- `utils.py` — `make_embed`, `success_embed`, `error_embed`, `warn_embed`, `info_embed`, `fancy_embed`, `mod_embed`, `stat_fields`, palette/gradient colours, `progress_bar`, `humanize_number`, `truncate`, `paginate`, duration parsing/formatting, `parse_color`, `hierarchy_problem`, `role_problem`. All Discord embed limits are enforced centrally.
- `cog/modlog.py::record_case()` — shared case recorder used by ban/kick/timeout/warn, ModPlus and AI Tasks.

### Runtime data — `data/` (gitignored)

JSON files written by cogs as needed (via `storage.py` unless noted):

- `settings.json` — per-guild prefixes
- `warnings.json`, `welcome.json`, `automod.json`, `autoresponders.json`, `reminders.json`, `reactionroles.json`, `giveaways.json`, `tickets.json` (legacy cogs keep their own atomic writers)
- `tempbans.json`, `cases.json`, `modlog.json`, `mod_notes.json`
- `profiles.json`, `tags.json`, `starboard.json`
- `levels.json`, `level_roles.json`, `level_settings.json`
- `suggestions.json`, `todos.json`, `birthdays.json`, `counting.json`
- `autorole.json`

All writes are atomic (`.tmp` + `os.replace`).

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
- `dashboard.js` — live stats, AI service counters, cog chips, searchable command list.
- `servers.js` — server cards and empty state with invite button.
- `commands.js` — static command snapshot (`window.ALLY_COMMANDS`), refreshed live from `/api/status`.
- `favicon.svg`, `logo.svg`, `manifest.json`, `robots.txt` — branding and metadata.

## Adding a new cog

1. Create `cog/mycog.py` with a `commands.Cog` and `async def setup(bot)`.
2. Use `utils` embed helpers, `emoji` constants and `storage` for persistence.
3. Add `"mycog"` to `COG_NAMES` in `main.py`.
4. Update `web/commands.js`, `docs/COMMANDS.md`, `README.md` and `tests/test_project.py` as needed.
5. Run `.venv/bin/python tests/test_utils.py` and `.venv/bin/python tests/test_project.py`.

## Design constraints

- Only `gemini-3.1-flash-lite` is used for AI responses (no model fallback list).
- All AI features go through `AIService` so limits, cooldown and error pings are consistent.
- Every database/config write is atomic (`.tmp` + `os.replace`).
- Dashboard default bind is `127.0.0.1`; secrets are never exposed through the web API.
- AI Tasks never bypass Discord permissions or role hierarchy; only allowlisted actions can run.
