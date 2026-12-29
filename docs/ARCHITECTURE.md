# Architecture

Ally is a single-process Discord bot (**Made by Neel Madanlal**). Version 1.5.0 removed the web dashboard entirely and added multi-endpoint AI configuration (`ai.txt`), a hot-reloaded personality file (`systemprompt.txt`), four new cogs and fully centralized emojis — growing the bot to **37 cogs / 240 commands**.

## High-level flow

```text
Discord Gateway ──► main.py (Ally commands.Bot)
                        │ prefixes: per-guild, default and @mention (strip_after_prefix)
                        │ loads 37 cog/* extensions via setup_hook()
                        │ rotates presence every 15s (Playing/Watching/Listening/Streaming)
                        │
                        ▼
             ai_service.py (shared AIService)
                        │ model: gemini-3.1-flash-lite only
                        │ credentials: ai.txt → up to 4 endpoints × 11 keys
                        │   round-robin rotation, per-key quota cooldown, failover
                        │ personality: systemprompt.txt (mtime-cached, hot reload)
                        │ per-user minute + daily limits, concurrency semaphore,
                        │ retries, stats and send_ai_error() user pings
                        │
                        ├── cog/ai.py       (mention/reply/!ask chat)
                        ├── cog/ai_tasks.py (@Ally task planner + safe executor)
                        └── cog/ai_tools.py (14 AI writing/study/coding commands)
                        │
                        ▼
   storage.py (data/*.json, atomic writes) ◄── cogs: economy, casino, modlog,
                        │                        tags, starboard, leveling,
                        │                        community, afk, …
                        ▼
                   Discord responses (rich gradient embeds, buttons, listeners)
```

## Bot process — `main.py`

- **Loader:** re-execs with `.venv/bin/python` if available.
- **Configuration:** reads `.env` via `python-dotenv`; ignores placeholder values; falls back to `token.txt` / `gemini_key.txt`. Starts only when a token exists **and** an AI key exists in `ai.txt` or `.env`.
- **`Ally(commands.Bot)`:** prefix, `strip_after_prefix=True`, case-insensitive commands, message-content + members intents, default help disabled, restricted mentions.
- **Prefixes — `get_prefix()`:** returns `[per-guild prefix?, default prefix, "<@id>", "<@!id>"]`, so every command works by mention (`@Ally ban @user spamming`). Per-guild prefixes live in `data/settings.json` via `setprefix` / `resetprefix`.
- **`setup_hook`:** opens a shared `aiohttp.ClientSession`, constructs `AIService`, loads all 37 extensions from `COG_NAMES`, starts the presence loop.
- **`all_commands_flat()`:** flattens groups + subcommands — used by help and tests.
- **Error handler:** converts command errors into styled embeds; missing-argument hints use the server's custom prefix.
- **No status writer:** the dashboard/status.json loop was removed in 1.5.0 (Discord-only bot, fewer resources).

### Cogs (37)

| Cog | File | Responsibility |
|---|---|---|
| AI | `cog/ai.py` | Mentions/replies/`!ask`; ignores mention-commands so they dispatch normally; long answers split into embeds |
| AITasks | `cog/ai_tasks.py` | `task`/`aitask`: AI plans one allowlisted action; real permission + hierarchy checks before executing; mirrors moderation to ModLog |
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
| ModPlus | `cog/modplus.py` | `softban`, auto-expiring `tempban` (+ retry-safe background unban loop), `tempbans`, `massban`, voice controls, `lock`/`unlock`/`hide`/`unhide`; records cases |
| ModLog | `cog/modlog.py` | Log channel config, numbered `case`/`cases`, staff `note`s, `snipe`/`editsnipe`; exports `record_case()` |
| ServerTools | `cog/server_tools.py` | Server/channel/role insight, emojis, stickers, boosts, invites, audit, newmembers |
| Profile | `cog/profile.py` | `profile`, `banner`, `badges`, `memberroles`, `accountage`, `joined`, `compare`, `permissions`, `bio` |
| Tools | `cog/tools.py` | Timestamps, encoders, hashing, colours, strict-AST `calc`, text toys (vaporwave, morse, mock, …) |
| FunPlus | `cog/fun_plus.py` | rps, slot, button trivia, rate, ship, roast/compliment, actions, fakeban, duel, button WYR, achievement |
| Tags | `cog/tags.py` | `tag` create/view/edit/delete/list/search/info/claim/export |
| Starboard | `cog/starboard.py` | Reaction-threshold highlights, configurable channel/emoji/threshold, ignores |
| Leveling | `cog/leveling.py` | XP per message, level-up embeds, role rewards, `rank`, `leaderboard`, `xp` admin; exports `get_user_level()` |
| Community | `cog/community.py` | Suggestions with voting, to-dos, birthdays + daily announcements, counting game |
| Admin | `cog/admin.py` | Autoroles, announcements, nickname/rolecolor, emojiadd, invites, topic/channelname, `serverconfig`, prefixes |
| **Economy** | `cog/economy.py` | Wallets + banks, `daily` streaks, `weekly`, `work`, `crime`, `rob`, `gamble`, `slots`, `pay`, `richest` leaderboard, `economy set/add/remove/reset` admin; exports `credit`/`debit`/`get_account` for the casino |
| **Casino** | `cog/casino.py` | Interactive `blackjack` (Hit/Stand/Double buttons, dealer AI, 3:2 naturals), `roulette` (European wheel), `wheel` fortune multipliers, `casinostats`; bets play with economy coins |
| **Oracle** | `cog/oracle.py` | `tarot` (22 Major Arcana, upright/reversed), daily `horoscope` for 12 signs, `love` compatibility, `predict`, `aura` |
| **AFK** | `cog/afk.py` | `afk [reason]` set/clear, auto-reply when mentioned/replied (per-pair cooldown), auto-clear on return, `afkinfo`, `afklist` |

### Shared modules

- `ai_service.py` — the single AI gateway:
  - `load_ai_endpoints()` parses `ai.txt` (`Endpoint:`/`2Endpoint:`/`3Endpoint:`/`4Endpoint:` blocks; `api`, `api1`…`api9`, `api0` key slots; `#` comments; empty slots skipped).
  - Requests rotate round-robin over (endpoint, key) pairs; quota/rate-limit errors cool a pair down for `AI_QUOTA_COOLDOWN` and fail over to the next; when every pair is down, users get the "AI API is not working" ping.
  - `load_system_prompt()` reads `systemprompt.txt` (mtime-cached, comments stripped) and is the default system instruction for chat.
  - Per-user minute/daily limits, concurrency semaphore, request timeout, retries, `parse_json_object()`, `snapshot()` stats and `send_ai_error()`.
- `storage.py` — atomic JSON persistence under `data/` (`load_json`, `save_json`, `update_json`, `delete_file`); writes go to `.tmp` then `os.replace`.
- `emoji.py` — **every** emoji used by the bot lives here, including reusable lists (`NUMBER_EMOJIS`, `SLOT_SYMBOLS`, `MEDALS`, `ROCK_PAPER_SCISSORS`, `CARD_SUITS`). Replace values with custom emoji markup (e.g. `<:tick:123>`) to rebrand the whole bot.
- `utils.py` — `make_embed`, `success_embed`, `error_embed`, `warn_embed`, `info_embed`, `fancy_embed`, `mod_embed`, `stat_fields`, palette/gradient colours, `progress_bar`, `humanize_number`, `truncate`, `paginate`, duration parsing/formatting, `parse_color`, hierarchy/role checks. `FOOTER_BRAND = "Ally • Made by Neel Madanlal"` stamps the default footer on every embed.
- `cog/modlog.py::record_case()` — shared case recorder used by ban/kick/timeout/warn, ModPlus and AI Tasks.
- `cog/economy.py` helpers — `get_account`, `credit`, `debit`, `set_field` shared with the Casino cog.

### Runtime data — `data/` (gitignored)

- `settings.json` (prefixes), `economy.json` (wallets/banks/casino stats), `afk.json`
- `warnings.json`, `welcome.json`, `automod.json`, `autoresponders.json`, `reminders.json`, `reactionroles.json`, `giveaways.json`, `tickets.json`
- `tempbans.json`, `cases.json`, `modlog.json`, `mod_notes.json`
- `profiles.json`, `tags.json`, `starboard.json`
- `levels.json`, `level_roles.json`, `level_settings.json`
- `suggestions.json`, `todos.json`, `birthdays.json`, `counting.json`, `autorole.json`

All writes are atomic (`.tmp` + `os.replace`).

## Configuration files

| File | Tracked? | Purpose |
|---|---|---|
| `.env` | no (gitignored) | TOKEN, PREFIX, optional GEMINI_API_KEY + AI tuning |
| `ai.txt` | no (gitignored) | Live endpoints + API keys (4 blocks × 11 slots) |
| `ai.example.txt` | yes | Blank template documenting the ai.txt format |
| `systemprompt.txt` | yes | Ally's chat personality (hot-reloaded) |
| `token.txt`, `gemini_key.txt` | no (gitignored) | Legacy single-value fallbacks |

## Tests

- `tests/test_utils.py` — embed helpers, durations, text splitting, AI limit pings, JSON parsing, safe evaluator, tempban retry.
- `tests/test_project.py` — required files, full cog load (37 cogs / 235+ commands), new-cog command registry, mention/per-guild prefixes, single model, ai.txt parsing, key rotation/cooldown, system prompt loading, gitignore secrets, credit branding, file count (≥50).
- Both run fully offline (no token, no network): `.venv/bin/python tests/...` or `make test`.

## Adding a new cog

1. Create `cog/mycog.py` with a `commands.Cog` and `async def setup(bot)`.
2. Use `utils` embed helpers, constants from `emoji.py` (no inline emoji literals) and `storage` for persistence.
3. Check command names/aliases don't collide (registry-wide, including aliases) — register in `COG_NAMES` in `main.py`.
4. Add the cog to `COG_CATEGORY` in `cog/help.py` and regenerate `docs/COMMANDS.md`.
5. Update `tests/test_project.py` (REQUIRED_COGS, expected commands, counts) and run `make test`.

## Design constraints

- Only `gemini-3.1-flash-lite` is used for AI responses (no model fallback list).
- All AI features go through `AIService` so limits, rotation, cooldowns and error pings are consistent.
- Discord-only since 1.5.0 — no web server, no open ports.
- Every database/config write is atomic (`.tmp` + `os.replace`).
- Secrets never leave the machine: `.env`, `ai.txt`, `token.txt` are gitignored and never logged.
- AI Tasks never bypass Discord permissions or role hierarchy; only allowlisted actions can run.
- Credit: default embed footer, AI embeds and docs say **Made by Neel Madanlal**.