# Hosting guide

Ally is a single long-running Discord bot process (**Made by Neel Madanlal**). Since 1.5.0 there is no website — host one process and you're done.

## What to upload / connect

Upload or connect the repository including `cog/`, `docs/`, `main.py`, `ai_service.py`, `emoji.py`, `utils.py`, `storage.py`, `requirements.txt`, `systemprompt.txt`, `ai.example.txt` and `start.sh`.

Your secrets (`token.txt`, `.env`, `ai.txt`) are gitignored — add them on the host through its environment/secret settings or file manager:

| Secret | Where |
|---|---|
| Discord token | `.env` → `TOKEN="..."` (or `token.txt`) |
| AI keys | `ai.txt` (Gemini endpoints) and/or `brains.txt` (six providers) — or `.env` → `GEMINI_API_KEY` |
| Personality | `systemprompt.txt` (optional, ships with a default) |

## Run command

```bash
./start.sh
```

or directly `python3 main.py`. The launcher re-execs with `.venv/bin/python` when a virtualenv exists; on most hosts plain `python3` plus `pip install -r requirements.txt` is enough.

## Platform notes

- **One process:** point the platform at `python3 main.py` (or `./start.sh`). The `Procfile` already declares `bot: python3 main.py`.
- **Docker:** `docker compose up -d` builds the image and runs the bot. Mount your secrets as files or pass them via environment:
  ```yaml
  volumes:
    - ./data:/app/data
    - ./ai.txt:/app/ai.txt:ro
    - ./brains.txt:/app/brains.txt:ro
    - ./systemprompt.txt:/app/systemprompt.txt:ro
  ```
  The image is larger than a text-only bot because `imageio-ffmpeg` bundles the
  ffmpeg binary (music) and `davey` ships a native voice-encryption wheel — both
  are required for `!play` and encrypted voice.
- **Phone / Termux-style environments:** works fine — Ally is one process and uses little memory. Avoid running multiple copies; Discord rejects two live gateways for one token.
- **Restart policy:** use the platform's auto-restart (or `restart: unless-stopped` in compose). Ally writes runtime state atomically to `data/`, so restarts are safe.
- **Intents:** enable Message Content and Server Members intents in the Discord Developer Portal regardless of host.

## Updating

```bash
git pull
.venv/bin/pip install -r requirements.txt   # if dependencies changed
# restart the process
```

`ai.txt`, `systemprompt.txt`, `.env` and `data/` are yours — updates never overwrite them.