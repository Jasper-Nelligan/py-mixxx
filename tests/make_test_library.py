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
