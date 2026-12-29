"""Groq provider (fast open-model inference, OpenAI-compatible API)."""

from __future__ import annotations

from brain.openai_compat import OpenAICompatProvider


class GroqProvider(OpenAICompatProvider):
    name = "groq"