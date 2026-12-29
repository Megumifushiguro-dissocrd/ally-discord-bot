"""Per-user conversation memory so AI chat keeps short-term context.

Stores the last few exchanges per user in data/brain_memory.json (size-capped)
and renders them as a compact context block injected into the system prompt.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Any

from storage import load_json, save_json

MEMORY_KEY = "brain_memory"
MAX_EXCHANGES = 6  # user+assistant pairs kept per user
MAX_CHARS = 600  # per stored message
IDLE_TTL = 3600 * 6  # forget users after 6 hours of silence

_memory: dict[str, deque] = {}
_last_seen: dict[str, float] = {}


def _load() -> None:
    global _memory
    raw = load_json(MEMORY_KEY, {})
    if not isinstance(raw, dict):
        raw = {}
    now = time.time()
    _memory = {}
    for user_id, entries in raw.items():
        if not isinstance(entries, list):
            continue
        recent = [e for e in entries if isinstance(e, (list, tuple)) and len(e) == 2]
        if not recent:
            continue
        _memory[str(user_id)] = deque((str(role), str(text)) for role, text in recent[-MAX_EXCHANGES * 2 :])
        _last_seen[str(user_id)] = now


def _persist() -> None:
    snapshot = {user_id: list(entries) for user_id, entries in _memory.items() if entries}
    save_json(MEMORY_KEY, snapshot)


_load()


def remember(user_id: int | str, role: str, text: str) -> None:
    """Store one exchange turn (role: 'user' or 'model')."""
    text = (text or "").strip()
    if not text:
        return
    key = str(user_id)
    entries = _memory.setdefault(key, deque())
    entries.append((role, text[:MAX_CHARS]))
    while len(entries) > MAX_EXCHANGES * 2:
        entries.popleft()
    _last_seen[key] = time.time()
    _prune()
    _persist()


def recall(user_id: int | str, limit: int = MAX_EXCHANGES) -> str:
    """Render the user's recent conversation as a context block (empty when none)."""
    key = str(user_id)
    entries = _memory.get(key)
    if not entries:
        return ""
    lines = [f"{role.capitalize()}: {text[:MAX_CHARS]}" for role, text in list(entries)[-limit * 2 :]]
    return "Recent conversation with this user:\n" + "\n".join(lines)


def clear(user_id: int | str) -> bool:
    key = str(user_id)
    existed = key in _memory and bool(_memory[key])
    _memory.pop(key, None)
    _last_seen.pop(key, None)
    _persist()
    return existed


def _prune() -> None:
    now = time.time()
    for key in [k for k, seen in _last_seen.items() if now - seen > IDLE_TTL]:
        _memory.pop(key, None)
        _last_seen.pop(key, None)


def active_users() -> int:
    _prune()
    return len(_memory)