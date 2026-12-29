"""Ally Brain — multi-provider AI layer.

Supports Gemini, ChatGPT (OpenAI), Anthropic (Claude), Groq, OpenRouter and
Kimi (Moonshot) API keys from `brains.txt`, with priority routing, per-key
quota cooldowns, response caching, conversation memory and output safety
filtering. `ai_service.AIService` is the thin facade the cogs use.
"""

from brain.config import (
    AI_CONFIG_FILE,
    BRAINS_CONFIG_FILE,
    DEFAULT_ENDPOINT,
    BrainConfig,
    ProviderConfig,
    ai_keys_configured,
    load_ai_endpoints,
    load_brain_config,
    load_system_prompt,
)
from brain.errors import (
    BrainError,
    BrainKeyError,
    BrainQuota,
    BrainTimeout,
    BrainUnavailable,
)
from brain.service import BrainResult, BrainService

__all__ = [
    "AI_CONFIG_FILE",
    "BRAINS_CONFIG_FILE",
    "DEFAULT_ENDPOINT",
    "BrainConfig",
    "ProviderConfig",
    "ai_keys_configured",
    "load_ai_endpoints",
    "load_brain_config",
    "load_system_prompt",
    "BrainError",
    "BrainKeyError",
    "BrainQuota",
    "BrainTimeout",
    "BrainUnavailable",
    "BrainResult",
    "BrainService",
]