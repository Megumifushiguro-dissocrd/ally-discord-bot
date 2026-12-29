# Contributing to Ally

Thanks for helping improve Ally! Keep changes focused, tested and friendly.

## Getting set up

1. Fork and clone the repository.
2. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your own test bot token; copy `ai.example.txt` to `ai.txt` and add your test AI key.
4. Do **not** commit `.env`, `token.txt`, `gemini_key.txt`, `ai.txt`, `.gh_token`, `data/` runtime files or `status.json`.

## Making changes

- **Cogs** live in `cog/`. Each file defines a `commands.Cog` subclass and an `async def setup(bot)`.
  Register new cogs in `COG_NAMES` in `main.py`.
- **Embeds** should use `utils.make_embed`, `success_embed`, `error_embed`, `warn_embed`, `info_embed` or `mod_embed`, with emoji from `emoji.py` (never inline emoji literals — add a constant there instead).
- **AI calls** go through `ai_service.AIService` only (endpoint/key rotation from `ai.txt`, per-user limits, error pings). The model stays `gemini-3.1-flash-lite`.
- **Personality** lives in `systemprompt.txt`; chat features must honour it.
- Ally is Discord-only since 1.5.0 — there is no `web/` directory; do not re-add one without a design discussion.
- Keep code Python 3.10+ compatible (the project targets Python 3.12).

## Checks

```bash
make compile
make test
```

Or directly:

```bash
.venv/bin/python -m py_compile main.py utils.py emoji.py ai_service.py storage.py cog/*.py
.venv/bin/python tests/test_utils.py
.venv/bin/python tests/test_project.py
```

## Pull requests

- Describe what changed and why.
- Include commands or pages affected.
- Confirm `make compile` and `make test` pass.
- Never include real secrets or tokens in commits, screenshots or logs.
