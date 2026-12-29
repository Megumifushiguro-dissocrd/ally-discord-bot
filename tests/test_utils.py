#!/usr/bin/env python3
"""Offline checks for shared helpers. Run with .venv/bin/python tests/test_utils.py."""

import os
import sys
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import emoji as E  # noqa: E402
from cog.ai import split_text  # noqa: E402
from utils import (  # noqa: E402
    BRAND,
    ERROR,
    SUCCESS,
    WARNING,
    error_embed,
    format_duration,
    make_embed,
    parse_duration,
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


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} helper tests passed")
