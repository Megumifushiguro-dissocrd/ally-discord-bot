# Ally — AI Discord Bot

Ally is a multi-feature Discord bot powered by **Gemini 3.1 Flash Lite**, with a cog-based command system and a live local web dashboard.

- **20 cogs · 63 project files · 50 commands**
- Prefix commands with rotating presence (**Playing**, **Watching**, **Listening**, **Streaming**)
- AI chat: mention Ally, reply to it, or use `!ask`
- Full moderation, community, utility and fun toolkits
- Consistent "insane" embed styling from a central emoji module and embed helpers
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
| `PREFIX` | No | Command prefix, default `!` |
| `STREAM_URL` | No | URL used by the Streaming presence activity |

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

- **Moderation:** `!ban`, `!unban`, `!banlist`, `!kick`, `!timeout`, `!untimeout`, `!warn`, `!warnings`, `!delwarn`, `!clearwarnings`, `!purge`, `!slowmode`
- **AutoMod:** `!automod invites`, `!automod addword`, `!automod removeword`
- **Community:** `!welcome`, `!dm`, `!reactionrole`, `!giveaway`, `!ticket`, `!remind`, `!role`
- **Chat:** `!ask`, `!poll`, `!autoresponder`, `!8ball`, `!coinflip`, `!roll`, `!choose`, `!embed`, `!say`
- **Utility:** `!help`, `!ping`, `!avatar`, `!userinfo`, `!serverinfo`, `!botinfo`

Full reference: [docs/COMMANDS.md](docs/COMMANDS.md).

## Project layout

```text
main.py              Discord bot entrypoint, cog loader, activities, status writer
web.py               aiohttp dashboard server using dashboard.json
dashboard.json       Dashboard host/port/url/title
utils.py             Embed builders, duration parsing, hierarchy checks
emoji.py             Central emoji variables used across embeds
start.sh             Launch all / bot / web
Dockerfile           Container image
docker-compose.yml   Compose service wiring
Procfile             Process definitions for hosting panels
Makefile             install / run / test / compile helpers
cog/                 20 feature cogs (ai, ban, kick, timeout, dm, warn, welcome, ...)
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
