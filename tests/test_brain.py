#!/usr/bin/env python3
"""Offline tests for the multi-provider AI brain. No network, no real keys."""

import asyncio
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from brain import safety as safety_mod  # noqa: E402
from brain.cache import ResponseCache  # noqa: E402
from brain.config import (  # noqa: E402
    BrainConfig,
    ProviderConfig,
    load_brain_config,
    load_system_prompt,
)
from brain.errors import BrainKeyError, BrainQuota, BrainTimeout, BrainUnavailable, classify  # noqa: E402
from brain.health import KeyHealth  # noqa: E402
from brain.registry import PINNED_MODELS  # noqa: E402
from brain.router import BrainRouter  # noqa: E402
from brain.service import BrainService  # noqa: E402


def _write_config(text: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    return path


SAMPLE = """
# comment
Priority: groq, kimi, gemini
Groq:
api: G1
api1: G2
model: llama-test
Kimi:
api:
Gemini:
model: should-be-ignored
api: AIzaFake
ChatGPT:
api: O1
Anthropic:
url: https://proxy.invalid
api: A1
OpenRouter:
"""


def test_config_parsing() -> None:
    path = _write_config(SAMPLE)
    try:
        cfg = load_brain_config(path)
        assert cfg.configured() == ["groq", "kimi"] or set(cfg.configured()) == {"groq", "chatgpt", "gemini", "anthropic"}
        # Priority first, then the rest with keys.
        assert cfg.configured()[0] == "groq"
        assert cfg.providers["groq"].keys == ["G1", "G2"]
        assert cfg.providers["groq"].model == "llama-test"
        assert cfg.providers["anthropic"].endpoint == "https://proxy.invalid"
        assert "openrouter" not in cfg.providers or not cfg.providers["openrouter"].keys
        assert cfg.priority[0] == "groq"
    finally:
        os.unlink(path)

    # Missing file → empty config, never an exception.
    empty = load_brain_config(path + ".missing")
    assert empty.providers == {} or all(not p.keys for p in empty.providers.values())


def test_model_pinning_and_overrides() -> None:
    path = _write_config(SAMPLE)
    try:
        cfg = load_brain_config(path)
        service = BrainService(fallback_key="")
        service.config = cfg
        service._build_providers()
        gemini = service.providers.get("gemini")
        assert gemini is not None
        assert gemini.model == PINNED_MODELS["gemini"] == "gemini-3.1-flash-lite"
        chatgpt = service.providers["chatgpt"]
        assert chatgpt.model == "gpt-4o-mini"  # default when no override
    finally:
        os.unlink(path)

    path2 = _write_config("ChatGPT:\nmodel: gpt-custom\napi: K\n")
    try:
        cfg2 = load_brain_config(path2)
        service2 = BrainService(fallback_key="")
        service2.config = cfg2
        service2._build_providers()
        assert service2.providers["chatgpt"].model == "gpt-custom"
    finally:
        os.unlink(path2)


def test_router_rotation_and_cooldown() -> None:
    cfg = BrainConfig(providers={"groq": ProviderConfig(name="groq", keys=["K1", "K2", "K3"])})
    health = KeyHealth(60)
    router = BrainRouter(cfg, health)
    first = router.next()
    assert first is not None and first[0] == "groq"
    health.mark_down(f"groq:{first[1]}", 60)
    second = router.next()
    assert second is not None and second[1] != first[1]
    health.mark_down(f"groq:{second[1]}", 60)
    third = router.next()
    assert third is not None and third[1] != second[1]
    health.mark_down(f"groq:{third[1]}", 60)
    assert router.next() is None, "all keys down"
    # Recovery: cooldown expiry makes the key usable again.
    health._down_until.clear()
    assert router.next() is not None


def test_health_error_window() -> None:
    health = KeyHealth(60)
    for _ in range(2):
        health.mark_error("groq:0")
        assert not health.is_down("groq:0")
    health.mark_error("groq:0")  # third failure cools the key
    assert health.is_down("groq:0")
    health.mark_success("groq:0")
    assert health.down_for("groq:0") > 0  # cooldown persists until expiry
    health.mark_down("groq:1", 5)
    assert health.down_for("groq:1") <= 5


def test_error_classification() -> None:
    class Http429(Exception):
        status = 429

    class Http500(Exception):
        status = 500

    assert isinstance(classify(Http429("slow down"), "groq"), BrainQuota)
    assert isinstance(classify(Http500("oops"), "groq"), BrainKeyError)
    assert isinstance(classify(TimeoutError("slow")), BrainTimeout)
    assert isinstance(classify(Exception("exceeded your current quota")), BrainQuota)
    assert isinstance(classify(Exception("random"), "x"), BrainKeyError)


def test_cache() -> None:
    cache = ResponseCache(ttl=60)
    key = ResponseCache.make_key("sys", "prompt", False, None)
    assert cache.get(key) is None
    cache.set(key, "answer")
    assert cache.get(key) == "answer"
    assert cache.hits == 1 and cache.misses == 1
    # Different context → different key.
    other = ResponseCache.make_key("other", "prompt", False, None)
    assert other != key
    # JSON mode never caches (separate key namespace via json flag).
    json_key = ResponseCache.make_key("sys", "prompt", True, None)
    assert json_key != key
    expired = ResponseCache(ttl=0.01)
    expired.set("k", "v")
    time.sleep(0.02)
    assert expired.get("k") is None


def test_safety_redaction() -> None:
    text = "keys: AIzaSyAbCDEF1234567890abcd and sk-ant-api03-abcdef123456789 plus ghp_abcdef1234567890abcdef"
    clean, blocked = safety_mod.apply(text)
    assert blocked is None
    assert "AIza" not in clean and "sk-ant" not in clean and "ghp_" not in clean
    assert clean.count("[redacted]") >= 3
    word = "zztestword"
    safety_mod.add_word(word)
    try:
        _, hit = safety_mod.apply(f"contains {word} inside")
        assert hit == word
        assert safety_mod.blocked_match("nothing here") is None
    finally:
        safety_mod.remove_word(word)


def test_memory_roundtrip() -> None:
    from brain import memory

    uid = 987654321
    memory.clear(uid)
    memory.remember(uid, "user", "first question")
    memory.remember(uid, "model", "first answer")
    context = memory.recall(uid)
    assert "first question" in context and "first answer" in context
    memory.clear(uid)
    assert memory.recall(uid) == ""


def test_system_prompt_unchanged_api() -> None:
    prompt = load_system_prompt()
    assert prompt and "Ally" in prompt
    # Comments are stripped.
    assert not prompt.lstrip().startswith("#")


def test_service_without_keys() -> None:
    service = BrainService(fallback_key="")
    assert not service.has_brain
    try:
        asyncio.run(service.complete("hello"))
        raise AssertionError("should raise")
    except BrainUnavailable:
        pass


def test_gemini_provider_merges_sources() -> None:
    service = BrainService(fallback_key="ENV-KEY")
    provider = service.providers["gemini"]
    keys = provider.keys
    assert "ENV-KEY" in keys, "env fallback key must be merged"
    assert provider.key_count == len(keys)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} brain tests passed")