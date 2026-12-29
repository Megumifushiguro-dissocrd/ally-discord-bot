#!/usr/bin/env python3
"""Project integrity checks. Run with .venv/bin/python tests/test_project.py."""

import json
import os
import py_compile
import sys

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
]

REQUIRED_WEB = [
    "glass.css", "_web.html", "_web.js", "home.js", "features.html", "commands.html", "commands.js",
    "dashboard.html", "dashboard.js", "servers.html", "servers.js", "404.html",
    "favicon.svg", "logo.svg", "manifest.json", "robots.txt",
]

REQUIRED_DOCS = [
    "README.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
    "docs/SETUP.md", "docs/COMMANDS.md", "docs/HOSTING.md", "docs/ARCHITECTURE.md",
]

REQUIRED_HOSTING = [
    "Dockerfile", "docker-compose.yml", ".dockerignore", "Procfile", "runtime.txt", "Makefile", "start.sh",
]


def test_dashboard_json() -> None:
    with open(os.path.join(ROOT, "dashboard.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    assert isinstance(cfg.get("port"), int) and 1 <= cfg["port"] <= 65535, "dashboard.json port must be valid"
    assert isinstance(cfg.get("url"), str) and cfg["url"].startswith(("http://", "https://")), "dashboard.json url must be a URL"
    assert isinstance(cfg.get("host"), str) and cfg["host"], "dashboard.json host is required"
    assert isinstance(cfg.get("title"), str) and cfg["title"], "dashboard.json title is required"


def test_web_config_loader() -> None:
    import web

    cfg = web.CONFIG
    assert cfg["port"] == web.PORT
    assert cfg["host"] == web.HOST
    assert cfg["url"] == web.PUBLIC_URL
    assert web.APP is not None
    for route in ("/api/status", "/api/config", "/commands", "/features", "/dashboard", "/servers", "/_web.js", "/glass.css"):
        assert route in {r.resource.canonical for r in web.APP.router.routes()}, f"missing route {route}"


def test_required_files() -> None:
    for name in REQUIRED_COGS:
        assert os.path.isfile(os.path.join("cog", f"{name}.py")), f"missing cog/{name}.py"
    for name in REQUIRED_WEB:
        assert os.path.isfile(os.path.join("web", name)), f"missing web/{name}"
    for name in REQUIRED_DOCS + REQUIRED_HOSTING:
        assert os.path.isfile(name), f"missing {name}"
    for name in ("main.py", "web.py", "utils.py", "emoji.py", "ai_service.py", "storage.py", "requirements.txt", ".env.example", "dashboard.json"):
        assert os.path.isfile(name), f"missing {name}"


def test_compile_all_python() -> None:
    files = ["main.py", "web.py", "utils.py", "emoji.py", "ai_service.py", "storage.py"]
    files += [os.path.join("cog", name) for name in os.listdir("cog") if name.endswith(".py")]
    for path in files:
        py_compile.compile(path, doraise=True)


def test_expansion_commands_load() -> None:
    import asyncio
    import main

    async def load() -> tuple[int, int]:
        bot = main.Ally("!", "")
        bot.write_status = lambda *a, **k: None  # never touch the live status.json during tests
        await bot.setup_hook()
        try:
            return len(bot.cogs), len(bot.all_commands_flat())
        finally:
            await bot.close()

    cogs, commands_count = asyncio.run(load())
    assert cogs >= 33, f"expected 33 loaded cogs, got {cogs}"
    assert commands_count >= 200, f"expected 200+ commands, got {commands_count}"
    print(f"    loaded {cogs} cogs with {commands_count} commands")


def test_mention_prefix_and_guild_prefix() -> None:
    import asyncio
    from types import SimpleNamespace

    import main

    async def check() -> None:
        bot = main.Ally("!", "")
        bot.write_status = lambda *a, **k: None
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


def test_env_and_gitignore() -> None:
    with open(".gitignore", encoding="utf-8") as f:
        ignored = f.read()
    for secret in (".env", "token.txt", "gemini_key.txt", ".gh_token", "status.json", "data/"):
        assert secret in ignored, f".gitignore should ignore {secret}"
    with open(".env.example", encoding="utf-8") as f:
        example = f.read()
    for key in ("TOKEN", "GEMINI_API_KEY", "PREFIX"):
        assert key in example, f".env.example should document {key}"


def test_cog_list_registered() -> None:
    with open("main.py", encoding="utf-8") as f:
        source = f.read()
    for name in REQUIRED_COGS:
        assert f'"{name}"' in source, f"cog {name} not present in main.py COG_NAMES"


def test_repo_file_count() -> None:
    skip_dirs = {".git", ".venv", "__pycache__", "data", ".pytest_cache"}
    skip_files = {
        ".env", "token.txt", "gemini_key.txt", "gemini_api_key.txt", ".gh_token",
        "status.json", "status.json.tmp", "gg.html", "AGENTS.md",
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
