#!/usr/bin/env python3
"""Project integrity checks. Run with .venv/bin/python tests/test_project.py."""

import os
import py_compile
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.chdir(ROOT)

REQUIRED_COGS = [
    "ai", "ban", "kick", "timeout", "dm", "warn", "welcome", "purge", "utility", "help",
    "automod", "autoresponder", "poll", "reminders", "reactionroles", "giveaway", "ticket",
    "embed", "fun", "roles",
    # Expansion pack
    "ai_tasks", "ai_tools", "modplus", "modlog", "server_tools", "profile", "tools",
    "fun_plus", "tags", "starboard", "leveling", "community", "admin",
    # 1.5.0 pack
    "economy", "casino", "oracle", "afk",
    # 1.6.0 pack
    "music", "brains", "verify", "tictactoe", "system",
]

REQUIRED_DOCS = [
    "README.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
    "docs/SETUP.md", "docs/COMMANDS.md", "docs/HOSTING.md", "docs/ARCHITECTURE.md",
]

REQUIRED_HOSTING = [
    "Dockerfile", "docker-compose.yml", ".dockerignore", "Procfile", "runtime.txt", "Makefile", "start.sh",
]

REQUIRED_CONFIG = ["systemprompt.txt", "ai.example.txt", "brains.example.txt"]

REQUIRED_PACKAGES = [
    os.path.join("brain", "__init__.py"),
    os.path.join("brain", "service.py"),
    os.path.join("brain", "gemini.py"),
    os.path.join("music", "__init__.py"),
    os.path.join("music", "player.py"),
    os.path.join("music", "views.py"),
    "components.py",
]


def test_required_files() -> None:
    for name in REQUIRED_COGS:
        assert os.path.isfile(os.path.join("cog", f"{name}.py")), f"missing cog/{name}.py"
    for name in REQUIRED_DOCS + REQUIRED_HOSTING + REQUIRED_CONFIG + REQUIRED_PACKAGES:
        assert os.path.isfile(name), f"missing {name}"
    for name in ("main.py", "utils.py", "emoji.py", "ai_service.py", "storage.py", "requirements.txt", ".env.example"):
        assert os.path.isfile(name), f"missing {name}"
    # The website was removed — only the Discord bot remains.
    for gone in ("web.py", "dashboard.json", "web"):
        assert not os.path.exists(gone), f"{gone} should have been removed"


def test_compile_all_python() -> None:
    files = ["main.py", "utils.py", "emoji.py", "ai_service.py", "storage.py"]
    files += [os.path.join("cog", name) for name in os.listdir("cog") if name.endswith(".py")]
    for path in files:
        py_compile.compile(path, doraise=True)


def test_expansion_commands_load() -> None:
    import asyncio

    import main

    async def load() -> tuple[int, int]:
        bot = main.Ally("!", "")
        await bot.setup_hook()
        try:
            return len(bot.cogs), len(bot.all_commands_flat())
        finally:
            await bot.close()

    cogs, commands_count = asyncio.run(load())
    assert cogs >= 42, f"expected 42 loaded cogs, got {cogs}"
    assert commands_count >= 270, f"expected 270+ commands, got {commands_count}"
    print(f"    loaded {cogs} cogs with {commands_count} commands")


def test_new_cog_commands_registered() -> None:
    import asyncio

    import main

    async def load() -> set[str]:
        bot = main.Ally("!", "")
        await bot.setup_hook()
        try:
            return {cmd.qualified_name.lower() for cmd in bot.all_commands_flat()}
        finally:
            await bot.close()

    names = asyncio.run(load())
    expected = {
        "balance", "daily", "weekly", "work", "crime", "rob", "gamble", "slots", "pay", "richest",
        "economy set", "economy add", "economy remove", "economy reset",
        "blackjack", "roulette", "wheel", "casinostats",
        "tarot", "horoscope", "love", "predict", "aura",
        "afk", "afkinfo", "afklist",
        # 1.6.0 pack
        "play", "join", "leave", "queue", "np", "skip", "stop", "pause", "resume",
        "loop", "shuffle", "volume", "radio", "notes", "musicconfig", "enhance", "kbps",
        "brains", "verify setup", "ttt", "allyinfo", "latency",
    }
    missing = expected - names
    assert not missing, f"missing commands: {sorted(missing)}"


def test_mention_prefix_and_guild_prefix() -> None:
    import asyncio
    from types import SimpleNamespace

    import main

    async def check() -> None:
        bot = main.Ally("!", "")
        bot._connection.user = SimpleNamespace(id=123456789012345678)
        guild = SimpleNamespace(id=99)
        message = SimpleNamespace(guild=guild, content="<@123456789012345678> ban @user")
        assert await bot.get_prefix(message) == ["!", "<@123456789012345678>", "<@!123456789012345678>"]
        bot._guild_prefixes["99"] = "?"
        assert await bot.get_prefix(message) == ["?", "!", "<@123456789012345678>", "<@!123456789012345678>"]
        dm_message = SimpleNamespace(guild=None, content="hello")
        assert await bot.get_prefix(dm_message) == ["!", "<@123456789012345678>", "<@!123456789012345678>"]
        assert bot.case_insensitive is True
        assert bot.strip_after_prefix is True

    asyncio.run(check())


def test_single_model_and_mention_prefix() -> None:
    with open("ai_service.py", encoding="utf-8") as f:
        service = f.read()
    with open("main.py", encoding="utf-8") as f:
        bot_src = f.read()
    assert 'MODEL = "gemini-3.1-flash-lite"' in service
    assert 'MODEL = "gemini-3.1-flash-lite"' in bot_src
    assert "def get_prefix" in bot_src and "<@!{self.user.id}>" in bot_src
    # No leftover website code or Gemini/Google credit branding.
    assert "web.py" not in bot_src and "dashboard" not in bot_src.lower()
    for path in ("main.py", "utils.py", "cog/ai.py", "ai_service.py"):
        with open(path, encoding="utf-8") as f:
            assert "powered by gemini" not in f.read().lower(), f"{path} still credits Gemini"


def test_env_and_gitignore() -> None:
    with open(".gitignore", encoding="utf-8") as f:
        ignored = f.read()
    for secret in (".env", "token.txt", "gemini_key.txt", ".gh_token", "status.json", "data/", "ai.txt", "brains.txt"):
        assert secret in ignored, f".gitignore should ignore {secret}"
    with open(".env.example", encoding="utf-8") as f:
        example = f.read()
    for key in ("TOKEN", "GEMINI_API_KEY", "PREFIX"):
        assert key in example, f".env.example should document {key}"


def test_ai_config_parsing() -> None:
    import ai_service

    # The shipped template has 4 endpoint blocks with 11 key slots each, all empty.
    endpoints = ai_service.load_ai_endpoints("ai.example.txt")
    assert len(endpoints) == 4, f"expected 4 endpoint blocks, got {len(endpoints)}"
    assert all(ep["url"] == ai_service.DEFAULT_ENDPOINT for ep in endpoints)
    assert all(not ep["keys"] for ep in endpoints), "template keys must be empty"
    assert not ai_service.ai_keys_configured("ai.example.txt")

    # A filled config parses keys and skips empty/deleted slots.
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write(
            "# comment line\n"
            "Endpoint:\n"
            'api: "KEY-A"\n'
            "api1:\n"
            "api2: KEY-C\n"
            "\n"
            "2Endpoint: https://example.invalid/v1\n"
            "api: KEY-D\n"
            "api0: KEY-E\n"
        )
        path = tmp.name
    try:
        parsed = ai_service.load_ai_endpoints(path)
        assert len(parsed) == 2
        assert parsed[0] == {"url": ai_service.DEFAULT_ENDPOINT, "keys": ["KEY-A", "KEY-C"]}
        assert parsed[1] == {"url": "https://example.invalid/v1", "keys": ["KEY-D", "KEY-E"]}
        assert ai_service.ai_keys_configured(path)

        # Missing files simply return nothing.
        assert ai_service.load_ai_endpoints(path + ".missing") == []
    finally:
        os.unlink(path)


def test_ai_service_rotation() -> None:
    """Rotation now lives in the brain; the facade still constructs cleanly."""
    import ai_service

    service = ai_service.AIService("env-key")
    assert service.has_brain, "env key should produce a brain"
    gemini = service.brain.providers.get("gemini")
    assert gemini is not None and gemini.key_count >= 1
    assert gemini.model == "gemini-3.1-flash-lite", "gemini model must stay pinned"


def test_system_prompt_file() -> None:
    import ai_service

    prompt = ai_service.load_system_prompt("systemprompt.txt")
    assert prompt and "#" not in prompt.splitlines()[0], "comments must be stripped from the prompt"
    assert "Ally" in prompt

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write("# just a comment\nBe brief and kind.\n")
        path = tmp.name
    try:
        assert ai_service.load_system_prompt(path) == "Be brief and kind."
    finally:
        os.unlink(path)
    # A missing file falls back to the built-in default.
    assert ai_service.load_system_prompt(path + ".missing") == ai_service.DEFAULT_SYSTEM


def test_cog_list_registered() -> None:
    with open("main.py", encoding="utf-8") as f:
        source = f.read()
    for name in REQUIRED_COGS:
        assert f'"{name}"' in source, f"cog {name} not present in main.py COG_NAMES"


def test_credit_branding() -> None:
    with open("utils.py", encoding="utf-8") as f:
        utils_src = f.read()
    assert 'FOOTER_BRAND = "Ally • Made by Neel Madanlal"' in utils_src
    with open("README.md", encoding="utf-8") as f:
        readme = f.read()
    assert "Made by" in readme and "Neel Madanlal" in readme


def test_repo_file_count() -> None:
    skip_dirs = {".git", ".venv", "__pycache__", "data", ".pytest_cache"}
    skip_files = {
        ".env", "token.txt", "gemini_key.txt", "gemini_api_key.txt", ".gh_token",
        "status.json", "status.json.tmp", "gg.html", "AGENTS.md", "ai.txt",
    }
    count = 0
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for name in files:
            if name.endswith((".pyc", ".log")) or name in skip_files:
                continue
            count += 1
    assert count >= 50, f"expected at least 50 project files, found {count}"
    print(f"    project files counted: {count}")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} project tests passed")