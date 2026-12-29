"""OpenRouter provider (many models behind one OpenAI-compatible API)."""

from __future__ import annotations

from brain.openai_compat import OpenAICompatProvider


class OpenRouterProvider(OpenAICompatProvider):
    name = "openrouter"
    extra_headers = {
        "HTTP-Referer": "https://github.com/Megumifushiguro-dissocrd/ally-discord-bot",
        "X-Title": "Ally Discord Bot",
    }