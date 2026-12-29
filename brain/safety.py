"""Output safety: redact leaked secrets and block configured words from AI answers.

Runs over every brain response before it reaches a user, so a model can never
paste an API key, token or password back into Discord. Guilds can extend the
blocked-word list via cog/brains.py.
"""

from __future__ import annotations

import re
from typing import Any

from storage import load_json, save_json

SAFETY_KEY = "brain_safety"
REDACTED = "[redacted]"

# Secret-shaped strings that must never leave the bot.
SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{10,}"),  # Google API keys
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),  # OpenAI/Anthropic-style keys
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{16,}"),  # Anthropic keys
    re.compile(r"gsk_[A-Za-z0-9_\-]{16,}"),  # OpenAI admin keys
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),  # GitHub PATs
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}"),  # Slack tokens
    re.compile(r"[\w\-]{20,24}\.[\w\-]{6}\.[\w\-]{25,}"),  # Discord-style tokens
    re.compile(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*\S{8,}"),  # key=value leaks
]

DEFAULT_CONFIG: dict[str, Any] = {"enabled": True, "blocked": []}


def _config() -> dict[str, Any]:
    raw = load_json(SAFETY_KEY, {})
    if not isinstance(raw, dict):
        raw = {}
    config = dict(DEFAULT_CONFIG)
    config.update({k: v for k, v in raw.items() if k in DEFAULT_CONFIG})
    if not isinstance(config.get("blocked"), list):
        config["blocked"] = []
    return config


def _save(config: dict[str, Any]) -> None:
    save_json(SAFETY_KEY, config)


def sanitize(text: str) -> str:
    """Strip secret-shaped strings from an AI response."""
    if not text:
        return text
    for pattern in SECRET_PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text


def blocked_match(text: str, blocked: list[str] | None = None) -> str | None:
    """Return the first blocked word found in text (case-insensitive), else None."""
    config = _config()
    words = blocked if blocked is not None else config.get("blocked", [])
    lowered = (text or "").lower()
    for word in words:
        word = str(word).strip().lower()
        if word and word in lowered:
            return str(word)
    return None


def apply(text: str) -> tuple[str, str | None]:
    """Sanitize + blocklist check. Returns (safe_text, blocked_word_or_None)."""
    config = _config()
    safe = sanitize(text)
    if config.get("enabled", True):
        hit = blocked_match(safe)
        if hit:
            return "", hit
    return safe, None


def enabled() -> bool:
    return bool(_config().get("enabled", True))


def set_enabled(value: bool) -> None:
    config = _config()
    config["enabled"] = bool(value)
    _save(config)


def add_word(word: str) -> bool:
    word = str(word).strip().lower()
    if not word:
        return False
    config = _config()
    blocked = [str(w).lower() for w in config.get("blocked", [])]
    if word in blocked:
        return False
    blocked.append(word)
    config["blocked"] = blocked
    _save(config)
    return True


def remove_word(word: str) -> bool:
    word = str(word).strip().lower()
    config = _config()
    blocked = [str(w) for w in config.get("blocked", [])]
    if word not in blocked:
        return False
    blocked.remove(word)
    config["blocked"] = blocked
    _save(config)
    return True


def list_words() -> list[str]:
    return [str(w) for w in _config().get("blocked", [])]