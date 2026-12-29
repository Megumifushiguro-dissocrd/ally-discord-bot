# Setup guide

Ally runs on Linux, macOS or inside a container with Python 3.10+ (3.12 recommended). It works on a phone through Termux/Ubuntu-style environments as well — keep only one bot and one web process running at a time to save memory.

## 1. Prerequisites

- Python 3.10 or newer with `venv`
- Git (optional, for cloning)
- A Discord bot application from the [Discord Developer Portal](https://discord.com/developers/applications)
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/)

## 2. Install

```bash
cd /root/projects
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Dependencies: `discord.py`, `google-genai`, `aiohttp`, `python-dotenv`.

## 3. Discord Developer Portal setup

1. Open your application → **Bot**.
2. Copy the bot token (reset it if it was ever shared).
3. Under **Privileged Gateway Intents**, enable:
   - **Message Content Intent** — required for prefix and AI commands
   - **Server Members Intent** — required for welcome messages and member lookups
4. Under **OAuth2 → URL Generator**, select scopes `bot` and `applications.commands`, and permissions `117824` (or the specific moderation/management permissions you want). Expansion features may also need Manage Roles, Manage Expressions (for `emojiadd`), Manage Nicknames, Manage Channels and Create Invite.
5. Use the generated URL to invite Ally to your server.

## 4. Configure `.env`

Copy the example and fill in real values:

```bash
cp .env.example .env
```

```env
TOKEN="your-discord-bot-token"
GEMINI_API_KEY="your-gemini-api-key"
PREFIX="!"
```

Optional: `STREAM_URL` changes the Streaming activity target URL. AI usage limits can be tuned with `AI_USER_LIMIT` (default `8` requests per window), `AI_USER_WINDOW` (default `60` seconds), `AI_USER_DAILY_LIMIT` (default `150` per UTC day) and `AI_QUOTA_COOLDOWN` (default `60` seconds after a Gemini quota/rate-limit error). When a limit or API failure hits, Ally pings the user and says the AI API is not working.

If `.env` still has placeholder text, Ally falls back to `token.txt`, `gemini_key.txt` or `gemini_api_key.txt` for compatibility. Those files are gitignored and only used for local convenience.

## 5. Configure `dashboard.json`

```json
{
  "host": "127.0.0.1",
  "port": 8000,
  "url": "http://127.0.0.1:8000",
  "title": "Ally Dashboard"
}
```

- `host` — bind address. Keep `127.0.0.1` for local/phone-only access.
- `port` — dashboard port; `PORT` environment variable overrides it.
- `url` — public target URL shown in `/api/config` and the dashboard "Hosting target" panel.
- `title` — dashboard title.

## 6. Run Ally

Bot only:

```bash
python3 main.py
```

Dashboard only:

```bash
python3 web.py
```

Both together:

```bash
./start.sh all
```

`main.py` and `web.py` re-exec with `.venv/bin/python` when it exists, so plain `python3` works.

Open the dashboard at the `url` from `dashboard.json` (default `http://127.0.0.1:8000`).

## 7. Verify

- Bot log shows `Logged in as Ally#...` and each `Loaded cog: ...` line (33 cogs / 214 commands).
- In Discord: `!ping`, `!help`, `!botinfo`.
- Dashboard: `/api/status` returns `"online": true` while the bot is running (status is refreshed every 10 seconds and treated as offline after 35 seconds).
- Run offline checks:
  ```bash
  make test
  ```

## Troubleshooting

| Problem | Fix |
|---|---|
| `No bot token found` | Fill `TOKEN` in `.env` (or create `token.txt`) |
| `No Gemini API key found` | Fill `GEMINI_API_KEY` in `.env` (or create `gemini_key.txt`) |
| `Discord requires privileged intents` | Enable Message Content **and** Server Members intents in the portal |
| `Discord rejected the token` | Reset/copy the token again; remove quotes/spaces |
| Dashboard says Offline | Start `python3 main.py`; check `status.json` updates every 10s |
| Dashboard port in use | Change `port` in `dashboard.json` or run `PORT=9000 python3 web.py` |
| AI answers are slow / unavailable | Gemini is retried once; if it still fails or hits quota, Ally pings the user that the AI API is not working and cools down for `AI_QUOTA_COOLDOWN` seconds |
| "AI API limit reached" pings | The user hit `AI_USER_LIMIT` in `AI_USER_WINDOW` seconds or `AI_USER_DAILY_LIMIT` in a day; raise the env values or wait for the reset |
