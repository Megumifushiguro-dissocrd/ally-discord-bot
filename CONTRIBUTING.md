# Contributing to Ally

Thanks for helping improve Ally! Keep changes focused, tested and friendly.

## Getting set up

1. Fork and clone the repository.
2. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your own test bot token and Gemini API key.
4. Do **not** commit `.env`, `token.txt`, `gemini_key.txt`, `.gh_token`, `data/` runtime files or `status.json`.

## Making changes

- **Cogs** live in `cog/`. Each file defines a `commands.Cog` subclass and an `async def setup(bot)`.
  Register new cogs in `COG_NAMES` in `main.py`.
- **Embeds** should use `utils.make_embed`, `success_embed`, `error_embed`, `warn_embed`, `info_embed` or `mod_embed`, with emoji from `emoji.py`.
- **Web pages** live in `web/`. Shared CSS/JS helpers belong in `web/_web.js`; add new routes in `web.py`.
- **Dashboard settings** belong in `dashboard.json` (`host`, `port`, `url`, `title`).
- Keep code Python 3.10+ compatible (the project targets Python 3.12).

## Checks

```bash
make compile
make test
```

Or directly:

```bash
.venv/bin/python -m py_compile main.py web.py utils.py emoji.py cog/*.py
.venv/bin/python tests/test_utils.py
.venv/bin/python tests/test_project.py
```

## Pull requests

- Describe what changed and why.
- Include commands or pages affected.
- Confirm `make compile` and `make test` pass.
- Never include real secrets or tokens in commits, screenshots or logs.
