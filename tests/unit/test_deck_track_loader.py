import itertools
import sqlite3
from unittest.mock import Mock

import pytest

from py_mixxx._deck_track_loader import DeckTrackLoader
from py_mixxx._errors import LoadError, TracksError
from py_mixxx._tracks import Track

UNIQUE = (30, 40, 50, 60)
DUPLICATES = (30, 30, 40, 30, 50, 40)


class FakeMixxx:
    """Stands in for the library, search box, sorting and deck."""

    def __init__(self, durations, selected=0):
        self.durations = durations
        self.selected = selected
        self.row = None
        self.loads = 0
        self.failing_load = None  # numbered from 1
        self.calls = []

    def show_tracks(self):
        self.calls.append("show_tracks")

    def clear(self):
        self.calls.append("clear")

    def sort_by_title(self):
        self.calls.append("sort_by_title")

    def move(self, rows):
        if rows == 0:
            return
        if self.selected is None:
            # The first step selects the first row, or the last if moving up.
            self.selected = -1 if rows > 0 else 0
        self.selected = (self.selected + rows) % len(self.durations)
        if self.row is not None:
            self.row += rows

    def _load_selected(self):
        self.loads += 1
        if self.selected is None or self.loads == self.failing_load:
            return None
        return self.durations[self.selected]


def make_tracks(durations):
    return [Track(i, i, f"Track {i}", "", float(d), "") for i, d in enumerate(durations)]


def make(durations, selected=0, mixxx_durations=None):
    mixxx = FakeMixxx(mixxx_durations or durations, selected)
    tracks = make_tracks(durations)
    return mixxx, DeckTrackLoader(tracks, mixxx, mixxx, mixxx, lambda: tracks)


@pytest.mark.parametrize("durations", [(30,), DUPLICATES], ids=str)
def test_every_start_and_target(durations):
    for start in (None, *range(len(durations))):
        for target in range(len(durations)):
            mixxx, loader = make(durations, start)
            loader.load(mixxx, target)
            assert (mixxx.selected, mixxx.row) == (target, target), (start, target)


def test_prepares_the_library_first():
    mixxx, loader = make(UNIQUE)
    loader.load(mixxx, 1)
    assert mixxx.calls == ["show_tracks", "clear", "sort_by_title"]


def test_remembered_row_needs_one_load():
    mixxx, loader = make(UNIQUE)
    loader.load(mixxx, 1)
    mixxx.loads = 0

    loader.load(mixxx, 3)

    assert mixxx.loads == 1
    assert mixxx.selected == 3


def test_recovers_from_wrong_remembered_row():
    rows = range(len(UNIQUE))
    for remembered, actual, target in itertools.product(rows, repeat=3):
        mixxx, loader = make(UNIQUE, actual)
        mixxx.row = remembered

        loader.load(mixxx, target)

        case = (remembered, actual, target)
        assert (mixxx.selected, mixxx.row) == (target, target), case


def test_ambiguous_durations():
    mixxx, loader = make((30, 40, 30, 40))
    with pytest.raises(LoadError, match="Could not determine"):
        loader.load(mixxx, 0)
    assert mixxx.row is None


def test_different_durations():
    mixxx, loader = make(UNIQUE, mixxx_durations=(31, 41, 51, 61))
    with pytest.raises(LoadError, match="don't match Mixxx"):
        loader.load(mixxx, 0)


def test_different_order():
    mixxx, loader = make((30, 40, 50), mixxx_durations=(30, 50, 40))
    with pytest.raises(LoadError, match="sort orders probably differ"):
        loader.load(mixxx, 1)
    assert mixxx.row is None


def test_load_fails_during_the_search():
    mixxx, loader = make(DUPLICATES)
    mixxx.failing_load = 2
    with pytest.raises(LoadError, match="Track failed to load"):
        loader.load(mixxx, 0)


def test_no_tracks():
    mixxx, loader = make(())
    with pytest.raises(LoadError, match="no tracks"):
        loader.load(mixxx, 0)


def test_interruption_forgets_the_row():
    mixxx, loader = make(UNIQUE)
    loader.load(mixxx, 1)

    mixxx._load_selected = Mock(side_effect=KeyboardInterrupt)
    with pytest.raises(KeyboardInterrupt):
        loader.load(mixxx, 2)
    assert mixxx.row is None


def test_set_tracks_keeps_the_row_if_unchanged():
    mixxx, loader = make(UNIQUE)
    mixxx.row = 2
    loader.set_tracks(make_tracks(UNIQUE))
    assert mixxx.row == 2


def test_set_tracks_forgets_the_row_if_changed():
    mixxx, loader = make(UNIQUE)
    mixxx.row = 2
    loader.set_tracks(make_tracks(DUPLICATES))
    assert mixxx.row is None


# -- loading by path --------------------------------------------------------------


def make_library(tmp_path, durations):
    """A loader whose library is the returned list, read again on each load."""
    library = [
        Track(i, i, f"Track {i}", "", float(d), str(tmp_path / f"{i}.mp3"))
        for i, d in enumerate(durations)
    ]
    mixxx = FakeMixxx(durations)
    loader = DeckTrackLoader([], mixxx, mixxx, mixxx, lambda: list(library))
    return mixxx, loader, library


def test_load_file_name(tmp_path):
    mixxx, loader, _ = make_library(tmp_path, UNIQUE)
    loader.load_file_name(mixxx, "2.mp3")
    assert mixxx.selected == 2


def test_load_file_name_ignores_case(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[1] = Track(1, 1, "Track 1", "", 40.0, str(tmp_path / "Song.MP3"))
    loader.load_file_name(mixxx, "song.mp3")
    assert mixxx.selected == 1


def test_load_file_name_in_a_subfolder(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[3] = Track(3, 3, "Track 3", "", 60.0, "C:/Music/Deep/Folder/deep.mp3")
    loader.load_file_name(mixxx, "deep.mp3")
    assert mixxx.selected == 3


def test_load_file_name_sees_a_track_added_since_the_last_load(tmp_path):
    mixxx, loader, library = make_library(tmp_path, (30, 40))
    loader.load_file_name(mixxx, "0.mp3")
    mixxx.durations = (30, 40, 50)
    library.append(Track(2, 2, "Track 2", "", 50.0, str(tmp_path / "2.mp3")))

    loader.load_file_name(mixxx, "2.mp3")

    assert mixxx.selected == 2


def test_load_file_name_without_its_file_type(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[1] = Track(1, 1, "Track 1", "", 40.0, str(tmp_path / "Mr. Song.MP3"))
    loader.load_file_name(mixxx, "mr. song")
    assert mixxx.selected == 1


def test_load_file_name_without_its_file_type_shared_by_two_types(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[1] = Track(1, 1, "Track 1", "", 40.0, str(tmp_path / "song.mp3"))
    library[2] = Track(2, 2, "Track 2", "", 50.0, str(tmp_path / "song.flac"))
    with pytest.raises(LoadError, match="Add the file type") as error:
        loader.load_file_name(mixxx, "song")
    assert str(tmp_path / "song.flac") in str(error.value)
    assert mixxx.loads == 0


def test_load_file_name_with_its_file_type_picks_that_type(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[1] = Track(1, 1, "Track 1", "", 40.0, str(tmp_path / "song.mp3"))
    library[2] = Track(2, 2, "Track 2", "", 50.0, str(tmp_path / "song.flac"))
    loader.load_file_name(mixxx, "song.flac")
    assert mixxx.selected == 2


def test_load_file_name_prefers_a_whole_name_match(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[1] = Track(1, 1, "Track 1", "", 40.0, str(tmp_path / "song.mp3"))
    library[2] = Track(2, 2, "Track 2", "", 50.0, str(tmp_path / "song.mp3.flac"))
    loader.load_file_name(mixxx, "song.mp3")
    assert mixxx.selected == 1


def test_load_file_name_not_in_the_library(tmp_path):
    mixxx, loader, _ = make_library(tmp_path, UNIQUE)
    with pytest.raises(LoadError, match="No track in your Mixxx library"):
        loader.load_file_name(mixxx, "missing.mp3")
    assert mixxx.loads == 0


def test_load_file_name_not_in_the_library_suggests_close_names(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    avicii = str(tmp_path / "City Lights - Avicii.mp3")
    library[1] = Track(1, 1, "City", "", 40.0, avicii)
    library[2] = Track(2, 2, "Lights", "", 50.0, str(tmp_path / "City Light.mp3"))
    with pytest.raises(LoadError, match="Did you mean") as error:
        loader.load_file_name(mixxx, "city lights")
    message = str(error.value)
    # A name containing the one given comes before one that is only similar.
    assert message.index("City Lights - Avicii.mp3") < message.index("City Light.mp3")
    assert "0.mp3" not in message
    assert mixxx.loads == 0


def test_load_file_name_not_in_the_library_with_nothing_close(tmp_path):
    mixxx, loader, _ = make_library(tmp_path, UNIQUE)
    with pytest.raises(LoadError) as error:
        loader.load_file_name(mixxx, "completely different")
    assert "Did you mean" not in str(error.value)


def test_load_file_name_shared_by_two_tracks(tmp_path):
    mixxx, loader, library = make_library(tmp_path, UNIQUE)
    library[2] = Track(2, 2, "Track 2", "", 50.0, str(tmp_path / "other" / "1.mp3"))
    with pytest.raises(LoadError, match="More than one track.*Rename") as error:
        loader.load_file_name(mixxx, "1.mp3")
    assert str(tmp_path / "other" / "1.mp3") in str(error.value)
    assert mixxx.loads == 0


@pytest.mark.parametrize(
    "name",
    ["", "C:/Music/song.mp3", r"C:\Music\song.mp3", "Music/song.mp3", "C:song.mp3"],
)
def test_load_file_name_with_a_folder(tmp_path, name):
    mixxx, loader, _ = make_library(tmp_path, UNIQUE)
    with pytest.raises(ValueError, match="only the track's file name"):
        loader.load_file_name(mixxx, name)
    assert mixxx.loads == 0


@pytest.mark.parametrize("error", [sqlite3.Error("locked"), TracksError("no ICU")])
def test_load_file_name_when_the_library_cannot_be_read(error):
    mixxx = FakeMixxx(UNIQUE)
    loader = DeckTrackLoader([], mixxx, mixxx, mixxx, Mock(side_effect=error))
    with pytest.raises(LoadError, match=f"Could not read your Mixxx library: {error}"):
        loader.load_file_name(mixxx, "song.mp3")
