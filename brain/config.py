"""Configuration parsing: ai.txt (Gemini endpoints), brains.txt (providers) and systemprompt.txt."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AI_CONFIG_FILE = os.path.join(BASE_DIR, "ai.txt")
BRAINS_CONFIG_FILE = os.path.join(BASE_DIR, "brains.txt")
SYSTEM_PROMPT_FILE = os.path.join(BASE_DIR, "systemprompt.txt")

DEFAULT_ENDPOINT = "https://generativelanguage.googleapis.com"
DEFAULT_SYSTEM = (
    "You are Ally, a friendly and helpful Discord bot. "
    "Answer clearly and accurately, keep it reasonably concise, and use short paragraphs or bullet points."
)

# "Endpoint:", "2Endpoint:", "Endpoint 2:", "3 endpoint:" ... all open a new ai.txt block.
ENDPOINT_RE = re.compile(r"^(?:(\d+)\s*endpoint|endpoint\s*(\d+)?)\s*:\s*(.*)$", re.IGNORECASE)
# "api:", "api1:", ... "api0:" — up to 11 key slots per block.
KEY_RE = re.compile(r"^api\d{0,2}\s*:\s*(.*)$", re.IGNORECASE)
MODEL_RE = re.compile(r"^model\s*:\s*(.*)$", re.IGNORECASE)
URL_RE = re.compile(r"^(?:api_?url|base_?url|url|endpoint)\s*:\s*(.*)$", re.IGNORECASE)
PRIORITY_RE = re.compile(r"^priority\s*:\s*(.*)$", re.IGNORECASE)

# Provider section names (brains.txt) and their canonical ids.
PROVIDER_ALIASES = {
    "gemini": "gemini",
    "google": "gemini",
    "google ai": "gemini",
    "google ai studio": "gemini",
    "chatgpt": "chatgpt",
    "openai": "chatgpt",
    "gpt": "chatgpt",
    "anthropic": "anthropic",
    "claude": "anthropic",
    "groq": "groq",
    "openrouter": "openrouter",
    "open router": "openrouter",
    "kimi": "kimi",
    "moonshot": "kimi",
    "moonshot ai": "kimi",
}
DEFAULT_PRIORITY = ["gemini", "chatgpt", "groq", "anthropic", "openrouter", "kimi"]


def _clean_value(raw: str) -> str:
    value = (raw or "").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        value = value[1:-1].strip()
    return value


def _read_lines(path: str) -> list[str] | None:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()
    except OSError:
        return None


# ---- ai.txt (Gemini endpoints) ----------------------------------------------
def load_ai_endpoints(path: str | None = None) -> list[dict[str, Any]]:
    """Parse ai.txt into [{"url": str, "keys": [str, ...]}, ...].

    Empty key slots and endpoints without keys are skipped so users can delete
    lines freely. A missing file returns an empty list.
    """
    path = path or AI_CONFIG_FILE
    lines = _read_lines(path)
    if lines is None:
        return []
    endpoints: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = ENDPOINT_RE.match(stripped)
        if match:
            url = _clean_value(match.group(3) or "") or DEFAULT_ENDPOINT
            current = {"url": url, "keys": []}
            endpoints.append(current)
            continue
        match = KEY_RE.match(stripped)
        if match and current is not None:
            key = _clean_value(match.group(1) or "")
            if key:
                current["keys"].append(key)
    return [ep for ep in endpoints if ep["keys"]] or endpoints


def ai_keys_configured(path: str | None = None) -> bool:
    """True when ai.txt holds at least one non-empty API key."""
    return any(ep["keys"] for ep in load_ai_endpoints(path))


# ---- brains.txt (multi-provider keys) ----------------------------------------
@dataclass
class ProviderConfig:
    name: str
    keys: list[str] = field(default_factory=list)
    model: str = ""
    endpoint: str = ""


@dataclass
class BrainConfig:
    providers: dict[str, ProviderConfig] = field(default_factory=dict)
    priority: list[str] = field(default_factory=lambda: list(DEFAULT_PRIORITY))

    def configured(self) -> list[str]:
        """Providers with at least one key, in priority order."""
        ordered = [name for name in self.priority if name in self.providers and self.providers[name].keys]
        extras = [name for name in self.providers if name not in ordered and self.providers[name].keys]
        return ordered + extras

    def total_keys(self) -> int:
        return sum(len(provider.keys) for provider in self.providers.values())


def load_brain_config(path: str | None = None) -> BrainConfig:
    """Parse brains.txt: provider sections, 11 key slots, model/endpoint overrides, priority."""
    config = BrainConfig()
    lines = _read_lines(path or BRAINS_CONFIG_FILE)
    if lines is None:
        return config

    current: ProviderConfig | None = None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(";"):
            continue
        priority = PRIORITY_RE.match(stripped)
        if priority:
            names = [PART.strip().lower() for PART in re.split(r"[,;]", priority.group(1)) if PART.strip()]
            resolved = [PROVIDER_ALIASES.get(name, name) for name in names]
            if resolved:
                config.priority = resolved + [n for n in DEFAULT_PRIORITY if n not in resolved]
            continue
        # Provider section header: a known alias followed by a colon.
        header_match = re.match(r"^([A-Za-z0-9 ]+?)\s*:\s*$", stripped)
        if header_match:
            canonical = PROVIDER_ALIASES.get(header_match.group(1).strip().lower())
            if canonical:
                current = config.providers.setdefault(canonical, ProviderConfig(name=canonical))
                continue
        if current is None:
            continue
        key_match = KEY_RE.match(stripped)
        if key_match:
            key = _clean_value(key_match.group(1) or "")
            if key:
                current.keys.append(key)
            continue
        model_match = MODEL_RE.match(stripped)
        if model_match:
            current.model = _clean_value(model_match.group(1) or "")
            continue
        url_match = URL_RE.match(stripped)
        if url_match:
            current.endpoint = _clean_value(url_match.group(1) or "")
    return config


# ---- systemprompt.txt ----------------------------------------------------------
_system_prompt_cache: tuple[float, str] | None = None


def load_system_prompt(path: str | None = None) -> str:
    """Read systemprompt.txt (cached by mtime, comments stripped).

    Falls back to DEFAULT_SYSTEM when the file is missing or empty.
    """
    global _system_prompt_cache
    path = path or SYSTEM_PROMPT_FILE
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return DEFAULT_SYSTEM
    if _system_prompt_cache is not None and _system_prompt_cache[0] == mtime:
        return _system_prompt_cache[1] or DEFAULT_SYSTEM
    lines = _read_lines(path)
    if lines is None:
        return DEFAULT_SYSTEM
    text = "\n".join(line for line in lines if not line.strip().startswith("#")).strip()
    _system_prompt_cache = (mtime, text)
    return text or DEFAULT_SYSTEM