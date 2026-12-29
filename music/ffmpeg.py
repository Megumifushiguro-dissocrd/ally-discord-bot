"""FFmpeg resolution + async subprocess helpers (uses the bundled imageio-ffmpeg binary)."""

from __future__ import annotations

import asyncio
import shutil
from typing import Any

from music.errors import NoFFmpeg

_cached_exe: str | None = None


def ffmpeg_exe() -> str:
    """Locate an ffmpeg binary: imageio-ffmpeg first, then the system PATH."""
    global _cached_exe
    if _cached_exe and _cached_exe:
        return _cached_exe
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe:
            _cached_exe = exe
            return exe
    except Exception:  # noqa: BLE001 - fall through to PATH
        pass
    system = shutil.which("ffmpeg")
    if system:
        _cached_exe = system
        return system
    raise NoFFmpeg("No ffmpeg found — install imageio-ffmpeg (it ships a binary) or ffmpeg on PATH")


def ffmpeg_available() -> bool:
    try:
        ffmpeg_exe()
        return True
    except NoFFmpeg:
        return False


async def run_ffmpeg(args: list[str], *, timeout: float = 300.0) -> tuple[int, str]:
    """Run ffmpeg with args; returns (returncode, stderr tail)."""
    exe = ffmpeg_exe()
    process: Any = None
    try:
        process = await asyncio.create_subprocess_exec(
            exe, *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
        tail = (stderr or b"").decode("utf-8", "replace")[-800:]
        return process.returncode or 0, tail
    except asyncio.TimeoutError:
        if process is not None:
            try:
                process.kill()
            except Exception:  # noqa: BLE001
                pass
        raise
    except FileNotFoundError as exc:
        raise NoFFmpeg(str(exc)) from exc


async def ffmpeg_version() -> str:
    try:
        exe = ffmpeg_exe()
        process = await asyncio.create_subprocess_exec(
            exe, "-version", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=10)
        first = (stdout or b"").decode("utf-8", "replace").splitlines()
        return first[0][:80] if first else "unknown"
    except Exception:  # noqa: BLE001
        return "unavailable"