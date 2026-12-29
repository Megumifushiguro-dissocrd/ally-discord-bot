# Ally — AI Discord Bot

Ally is a multi-feature Discord bot powered by **Gemini 3.1 Flash Lite**, with a cog-based command system and a live local web dashboard.

- **33 cogs · 78 project files · 214 commands**
- Prefix commands **and mention commands** — `@Ally ban @user spamming` works exactly like `!ban @user spamming`
- **AI Plus:** AI chat (mention, reply, `!ask`), `@Ally task <request>` AI tasks with permission-checked execution, 14 AI tool commands, per-user limits and quota cooldown that ping the user with a clear **AI API is not working** message
- **Expansion pack:** ModPlus, ModLog/cases/staff notes/snipe, server insight, member profiles & bios, tools/text toys, FunPlus games, tags, starboard, leveling, suggestions, to-dos, birthdays, counting game, autoroles and server admin controls
- Rotating presence (**Playing**, **Watching**, **Listening**, **Streaming**)
- Consistent "insane" gradient embed styling from a central emoji module and embed helpers (progress bars, status cards, ribbons, thumbnails, rich fields)
- Multi-page dashboard served locally from `dashboard.json` (`host`, `port`, `url`, `title`)
- **Liquid Glass UI** — frosted glass surfaces, grain texture, specular highlights, aurora backdrop and motion across every page

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # then fill in TOKEN and GEMINI_API_KEY
python3 main.py           # start the bot
python3 web.py            # start the dashboard (separate terminal)
```

Or start both together:

```bash
./start.sh all            # bot + web
./start.sh bot            # bot only
./start.sh web            # dashboard only
```

`main.py` and `web.py` automatically re-run themselves with `.venv/bin/python` when the virtual environment exists, so `python3 main.py` just works.

## Configuration

### `.env`

```env
TOKEN="Add Your token"
GEMINI_API_KEY="Add Your Gemini API key"
PREFIX="!"
```

| Variable | Required | Description |
|---|---|---|
| `TOKEN` | Yes | Discord bot token from the Developer Portal |
| `GEMINI_API_KEY` | Yes | Google Gemini API key (model is fixed to `gemini-3.1-flash-lite`) |
| `PREFIX` | No | Command prefix, default `!` (also changeable per server with `setprefix`) |
| `STREAM_URL` | No | URL used by the Streaming presence activity |
| `AI_USER_LIMIT` | No | AI requests per user per rolling window (default `8`) |
| `AI_USER_WINDOW` | No | Rolling window length in seconds (default `60`) |
| `AI_USER_DAILY_LIMIT` | No | AI requests per user per UTC day (default `150`) |
| `AI_QUOTA_COOLDOWN` | No | Seconds the AI cools down after a Gemini quota/rate-limit error (default `60`) |

For backward compatibility the bot also reads `token.txt` and `gemini_key.txt` when `.env` contains placeholders. Never commit any of those files — `.env` and the key files are gitignored.

### `dashboard.json`

```json
{
  "host": "127.0.0.1",
  "port": 8000,
  "url": "http://127.0.0.1:8000",
  "title": "Ally Dashboard"
}
```

| Field | Description |
|---|---|
| `host` | Bind address for the dashboard server (default `127.0.0.1` for local/phone use) |
| `port` | Port the dashboard listens on (overridable with the `PORT` env var) |
| `url` | Target URL for the dashboard, exposed through `/api/config` |
| `title` | Display title used in config responses |

See [docs/HOSTING.md](docs/HOSTING.md) for hosting panels, Docker, Procfile and reverse proxies.

## Web dashboard

Run `python3 web.py` and open the `url` from `dashboard.json` (default `http://127.0.0.1:8000`).

| Page | Path | Description |
|---|---|---|
| Landing | `/` (also `/_web.html`) | Hero, live stats, example chat, feature highlights |
| Features | `/features` | Every system Ally brings, grouped by category |
| Commands | `/commands` | Searchable command reference with category filter |
| Dashboard | `/dashboard` | Live stats, loaded cogs, all commands, hosting target |
| Servers | `/servers` | Servers Ally is in, with icons and member counts |
| Not found | any unknown path | Styled `404.html` |

APIs and assets: `/api/status` (live bot status from `status.json`), `/api/config` (from `dashboard.json`), `/glass.css` (Liquid Glass design system), `/_web.js`, `/home.js`, `/dashboard.js`, `/servers.js`, `/commands.js`, `/favicon.svg`, `/logo.svg`, `/manifest.json`, `/robots.txt`.

All pages share `web/glass.css` for the glass texture styling and `web/_web.js` for status polling and header chrome, and link to each other.

## Commands

Use `!help` in Discord for the live list or open the `/commands` page. Highlights:

- **Mention commands & AI:** `@Ally <question>`, `@Ally <command>`, `@Ally task <plain-English request>`, `!ask`, `!task`, and AI tools like `!summarize`, `!translate`, `!explain`, `!rewrite`, `!code`
- **Moderation:** `!ban`, `!unban`, `!banlist`, `!kick`, `!timeout`, `!untimeout`, `!warn`, `!warnings`, `!delwarn`, `!clearwarnings`, `!purge`, `!slowmode`
- **Advanced moderation:** `!softban`, `!tempban`, `!massban`, `!voicemute`, `!deafen`, `!move`, `!disconnect`, `!lock`, `!unlock`, `!hide`, `!unhide`, `!modlog`, `!case`, `!cases`, `!note`, `!snipe`, `!editsnipe`
- **AutoMod:** `!automod invites`, `!automod addword`, `!automod removeword`
- **Community:** `!welcome`, `!dm`, `!reactionrole`, `!giveaway`, `!ticket`, `!remind`, `!role`, `!tag`, `!starboard`, `!rank`, `!leaderboard`, `!suggest`, `!todo`, `!birthday`, `!counting`, `!autorole`
- **Insight & tools:** `!profile`, `!bio`, `!serverstats`, `!channelinfo`, `!roleinfo`, `!audit`, `!timestamp`, `!calc`, `!color`, `!hash`, `!encode`, `!binary`, `!morse`, `!textstats`
- **Fun:** `!8ball`, `!coinflip`, `!roll`, `!choose`, `!rps`, `!slot`, `!trivia`, `!wyr`, `!ship`, `!rate`, `!joke`, `!hug`
- **Admin:** `!prefix`, `!setprefix`, `!resetprefix`, `!announce`, `!nickname`, `!rolecolor`, `!emojiadd`, `!createinvite`, `!topic`, `!channelname`, `!serverconfig`

Full reference: [docs/COMMANDS.md](docs/COMMANDS.md).

## Project layout

```text
main.py              Discord bot entrypoint, mention/prefix commands, cog loader, status writer
web.py               aiohttp dashboard server using dashboard.json
dashboard.json       Dashboard host/port/url/title
ai_service.py        Shared Gemini 3.1 Flash Lite client with user limits, quota cooldown and stats
storage.py           Atomic JSON persistence under data/
utils.py             Rich embed builders (gradient/liquid cards), progress bars, duration parsing, hierarchy checks
emoji.py             Central emoji variables used across embeds
start.sh             Launch all / bot / web
Dockerfile           Container image
docker-compose.yml   Compose service wiring
Procfile             Process definitions for hosting panels
Makefile             install / run / test / compile helpers
cog/                 33 feature cogs across AI, moderation, community, tools, fun and admin
web/                 HTML pages, glass.css, shared _web.js and page scripts, SVG icons
docs/                Setup, commands, hosting and architecture guides
tests/               Offline self-checks for helpers and project assets
```

## Tests

```bash
make test
# or
.venv/bin/python tests/test_utils.py
.venv/bin/python tests/test_project.py
```

## Documentation

- [Setup guide](docs/SETUP.md)
- [Command reference](docs/COMMANDS.md)
- [Hosting guide](docs/HOSTING.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## License

MIT — see [LICENSE](LICENSE).
