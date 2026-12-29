# Hosting guide

Ally consists of two processes:

1. **Bot** — `python3 main.py` (Discord gateway + Gemini)
2. **Web dashboard** — `python3 web.py` (HTTP server for pages and `/api/status`, `/api/config`)

You can run them separately or together with `./start.sh all`.

## `dashboard.json`

`dashboard.json` is the single source of truth for the web target:

```json
{
  "host": "127.0.0.1",
  "port": 8000,
  "url": "http://127.0.0.1:8000",
  "title": "Ally Dashboard"
}
```

| Key | Type | Meaning |
|---|---|---|
| `host` | string | Address `web.py` binds to. `127.0.0.1` = local/phone only. On a hosting site where the proxy must reach the app, set `0.0.0.0` or the platform-provided host. |
| `port` | number | Port to listen on. The `PORT` env var overrides it (useful on hosting panels that inject a port). |
| `url` | string | Public target URL for the dashboard. Sent through `/api/config`; shown on the dashboard "Hosting target" panel. Update this to your hosting domain. |
| `title` | string | Label/title included in `/api/config` (and available as `{{TITLE}}` in HTML templates). |

> The dashboard's browser JavaScript always calls relative paths (`/api/status`, `/api/config`), so it works behind any domain or reverse proxy without edits.

## Option A — Hosting panel (file upload / Git deploy)

Upload or connect the repository including `cog/`, `web/`, `docs/`, `dashboard.json`, `web.py`, `main.py`, `requirements.txt` and helper files.

Install command:

```bash
pip install -r requirements.txt
```

Start commands depend on what your panel supports:

- If the panel runs **one process**, use `python3 main.py` and start the dashboard as a separate app/daemon, or use `./start.sh all` if background child processes are allowed.
- If the panel supports a **Procfile**, it can read:
  ```text
  bot: python3 main.py
  web: python3 web.py
  ```
- Set the web app's start command to `python3 web.py` and ensure the panel's port env var or `dashboard.json` matches the exposed port.
- Set environment variables `TOKEN`, `GEMINI_API_KEY` and optionally `PREFIX` in the panel (or upload `.env`, never commit it).

Edit `dashboard.json` so `url` matches your hosting site URL, for example:

```json
{
  "host": "0.0.0.0",
  "port": 8000,
  "url": "https://ally.example.com",
  "title": "Ally Dashboard"
}
```

## Option B — Docker / Compose

```bash
cp .env.example .env    # fill in secrets
docker compose up -d --build
```

- The app listens on container port `8000`.
- Compose maps `127.0.0.1:8000:8000` by default; change the host side to `8000:8000` (or put a reverse proxy in front) for public hosting.
- Only `data/` is mounted as a volume so JSON state survives restarts. Add a mount for `status.json` only if you need it outside the container.
- `.dockerignore` excludes `.env` and key files so secrets are not baked into the image; pass them with `env_file` or platform environment variables.

Dockerfile command defaults to `./start.sh all`. To run one process per container, override the command to `./start.sh bot` or `./start.sh web`.

## Option C — Process manager (systemd / supervisor)

Two services sharing the same working directory:

```ini
[Service]
WorkingDirectory=/opt/ally
EnvironmentFile=/opt/ally/.env
ExecStart=/opt/ally/.venv/bin/python /opt/ally/main.py
Restart=always
```

```ini
[Service]
WorkingDirectory=/opt/ally
ExecStart=/opt/ally/.venv/bin/python /opt/ally/web.py
Restart=always
```

Or one service using `ExecStart=/opt/ally/start.sh all`.

## Reverse proxy (nginx example)

```nginx
server {
    listen 80;
    server_name ally.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Health check: `GET /api/status` returns JSON; `"online": true` means the bot has written `status.json` within the last 35 seconds.

## Ports and environment variables

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | from `dashboard.json` (`8000`) | Overrides dashboard port |
| `TOKEN` | — | Discord bot token |
| `GEMINI_API_KEY` | — | Gemini API key |
| `PREFIX` | `!` | Command prefix |
| `STREAM_URL` | `https://www.twitch.tv/ally` | Streaming activity URL |
| `AUTO_VENV` | `1` | Set to `0` in `start.sh` to skip automatic `.venv` creation |

## Phone/local notes

- Keep `host` at `127.0.0.1` so the dashboard is only reachable from the phone browser at `http://127.0.0.1:8000`.
- Stop old bot/web processes before starting new ones to avoid duplicate Discord connections and memory pressure.
- `.env` and online `.env` snippets are gitignored; double-check before pushing a fork.
