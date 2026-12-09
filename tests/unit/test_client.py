import sqlite3
from dataclasses import replace
from unittest.mock import Mock

import pytest

from py_mixxx import PyMixxx, _client as client
from py_mixxx._commands import Recording
from py_mixxx._errors import LoadError, MixxxNotReadyError, TracksError
from py_mixxx._tracks import Track


class FakeConnection:
    def __init__(self):
        self.closed = False
        self.sent = []
        self.state = {}

    def send(self, kind, **fields):
        self.sent.append((kind, fields))

    def wait(self, predicate, timeout, what):
        if not predicate():
            raise TimeoutError(f"timed out waiting for {what}")

    def close(self):
        self.closed = True


class FakeLoader:
    def __init__(self, tracks, *groups):
        self.tracks = tracks
        self.loaded = []
        self.error = None

    def set_tracks(self, tracks):
        self.tracks = tracks

    def load(self, deck, index):
        if self.error:
            raise self.error
        self.loaded.append((deck, self.tracks[index].title))


EFFECTS = ("echo", "reverb")


@pytest.fixture
def library(tmp_path):
    """The tracks in the fake Mixxx's library. Change it to change the library."""
    return [Track(0, 1, "b", "", 30.0, str(tmp_path / "b.mp3"))]


@pytest.fixture
def settings(tmp_path, library, monkeypatch):
    (tmp_path / "mixxx.cfg").touch()
    monkeypatch.setattr(client.generate_mapping, "install", lambda directory: None)
    monkeypatch.setattr(client, "read_all_tracks", lambda directory: list(library))
    monkeypatch.setattr(client, "read_effect_names", lambda directory: EFFECTS)
    monkeypatch.setattr(client, "Connection", FakeConnection)
    monkeypatch.setattr(client, "DeckTrackLoader", FakeLoader)
    return tmp_path


@pytest.fixture
def mx(settings):
    return PyMixxx(settings)


# -- starting ---------------------------------------------------------------------


def test_missing_settings_directory(tmp_path):
    with pytest.raises(SystemExit, match="does not exist"):
        PyMixxx(tmp_path / "missing")


@pytest.mark.parametrize(
    "target, name, error, message",
    [
        (client.generate_mapping, "install", OSError("x"), "Could not install"),
        (client, "read_all_tracks", sqlite3.Error("x"), "Could not read the tracks"),
        (client, "read_all_tracks", TracksError("no ICU"), "no ICU"),
        (client, "Connection", ConnectionError("no port"), "no port"),
        (client, "Connection", MixxxNotReadyError("no answer"), "no answer"),
    ],
)
def test_startup_errors_exit(settings, monkeypatch, target, name, error, message):
    monkeypatch.setattr(target, name, Mock(side_effect=error))
    with pytest.raises(SystemExit, match=message):
        PyMixxx(settings)


@pytest.mark.parametrize(
    "error, style",
    [(MixxxNotReadyError("x"), "warning"), (ConnectionError("x"), "error")],
)
def test_only_mixxx_not_ready_exits_as_a_warning(settings, monkeypatch, error, style):
    monkeypatch.setattr(client, "yellowText", lambda text: f"warning {text}")
    monkeypatch.setattr(client, "redText", lambda text: f"error {text}")
    monkeypatch.setattr(client, "Connection", Mock(side_effect=error))
    with pytest.raises(SystemExit) as caught:
        PyMixxx(settings)
    assert str(caught.value).startswith(style)


def test_connection_is_closed_after_an_error(settings):
    with pytest.raises(KeyError):
        with PyMixxx(settings) as mx:
            raise KeyError
    assert mx._connection.closed


def test_held_rolls_are_let_go_on_exit(settings):
    with pytest.raises(KeyError):
        with PyMixxx(settings) as mx:
            deck = mx.deck(2)
            mx._connection.state[type(deck)._readings.is_loaded, 2] = True
            deck.start_roll(4)
            raise KeyError
    (_, pressed), (_, released) = mx._connection.sent
    assert released == dict(pressed, velocity=1)
    assert mx._connection.closed


# -- decks ------------------------------------------------------------------------


@pytest.mark.parametrize("number", [0, 5, "1", None])
def test_invalid_deck(mx, number):
    with pytest.raises(ValueError, match="deck must be one of"):
        mx.deck(number)


def test_invalid_deck_is_reported_before_a_missing_track(mx, tmp_path):
    with pytest.raises(ValueError, match="deck must be one of"):
        mx.load_track(5, tmp_path / "missing.mp3")



# -- crossfader -------------------------------------------------------------------


def test_decks_get_the_effect_list(mx):
    assert [mx.deck(n).effect_names for n in (1, 2, 3, 4)] == [EFFECTS] * 4


def test_crossfader(mx):
    assert mx.crossfader is None
    mx.set_crossfader(0.5)
    assert len(mx._connection.sent) == 2


def test_crossfader_out_of_range(mx):
    with pytest.raises(ValueError, match="must be from -1.0 to 1.0"):
        mx.set_crossfader(2)


# -- main volume ------------------------------------------------------------------


def test_main_volume(mx):
    assert mx.main_volume is None
    assert mx.main_level is None
    assert mx.is_main_clipping is None
    mx.set_main_volume(2.5)
    assert len(mx._connection.sent) == 2


def test_main_volume_out_of_range(mx):
    with pytest.raises(ValueError, match="must be from 0.0 to 5.0"):
        mx.set_main_volume(6)


# -- recording --------------------------------------------------------------------


def set_recording_status(mx, value):
    mx._connection.state[Recording._readings.status, None] = value


@pytest.mark.parametrize(
    "value, status, is_recording",
    [
        (None, None, None),
        (0, "off", False),
        (1, "starting", True),
        (2, "recording", True),
    ],
)
def test_recording_status(mx, value, status, is_recording):
    if value is not None:
        set_recording_status(mx, value)
    assert mx.recording_status == status
    assert mx.is_recording is is_recording


@pytest.mark.parametrize("method, value", [("start", 2), ("stop", 0)])
def test_recording_already_in_that_state(mx, method, value):
    set_recording_status(mx, value)
    getattr(mx, f"{method}_recording")()
    assert mx._connection.sent == []


@pytest.mark.parametrize("method, value", [("start", 0), ("stop", 2)])
def test_recording_timeout_exits(mx, method, value):
    set_recording_status(mx, value)
    with pytest.raises(SystemExit, match=f"Mixxx to {method} recording"):
        getattr(mx, f"{method}_recording")()
    assert len(mx._connection.sent) == 1


# -- loading ----------------------------------------------------------------------


def test_load_track(mx, tmp_path):
    mx.load_track(2, tmp_path / "b.mp3")
    assert mx._track_loader.loaded == [(mx.deck(2), "b")]


def test_load_track_sees_a_track_added_since_starting(mx, library, tmp_path):
    library.insert(0, Track(0, 2, "a", "", 20.0, str(tmp_path / "a.mp3")))
    library[1] = replace(library[1], index=1)
    mx.load_track(2, tmp_path / "a.mp3")
    assert mx._track_loader.loaded == [(mx.deck(2), "a")]


def test_load_track_not_in_the_library(mx, tmp_path):
    with pytest.raises(SystemExit, match="Not a track in your Mixxx library"):
        mx.load_track(1, tmp_path / "missing.mp3")


@pytest.mark.parametrize("error", [LoadError("bad order"), TimeoutError("too slow")])
def test_load_errors_exit(mx, tmp_path, error):
    mx._track_loader.error = error
    with pytest.raises(SystemExit, match=str(error)):
        mx.load_track(1, tmp_path / "b.mp3")


def test_load_track_exits_if_the_library_cannot_be_read(mx, tmp_path, monkeypatch):
    locked = Mock(side_effect=sqlite3.Error("locked"))
    monkeypatch.setattr(client, "read_all_tracks", locked)
    with pytest.raises(SystemExit, match="locked"):
        mx.load_track(1, tmp_path / "b.mp3")
