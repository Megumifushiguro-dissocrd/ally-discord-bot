"""ChatGPT (OpenAI) provider."""

from __future__ import annotations

from brain.openai_compat import OpenAICompatProvider


class ChatGPTProvider(OpenAICompatProvider):
    name = "chatgpt"