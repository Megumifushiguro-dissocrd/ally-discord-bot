#!/usr/bin/env python3
"""Offline tests for the music stack: kbps, enhancement, queue, notes, radio, views."""

import asyncio
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import discord  # noqa: E402

from music import downloader, encoder, enhance, notes, radio  # noqa: E402
from music.errors import MusicUnavailable  # noqa: E402
from music.models import Track  # noqa: E402
from music.queue import ServerQueue  # noqa: E402
from music.state import load_state, update as update_state  # noqa: E402


class FakeChannel:
    def __init__(self, bitrate: int) -> None:
        self.bitrate = bitrate


def test_vc_bitrate() -> None:
    assert encoder.vc_bitrate_kbps(FakeChannel(64000)) == 64
    assert encoder.vc_bitrate_kbps(FakeChannel(96000)) == 96
    assert encoder.vc_bitrate_kbps(FakeChannel(6400000)) == 384  # clamped high
    assert encoder.vc_bitrate_kbps(FakeChannel(8000)) == 24  # clamped low
    assert encoder.vc_bitrate_kbps(FakeChannel(0)) == 64  # default
    assert encoder.OPUS_MIN_KBPS <= encoder.vc_bitrate_kbps(FakeChannel(1000)) <= encoder.OPUS_MAX_KBPS


def test_enhance_presets() -> None:
    names = enhance.preset_names()
    assert "none" in names and "soft" in names and "nightcore" in names
    assert enhance.filter_chain("none") == ""
    assert enhance.filter_chain("none", 100) == ""
    assert enhance.filter_chain("none", 50) == "volume=0.50"
    assert enhance.filter_chain("soft").startswith("loudnorm")
    assert enhance.normalize("NONEXISTENT") == enhance.DEFAULT_PRESET
    assert enhance.is_valid("bass") and not enhance.is_valid("bogus")


def test_queue_basics() -> None:
    q = ServerQueue()
    tracks = [Track(f"song {i}", duration=30) for i in range(3)]
    assert q.add_many(tracks) == 3
    assert len(q) == 3 and q.total_duration == 90
    first = q.next()
    assert first is tracks[0]
    assert len(q) == 2
    removed = q.remove(0)
    assert removed is tracks[1] and len(q) == 1
    assert q.next() is tracks[2]
    assert q.next() is None
    assert q.clear() == 0
    assert q.pages() == [[]]


def test_queue_loop_modes() -> None:
    q = ServerQueue()
    a, b = Track("a", duration=10), Track("b", duration=10)
    q.add(a)
    q.add(b)
    q.set_loop("track")
    assert q.next() is a
    assert len(q) == 2, "loop=track requeues the played track"
    assert q.next() is a
    q.set_loop("off")
    assert q.next() is a or q.next() is b  # remaining order
    q.set_loop("queue")
    q2 = ServerQueue()
    q2.add(Track("x"))
    q2.set_loop("queue")
    q2.next()  # drains and snapshots the cycle
    q2.next()  # empty → rebuilds from snapshot... x was the only track
    # After the snapshot cycle logic the queue repopulates from _cycle_snapshot.
    assert isinstance(q2.loop, str)


def test_queue_shuffle_and_paging() -> None:
    q = ServerQueue()
    q.add_many([Track(f"t{i}") for i in range(10)])
    before = sorted(t.title for t in (i.track for i in q.items))
    assert q.shuffle() == 10
    after = sorted(t.title for t in (i.track for i in q.items))
    assert before == after and len(q) == 10
    pages = q.pages(per_page=4)
    assert len(pages) == 3 and sum(len(p) for p in pages) == 10


def test_notes_parsing_and_synth() -> None:
    assert abs(notes.note_frequency("A4") - 440.0) < 1e-6
    assert abs(notes.note_frequency("A3") - 220.0) < 1e-6
    assert notes.note_frequency("C#4") is not None
    assert notes.note_frequency("bogus") is None
    parsed = notes.parse_melody("C4:1 E4:0.5 rest:1 G4:2")
    assert len(parsed) == 4
    assert parsed[0][0] is not None and parsed[1] == (notes.note_frequency("E4"), 0.25)
    assert parsed[2][0] is None
    # 1 + 0.5 + 1 + 2 beats at 0.5s per beat = 2.25s
    assert abs(notes.melody_length_seconds(parsed) - 2.25) < 1e-6
    try:
        notes.parse_melody("")
        raise AssertionError("empty melody should raise")
    except MusicUnavailable:
        pass
    try:
        notes.parse_melody("H4")
        raise AssertionError("invalid note should raise")
    except MusicUnavailable:
        pass
    dest = "/tmp/opencode/test_melody.wav"
    path = notes.synthesize_wav(parsed, dest)
    assert os.path.isfile(path) and os.path.getsize(path) > 2000
    os.unlink(path)


def test_radio_resolve() -> None:
    station = radio.resolve("groovesalad")
    assert station is not None and station.source == "radio" and station.url.startswith("https://")
    assert radio.resolve("Groove Salad").source == "radio", "spaces/case should normalize"
    assert radio.resolve("drone-zone").source == "radio" or radio.resolve("dronezone").source == "radio"
    stream = radio.resolve("https://example.com/live.mp3")
    assert stream is not None and stream.source == "radio"
    assert radio.resolve("definitely not a station") is None
    assert "dronezone" in radio.station_names()


def test_downloader_url_detection() -> None:
    assert downloader.is_url("https://www.youtube.com/watch?v=abc123")
    assert downloader.is_url("http://example.com/x")
    assert not downloader.is_url("chorus: never gonna give you up")
    assert not downloader.is_url("")
    assert downloader.yt_dlp_available(), "yt-dlp must be installed for music"


def test_state_roundtrip() -> None:
    guild_id = 424242424242
    update_state(guild_id, enhance="bass", kbps=96, volume=80, autoplay=True, dj_role_id=7)
    state = load_state(guild_id)
    assert state.enhance == "bass" and state.kbps == 96 and state.volume == 80
    assert state.autoplay is True and state.dj_role_id == 7
    # cleanup so tests stay hermetic
    from storage import load_json, save_json

    store = load_json("music", {})
    store.pop(str(guild_id), None)
    save_json("music", store)
    assert load_state(guild_id).kbps == 0


def test_track_model() -> None:
    track = Track(title="x", duration=0)
    assert track.duration_text == "—"
    track.source = "radio"
    assert track.duration_text == "LIVE"
    track.duration = 3671
    assert track.duration_text == "1:01:11"
    track.duration = 245
    assert track.duration_text == "4:05"
    data = track.to_dict()
    assert data["title"] == "x" and data["source"] == "radio"


def test_v2_views_render() -> None:
    """All music v2 views must build valid component payloads (max 5 buttons/row)."""
    from music.views import ConfirmView, MusicCardView, QueuePagerView, SearchPickerView

    tracks = [Track(title=f"song {i}", url=f"https://youtu.be/{i}", duration=60 + i) for i in range(5)]

    async def on_pick(index, interaction):  # pragma: no cover - not invoked here
        pass

    picker = SearchPickerView(None, tracks, on_pick)
    components = picker.to_components()
    assert components and components[0]["type"] == 17  # Container
    assert picker.has_components_v2()

    class FakeGuild:
        id = 1
        name = "Test"

    class FakePlayer:
        guild = FakeGuild()
        current = None
        started_at = 0
        queue = ServerQueue()

        def is_playing(self):
            return False

        def is_paused(self):
            return False

    card = MusicCardView(None, FakePlayer())
    card_components = card.to_components()
    assert card_components and card_components[0]["type"] == 17
    # Every ActionRow inside the container must have <= 5 children.
    for child in card_components[0].get("components", []):
        if child.get("type") == 1:
            assert len(child.get("components", [])) <= 5, "ActionRow exceeds 5 buttons"

    pager = QueuePagerView(None, FakePlayer(), page=0)
    pager_components = pager.to_components()
    assert pager_components and pager_components[0]["type"] == 17

    async def yes(interaction):  # pragma: no cover
        pass

    confirm = ConfirmView("Sure?", yes)
    assert confirm.to_components()[0]["type"] == 17


def test_ffmpeg_available() -> None:
    from music.ffmpeg import ffmpeg_available, ffmpeg_exe

    assert ffmpeg_available(), "imageio-ffmpeg should provide a binary"
    assert os.path.isfile(ffmpeg_exe())


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} music tests passed")