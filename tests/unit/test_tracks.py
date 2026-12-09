import ctypes
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest

from py_mixxx._protocol import MAX_INTEGER
from py_mixxx._errors import TracksError
from py_mixxx._tracks import Track, read_all_tracks

# The order that Mixxx shows them in. "Ångström" isn't here, because where it goes
# depends on the system's language.
MIXXX_ORDER = [
    "_under",
    "!static",
    "'quoted'",
    "(intro)",
    "10",
    "2",
    "A-B",
    "AB",
    "apple",
    "banana",
    "eclair",
    "éclair",
    "mango",
    "Zebra",
]


@pytest.fixture
def make_database(tmp_path):
    """Writes (title, artist, duration, hidden, missing) rows; returns the directory."""

    def make(*rows):
        with closing(sqlite3.connect(tmp_path / "mixxxdb.sqlite")) as db:
            db.execute(
                "CREATE TABLE library (id INTEGER PRIMARY KEY, title, artist, duration, "
                "location INTEGER, mixxx_deleted INTEGER)"
            )
            db.execute(
                "CREATE TABLE track_locations (id INTEGER PRIMARY KEY, location, "
                "fs_deleted INTEGER)"
            )
            for i, (title, artist, duration, hidden, missing) in enumerate(rows, 1):
                # Different ids, to catch a join on the wrong column.
                db.execute(
                    "INSERT INTO library VALUES (?, ?, ?, ?, ?, ?)",
                    (i, title, artist, duration, i + 100, hidden),
                )
                db.execute(
                    "INSERT INTO track_locations VALUES (?, ?, ?)",
                    (i + 100, f"C:/Music/{i}.mp3", missing),
                )
            db.commit()
        return tmp_path

    return make


def row(title, artist="", duration=30.0, hidden=0, missing=0):
    return title, artist, duration, hidden, missing


def titles(tracks):
    return [track.title for track in tracks]


def test_reads_every_field(make_database):
    directory = make_database(row("Song", "Artist", 12.5))
    assert read_all_tracks(directory) == [
        Track(0, 1, "Song", "Artist", 12.5, "C:/Music/1.mp3")
    ]


def test_null_fields(make_database):
    directory = make_database(row(None, None, None))
    assert read_all_tracks(directory) == [Track(0, 1, "", "", 0.0, "C:/Music/1.mp3")]


def test_skips_hidden_and_missing_tracks(make_database):
    directory = make_database(
        row("hidden", hidden=1), row("shown"), row("missing", missing=1)
    )
    assert titles(read_all_tracks(directory)) == ["shown"]


def test_sorts_by_title_ignoring_case(make_database):
    directory = make_database(row("cherry"), row("Banana"), row("apple"))
    tracks = read_all_tracks(directory)
    assert titles(tracks) == ["apple", "Banana", "cherry"]
    assert [track.index for track in tracks] == [0, 1, 2]
    assert [track.id for track in tracks] == [3, 2, 1]


def test_sorts_like_mixxx(make_database):
    directory = make_database(*map(row, reversed(MIXXX_ORDER)))
    assert titles(read_all_tracks(directory)) == MIXXX_ORDER


def test_icu_is_missing(make_database, monkeypatch):
    monkeypatch.setattr(ctypes, "WinDLL", Mock(side_effect=OSError("not found")))
    with pytest.raises(TracksError, match="Windows 10 version 1903"):
        read_all_tracks(make_database(row("a")))


def test_warns_about_ties(make_database):
    directory = make_database(row("Song"), row("other"), row("song"))
    with pytest.warns(UserWarning, match="'Song', 'song'"):
        read_all_tracks(directory)


@pytest.mark.parametrize(
    "duration, expected",
    [
        (20.5, 21),  # round() would give 20
        (99999.0, MAX_INTEGER),
    ],
)
def test_reported_duration(duration, expected):
    assert Track(0, 1, "", "", duration, "").reported_duration == expected
