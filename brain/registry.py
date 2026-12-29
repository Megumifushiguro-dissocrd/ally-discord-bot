"""Provider registry: canonical names, labels, default models and factories."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    from brain.base import BaseProvider
    from brain.config import ProviderConfig

# The Gemini model is pinned project-wide; overrides are ignored for it.
PINNED_MODELS = {"gemini": "gemini-3.1-flash-lite"}

DEFAULT_MODELS = {
    "gemini": "gemini-3.1-flash-lite",
    "chatgpt": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "groq": "llama-3.3-70b-versatile",
    "openrouter": "meta-llama/llama-3.3-70b-instruct",
    "kimi": "moonshot-v1-8k",
}

DEFAULT_BASE_URLS = {
    "chatgpt": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "kimi": "https://api.moonshot.ai/v1",
}

PROVIDER_LABELS = {
    "gemini": "Gemini",
    "chatgpt": "ChatGPT",
    "anthropic": "Anthropic",
    "groq": "Groq",
    "openrouter": "OpenRouter",
    "kimi": "Kimi",
}


def default_model(name: str) -> str:
    return PINNED_MODELS.get(name) or DEFAULT_MODELS.get(name, "")


def base_url(name: str, override: str = "") -> str:
    return override or DEFAULT_BASE_URLS.get(name, "")


def build_provider(name: str, cfg: "ProviderConfig", **kwargs: Any) -> "BaseProvider":
    """Instantiate a provider by canonical name (lazy imports keep startup fast)."""
    if name == "gemini":
        from brain.gemini import GeminiProvider

        return GeminiProvider(cfg, **kwargs)
    if name == "anthropic":
        from brain.anthropic import AnthropicProvider

        return AnthropicProvider(cfg, **kwargs)
    if name == "chatgpt":
        from brain.openai import ChatGPTProvider

        return ChatGPTProvider(cfg, **kwargs)
    if name == "groq":
        from brain.groq import GroqProvider

        return GroqProvider(cfg, **kwargs)
    if name == "openrouter":
        from brain.openrouter import OpenRouterProvider

        return OpenRouterProvider(cfg, **kwargs)
    if name == "kimi":
        from brain.kimi import KimiProvider

        return KimiProvider(cfg, **kwargs)
    raise KeyError(f"unknown provider: {name}")