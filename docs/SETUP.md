# Setup guide

Ally runs on Linux, macOS or inside a container with Python 3.10+ (3.12 recommended). It works on a phone through Termux/Ubuntu-style environments as well. Ally is a **single Discord bot process** — since 1.5.0 there is no website or dashboard to run, which keeps memory usage low.

**Made by Neel Madanlal.**

## 1. Prerequisites

- Python 3.10 or newer with `venv`
- Git (optional, for cloning)
- A Discord bot application from the [Discord Developer Portal](https://discord.com/developers/applications)
- At least one AI API key (see step 5 — `ai.txt`)

## 2. Install

```bash
cd /root/projects
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Dependencies: `discord.py[voice]` (2.7+), `davey` (voice encryption), `google-genai`, `aiohttp`, `python-dotenv`, plus the music stack `yt-dlp`, `imageio-ffmpeg` (bundles the ffmpeg binary) and `psutil`.

## 3. Discord Developer Portal setup

1. Open your application → **Bot**.
2. Copy the bot token (reset it if it was ever shared).
3. Under **Privileged Gateway Intents**, enable:
   - **Message Content Intent** — required for prefix and AI commands
   - **Server Members Intent** — required for welcome messages, AFK replies and member lookups
4. Under **OAuth2 → URL Generator**, select scopes `bot` and `applications.commands`, and permissions `117824` (or the specific moderation/management permissions you want). Expansion features may also need Manage Roles, Manage Expressions (for `emojiadd`), Manage Nicknames, Manage Channels and Create Invite. Economy/casino need no extra Discord permissions — they track coins locally.
5. Use the generated URL to invite Ally to your server.

## 4. Configure `.env`

Copy the example and fill in real values:

```bash
cp .env.example .env
```

```env
TOKEN="your-discord-bot-token"
PREFIX="!"
```

Optional: `STREAM_URL` changes the Streaming activity target URL. AI usage limits can be tuned with `AI_USER_LIMIT` (default `8` requests per window), `AI_USER_WINDOW` (default `60` seconds), `AI_USER_DAILY_LIMIT` (default `150` per UTC day) and `AI_QUOTA_COOLDOWN` (default `60` seconds after a quota/rate-limit error). When a limit or API failure hits, Ally pings the user and says the AI API is not working.

If `.env` still has placeholder text, Ally falls back to `token.txt` or `gemini_api_key.txt`/`gemini_key.txt` for compatibility. Those files are gitignored and only used for local convenience.

## 5. Configure `ai.txt` (endpoints & API keys)

Ally reads its AI credentials from `ai.txt` in the project root — up to **4 endpoint blocks × 11 key slots** each (`api`, `api1` … `api9`, `api0`). A blank template ships in the repo as `ai.example.txt`; copy it:

```bash
cp ai.example.txt ai.txt
```

```ini
Endpoint:
api: AIzaSy-your-main-key
api1: AIzaSy-your-backup-key

2Endpoint:
api:

3Endpoint:
4Endpoint:
```

- Delete or leave empty any slot you don't use — empty lines are skipped.
- Keys rotate round-robin; a key that hits its quota is cooled down for `AI_QUOTA_COOLDOWN` seconds and the next key takes over automatically.
- A blank `Endpoint:` line uses the default endpoint `https://generativelanguage.googleapis.com`; put a custom base URL after the colon if you host a compatible proxy.
- `ai.txt` is **gitignored** — your keys are never committed.
- `GEMINI_API_KEY` in `.env` (or `gemini_key.txt`) still works as a single-key fallback when `ai.txt` has no keys.
- The AI model stays `gemini-3.1-flash-lite` on every endpoint.

## 6. Configure `systemprompt.txt` (personality)

Edit `systemprompt.txt` to change how Ally talks in AI chat. Lines starting with `#` are comments. Changes apply to the next AI message — no restart needed. AI Tasks and AI Tools use their own strict prompts so automation stays reliable.

## 7. Run Ally

```bash
./start.sh
```

`main.py` and `start.sh` re-exec with `.venv/bin/python` when it exists, so plain `python3 main.py` works too.

## 8. (Optional) Configure `brains.txt` — six AI providers

Copy `brains.example.txt` to `brains.txt` and add keys for any of **Gemini,
ChatGPT, Anthropic, Groq, OpenRouter, Kimi**. Ally routes around dead/quota'd
keys automatically (`Priority:` sets the fallback order). Gitignored like
`ai.txt`. Full guide: `docs/BRAIN.md`.

## 9. Verify

- Bot log shows `Logged in as Ally#...` and each `Loaded cog: ...` line (42 cogs / 274 commands).
- In Discord: `!ping`, `!help`, `!daily`, `!tarot`, `!brains`.
- Music check (needs a voice channel): `!play lofi` — the first run downloads via yt-dlp and converts with the bundled ffmpeg (`imageio-ffmpeg`).
- Run offline checks (no token needed):
  ```bash
  make test
  ```

## Troubleshooting

| Problem | Fix |
|---|---|
| `No bot token found` | Fill `TOKEN` in `.env` (or create `token.txt`) |
| `No AI API key found` | Fill a key into `ai.txt` (any `api:` slot) or set `GEMINI_API_KEY` in `.env` |
| `Discord requires privileged intents` | Enable Message Content **and** Server Members intents in the portal |
| `Discord rejected the token` | Reset/copy the token again; remove quotes/spaces |
| AI answers are slow / unavailable | Keys are retried and rotated; if every endpoint fails or hits quota, Ally pings the user that the AI API is not working and cools down for `AI_QUOTA_COOLDOWN` seconds |
| "AI API limit reached" pings | The user hit `AI_USER_LIMIT` in `AI_USER_WINDOW` seconds or `AI_USER_DAILY_LIMIT` in a day; raise the env values, add more keys to `ai.txt`, or wait for the reset |
| Commands ignore @mentions | Enable Message Content Intent |
| Blackjack buttons dead after a while | Views expire after 3 minutes — start a new hand |