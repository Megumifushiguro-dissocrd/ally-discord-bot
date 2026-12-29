# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 1.2.x | Yes |
| 1.1.x | Security fixes only |
| 1.0.x | No |

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Instead, use the repository's GitHub **Security → Report a vulnerability** advisory feature, or contact the maintainer privately. Include:

- A description of the issue and its impact
- Steps to reproduce
- Affected files or endpoints
- Any suggested fix

You can expect an initial response within a few days.

## Secrets and sensitive data

This repository must never contain:

- `.env`
- `token.txt`, `gemini_key.txt`, `gemini_api_key.txt`
- `.gh_token`
- `data/*.json` runtime configuration
- `status.json` (contains live server names/member counts)

All of these are listed in `.gitignore`. If a secret is ever committed, **rotate it immediately** (Discord Developer Portal for the bot token, Google AI Studio for the Gemini key, GitHub settings for any PAT) and purge it from git history.

## Operational notes

- `web.py` binds to `host` from `dashboard.json` (default `127.0.0.1`). Only change `host` to `0.0.0.0` on a trusted host or behind a proper reverse proxy/firewall.
- The dashboard exposes read-only status information (`/api/status`, `/api/config`). It does not expose tokens or API keys.
- The bot requires the **Message Content** and **Server Members** privileged intents. Grant only the permissions Ally needs (invite permission integer `117824`).
- Never paste tokens into Discord chat, issues or logs.
