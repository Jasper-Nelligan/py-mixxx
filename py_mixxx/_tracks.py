"""Read the tracks from Mixxx's database, sorted alphabetically by track title"""

import ctypes
import math
import sqlite3
import warnings
from contextlib import closing, contextmanager
from dataclasses import dataclass

from ._console import yellowText
from ._protocol import MAX_INTEGER

# The same filter as the Tracks view: no hidden or missing tracks.
_QUERY = """\
SELECT library.id, library.title, library.artist, library.duration,
       track_locations.location
FROM library
INNER JOIN track_locations ON library.location = track_locations.id
WHERE library.mixxx_deleted = 0 AND track_locations.fs_deleted = 0
"""

_UCOL_SECONDARY = 1  # ICU strength that compares accents but not case


class TracksError(RuntimeError):
    """The tracks could not be sorted."""


@dataclass(frozen=True)
class Track:
    index: int
    id: int
    title: str
    artist: str
    duration: float
    location: str

    @property
    def reported_duration(self):
        """The duration as a deck reports it, rounded like the mapping does."""
        return min(math.floor(self.duration + 0.5), MAX_INTEGER)


def read_all_tracks(directory):
    """Return the tracks in Mixxx's Tracks view, sorted alphabetically by title."""
    rows = _sort_by_title(_query(directory))
    return [
        Track(index, id_, title, artist or "", duration or 0.0, location)
        for index, (id_, title, artist, duration, location) in enumerate(rows)
    ]


def _query(directory):
    uri = (directory / "mixxxdb.sqlite").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=5.0)) as database:
        return [
            (id_, title or "", *rest) for id_, title, *rest in database.execute(_QUERY)
        ]


def _sort_by_title(rows):
    with _title_key() as key:
        keyed = [(key(row[1]), row) for row in rows]
    keyed.sort(key=lambda pair: pair[0])
    _warn_about_ties(keyed)
    return [row for _, row in keyed]


@contextmanager
def _title_key():
    """Give a function that returns a title's sort key.

    Mixxx sorts using ICU, ignoring case, so use the copy of ICU built into Windows.
    Python's locale module orders punctuation differently.
    """
    try:
        icu = ctypes.WinDLL("icu.dll")
    except OSError as error:
        raise TracksError(
            "py-mixxx needs Windows 10 version 1903 or later to sort tracks "
            f"(could not load icu.dll: {error})"
        ) from error
    icu.ucol_open.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    icu.ucol_open.restype = ctypes.c_void_p
    icu.ucol_close.argtypes = [ctypes.c_void_p]
    icu.ucol_close.restype = None
    icu.ucol_setStrength.argtypes = [ctypes.c_void_p, ctypes.c_int]
    icu.ucol_setStrength.restype = None
    icu.ucol_getSortKey.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_int32,
        ctypes.c_char_p,
        ctypes.c_int32,
    ]
    icu.ucol_getSortKey.restype = ctypes.c_int32

    status = ctypes.c_int(0)
    collator = icu.ucol_open(None, ctypes.byref(status))  # None: the system's language
    if status.value > 0 or not collator:  # negative statuses are only warnings
        raise TracksError(f"Could not set up sorting (ICU error {status.value})")

    def key(title):
        size = icu.ucol_getSortKey(collator, title, -1, None, 0)
        buffer = ctypes.create_string_buffer(size)
        icu.ucol_getSortKey(collator, title, -1, buffer, size)
        return buffer.raw

    try:
        icu.ucol_setStrength(collator, _UCOL_SECONDARY)
        yield key
    finally:
        icu.ucol_close(collator)


def _warn_about_ties(keyed):
    tied = set()
    for (key, row), (next_key, next_row) in zip(keyed, keyed[1:]):
        if key == next_key:
            tied.update((row[1], next_row[1]))
    if tied:
        titles = ", ".join(repr(title) for title in sorted(tied))
        warnings.warn(
            yellowText(
                "Some tracks have the same title, so their order may not match "
                f"Mixxx's: {titles}"
            ),
            stacklevel=6,  # the line that calls PyMixxx() or load_track()
        )
