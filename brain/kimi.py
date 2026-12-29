"""Kimi (Moonshot AI) provider — OpenAI-compatible chat/completions."""

from __future__ import annotations

from brain.openai_compat import OpenAICompatProvider


class KimiProvider(OpenAICompatProvider):
    name = "kimi"