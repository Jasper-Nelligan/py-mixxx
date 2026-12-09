"""The music for the integration tests."""

import math
import wave
from array import array

# Title -> duration in seconds. The durations must be unique, because they are how the
# tests tell which track was loaded. The titles are awkward to sort.
TRACKS = {
    "!static": 27,
    "(intro)": 21,
    "_under": 33,
    "'quoted'": 24,
    "2": 30,
    "10": 20,
    "A-B": 34,
    "AB": 25,
    "apple": 29,
    "Ångström": 22,
    "banana": 32,
    "eclair": 26,
    "éclair": 31,
    "mango": 23,
    "Zebra": 28,
}

_RATE = 44100
_BPM = 120

# Title -> {saved loop number: (start in seconds, length in beats)}. Saved loop N is
# in Mixxx's hotcue slot N + 8. Starts are on beats, which are 0.5 s apart.
SAVED_LOOPS = {
    "apple": {1: (4.0, 4)},
}

# Title -> {hotcue number: position in seconds}. Hotcue N is in Mixxx's hotcue slot N.
# Positions are on beats, which are 0.5 s apart.
HOTCUES = {
    "apple": {1: 1.0, 3: 9.5},
}

# Mixxx's cue types for a hotcue and a saved loop, and its default cue color.
_HOTCUE_TYPE = 1
_LOOP_TYPE = 4
_CUE_COLOR = 16744448


def saved_loop_rows():
    """(title, type, position, length, hotcue, color) rows for Mixxx's cues table.

    Mixxx stores positions and lengths in stereo samples, so frames times 2, and
    hotcue slots from 0.
    """
    beat_samples = 2 * _RATE * 60 / _BPM
    return [
        (title, _LOOP_TYPE, round(start * _RATE * 2), round(beats * beat_samples),
         number + 7, _CUE_COLOR)
        for title, loops in SAVED_LOOPS.items()
        for number, (start, beats) in loops.items()
    ]


def hotcue_rows():
    """(title, type, position, length, hotcue, color) rows for Mixxx's cues table.

    Positions are in stereo samples, so frames times 2, and hotcue slots from 0.
    """
    return [
        (title, _HOTCUE_TYPE, round(start * _RATE * 2), 0, number - 1, _CUE_COLOR)
        for title, hotcues in HOTCUES.items()
        for number, start in hotcues.items()
    ]


def file_names():
    """Title -> file name. Names are numbered, so they don't sort like the titles."""
    return {title: f"track_{i:02}.wav" for i, title in enumerate(TRACKS)}


def _beat():
    """One beat of a click track, as 16-bit samples."""
    samples = array("h", bytes(2 * (_RATE * 60 // _BPM)))
    for i in range(_RATE // 50):
        samples[i] = int(8000 * math.sin(2 * math.pi * 1000 * i / _RATE))
    return samples


def _write_track(path, title, seconds):
    from mutagen.id3 import TIT2
    from mutagen.wave import WAVE

    beat = _beat()
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(_RATE)
        file.writeframes((beat * (seconds * _BPM // 60)).tobytes())
    audio = WAVE(path)
    audio.add_tags()
    audio.tags.add(TIT2(encoding=3, text=[title]))
    audio.save()


def make_library(music):
    music.mkdir(parents=True, exist_ok=True)
    for title, name in file_names().items():
        _write_track(music / name, title, TRACKS[title])
