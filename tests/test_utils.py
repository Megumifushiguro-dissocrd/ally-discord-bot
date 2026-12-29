#!/usr/bin/env python3
"""Offline checks for shared helpers. Run with .venv/bin/python tests/test_utils.py."""

import os
import sys
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import emoji as E  # noqa: E402
from cog.ai import split_text  # noqa: E402
from cog.leveling import level_progress, xp_needed  # noqa: E402
from cog.tools import safe_eval  # noqa: E402
from utils import (  # noqa: E402
    BRAND,
    ERROR,
    SUCCESS,
    WARNING,
    error_embed,
    format_duration,
    make_embed,
    parse_color,
    parse_duration,
    progress_bar,
    success_embed,
    warn_embed,
)


def test_emoji_module() -> None:
    for name in ("TICK", "CROSS", "BAN", "KICK", "TIMEOUT", "WARN", "WELCOME", "DM", "SHIELD", "GIFT", "TICKET", "ROLE"):
        value = getattr(E, name, "")
        assert isinstance(value, str) and value, f"emoji.{name} should be a non-empty string"


def test_parse_duration() -> None:
    assert parse_duration("30s") == timedelta(seconds=30)
    assert parse_duration("10m") == timedelta(minutes=10)
    assert parse_duration("2h") == timedelta(hours=2)
    assert parse_duration("1d") == timedelta(days=1)
    assert parse_duration("1d 12h") == timedelta(days=1, hours=12)
    assert parse_duration("1h 3m 9s") == timedelta(hours=1, minutes=3, seconds=9)
    assert parse_duration("") is None
    assert parse_duration("nonsense") is None
    assert parse_duration("0s") is None


def test_format_duration() -> None:
    assert format_duration(timedelta(seconds=45)) == "45s"
    assert format_duration(timedelta(minutes=2)) == "2m"
    assert format_duration(timedelta(hours=1, minutes=3, seconds=9)) == "1h 3m 9s"
    assert format_duration(timedelta(days=2, hours=5)) == "2d 5h"
    assert format_duration(timedelta(0)) == "0s"


def test_embeds() -> None:
    embed = make_embed(
        "Title",
        "Description",
        color=BRAND,
        fields=[("Field", "Value", True)],
        footer="Footer",
    )
    assert embed.title == "Title"
    assert embed.description == "Description"
    assert embed.color.value == BRAND
    assert embed.footer.text == "Footer"
    assert embed.fields[0].name == "Field"
    assert embed.fields[0].value == "Value"
    assert embed.fields[0].inline is True

    assert success_embed("Done").color.value == SUCCESS
    assert error_embed("Oops").color.value == ERROR
    assert warn_embed("Careful").color.value == WARNING
    assert success_embed("Done").title == f"{E.TICK} Done"
    assert error_embed("Oops").title == f"{E.CROSS} Oops"
    assert warn_embed("Careful").title == f"{E.WARN} Careful"

    # Long field values are clipped to Discord's limit.
    big = make_embed(fields=[("Big", "x" * 2000, False)])
    assert len(big.fields[0].value) == 1024


def test_split_text() -> None:
    short = "hello world"
    assert split_text(short, size=100) == ["hello world"]
    long_text = "\n".join(f"line {i} " + ("word " * 20) for i in range(80))
    chunks = split_text(long_text, size=500)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    assert all(c.strip() for c in chunks)
    assert split_text("", size=100) == ["(no answer)"]


def test_expansion_helpers() -> None:
    assert safe_eval("2 + 3 * 4") == 14
    assert safe_eval("sqrt(144)") == 12
    assert safe_eval("(2 ** 10) / 4") == 256
    try:
        safe_eval("__import__('os').system('echo hi')")
        raise AssertionError("unsafe expression should be rejected")
    except ValueError:
        pass
    assert parse_color("#5865F2") == 0x5865F2
    assert parse_color("f0a") == 0xFF00AA
    assert parse_color("nope") is None
    assert progress_bar(50, 100, 10).startswith("█████░░░░░")
    try:
        safe_eval("(10 ** 20) ** 100")
        raise AssertionError("oversized result should be rejected")
    except ValueError:
        pass
    assert xp_needed(0) == 100
    level, into, needed = level_progress(0)
    assert (level, into, needed) == (0, 0, 100)
    level, into, needed = level_progress(100)
    assert level == 1 and into == 0 and needed == xp_needed(1)


def test_ai_limits_ping_message() -> None:
    import time
    from collections import deque

    from ai_service import (
        AIQuotaExceeded,
        AIUserLimit,
        AIService,
        USER_LIMIT,
        _limit_embed,
    )

    service = AIService("test-key")
    service._windows[5] = deque([time.time()] * USER_LIMIT)
    try:
        service.check_limit(5)
        raise AssertionError("limit should trigger")
    except AIUserLimit as exc:
        embed, summary = _limit_embed(exc)
        assert "AI API is not working" in embed.description
        assert "AI API is not working" in summary

    down = AIService("test-key")
    down._down_until = time.time() + 30
    try:
        down.check_limit(6)
        raise AssertionError("quota cooldown should trigger")
    except AIQuotaExceeded as exc:
        embed, summary = _limit_embed(exc)
        assert "AI API is not working" in embed.title
        assert "API" in summary


def test_ai_json_and_tempban_retry() -> None:
    import asyncio
    import time
    from types import SimpleNamespace

    import cog.modplus as modplus
    from ai_service import parse_json_object

    assert parse_json_object('```json\n{"action": "purge", "amount": 5}\n```') == {"action": "purge", "amount": 5}
    assert parse_json_object('Here you go: {"target": "Sam", "n": 1} done') == {"target": "Sam", "n": 1}

    due = {"guild_id": 1, "user_id": 2, "user_name": "Sam#0001", "unban_at": time.time() - 5, "reason": "x", "moderator_id": 3}
    saved: list[tuple[str, list]] = []
    rejects = {"on": True}

    class FakeGuild:
        async def unban(self, obj, reason: str = "") -> None:
            if rejects["on"]:
                raise modplus.discord.Forbidden(SimpleNamespace(status=403, reason="Forbidden"), "nope")

    class FakeBot:
        def get_guild(self, guild_id: int):
            return FakeGuild() if guild_id == 1 else None

        @property
        def user(self):
            return "Ally#0001"

    cog = modplus.ModPlus(FakeBot())
    orig_tempbans, orig_save = modplus._tempbans, modplus.save_json
    modplus._tempbans = lambda: [dict(due)]
    modplus.save_json = lambda key, data: saved.append((key, [dict(x) for x in data]))
    try:
        asyncio.run(cog._process_due_tempbans())
        assert saved and len(saved[-1][1]) == 1, "failed tempban unban should be retried, not dropped"
        rejects["on"] = False
        saved.clear()
        asyncio.run(cog._process_due_tempbans())
        assert saved and saved[-1][1] == [], "successful tempban unban should be cleared"
    finally:
        modplus._tempbans, modplus.save_json = orig_tempbans, orig_save


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} helper tests passed")
