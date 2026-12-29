"""Chiptune note player: `!notes C4:1 E4:1 G4:2` synthesised in pure Python → opus.

Notes are rendered as decaying sine waves at 48 kHz, concatenated into a WAV
with the stdlib `wave` module, then handed to the normal encoder pipeline
(enhancement presets apply, e.g. `!enhance nightcore` + `!notes ...` = 8-bit vibes).
"""

from __future__ import annotations

import math
import os
import re
import struct
import wave

from music.errors import MusicUnavailable

SAMPLE_RATE = 48000
MAX_MELODY_CHARS = 900

# Scientific pitch → semitone offset from A4.
_NOTE_BASE = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
NOTE_RE = re.compile(r"^([A-Ga-g])([#b]?)(-?\d+)(?::(\d+(?:\.\d+)?))?$")
REST_RE = re.compile(r"^(?:rest|pause|:)(?::(\d+(?:\.\d+)?))?$")

BEAT_SECONDS = 0.5  # one "beat" unit = 0.5s at :1


def note_frequency(note: str) -> float | None:
    """'A4' → 440.0, 'C#4' → 277.18, rest → None."""
    note = (note or "").strip()
    match = NOTE_RE.match(note)
    if not match:
        return None
    letter, accidental, octave, _beats = match.groups()
    semitone = _NOTE_BASE[letter.upper()]
    if accidental == "#":
        semitone += 1
    elif accidental == "b":
        semitone -= 1
    # A4 (semitone 0, octave 4) must equal MIDI 69 = 440 Hz.
    midi = 69 + semitone + (int(octave) - 4) * 12
    return 440.0 * (2 ** ((midi - 69) / 12))


def parse_melody(melody: str) -> list[tuple[float | None, float]]:
    """Parse 'C4:1 E4:0.5 rest:1' → [(freq_or_None, seconds), ...]."""
    melody = (melody or "").strip()
    if not melody:
        raise MusicUnavailable("Empty melody")
    if len(melody) > MAX_MELODY_CHARS:
        raise MusicUnavailable("Melody is too long (max 900 characters)")
    notes: list[tuple[float | None, float]] = []
    for token in melody.split():
        rest = REST_RE.match(token.lower())
        if rest:
            beats = float(rest.group(1) or 1)
            notes.append((None, max(0.05, beats * BEAT_SECONDS)))
            continue
        match = NOTE_RE.match(token)
        if not match:
            raise MusicUnavailable(f"Invalid note: `{token}` — use notes like C4, D#5, F3:2 or rest:1")
        letter, accidental, octave, beats_raw = match.groups()
        freq = note_frequency(token)
        if freq is None:
            raise MusicUnavailable(f"Invalid note: `{token}`")
        beats = float(beats_raw or 1)
        notes.append((freq, max(0.05, beats * BEAT_SECONDS)))
    return notes


def synthesize_wav(notes: list[tuple[float | None, float]], dest_path: str) -> str:
    """Render the melody to a 16-bit stereo WAV file (pure stdlib)."""
    frames = bytearray()
    for freq, seconds in notes:
        count = int(SAMPLE_RATE * seconds)
        for i in range(count):
            t = i / SAMPLE_RATE
            if freq is None:
                sample = 0.0
            else:
                # Decaying sine with a soft attack — chiptune-ish pluck.
                envelope = min(1.0, i / (SAMPLE_RATE * 0.01)) * math.exp(-2.2 * t)
                sample = 0.55 * envelope * math.sin(2 * math.pi * freq * t)
            value = int(max(-1.0, min(1.0, sample)) * 32767)
            frames += struct.pack("<hh", value, value)
    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
    with wave.open(dest_path, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(bytes(frames))
    return dest_path


def melody_length_seconds(notes: list[tuple[float | None, float]]) -> float:
    return sum(seconds for _, seconds in notes)