import itertools
from unittest.mock import Mock

import pytest

from py_mixxx._deck_track_loader import DeckTrackLoader
from py_mixxx._errors import LoadError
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

    def load_selected(self):
        self.loads += 1
        if self.selected is None or self.loads == self.failing_load:
            return None
        return self.durations[self.selected]


def make_tracks(durations):
    return [Track(i, i, f"Track {i}", "", float(d), "") for i, d in enumerate(durations)]


def make(durations, selected=0, mixxx_durations=None):
    mixxx = FakeMixxx(mixxx_durations or durations, selected)
    return mixxx, DeckTrackLoader(make_tracks(durations), mixxx, mixxx, mixxx)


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

    mixxx.load_selected = Mock(side_effect=KeyboardInterrupt)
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
