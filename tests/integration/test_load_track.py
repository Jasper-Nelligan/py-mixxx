import os
import random
import time
from collections import Counter
from dataclasses import replace

import pytest

from py_mixxx import LoadError
from py_mixxx._commands import Deck
from py_mixxx._deck_track_loader import DeckTrackLoader

from ..make_test_library import TRACKS
from .helpers import SETTLE, path_of, play, wait_until

# One attempt to load, and no searches for the selected row.
ONE_LOAD = Counter(load_selected=1)


@pytest.fixture
def calls(monkeypatch):
    """Counts the attempts to load, and the searches for the selected row."""
    counts = Counter()
    load_selected, find_row = Deck._load_selected, DeckTrackLoader._find_row

    def counted_load_selected(self, *args, **kwargs):
        counts["load_selected"] += 1
        return load_selected(self, *args, **kwargs)

    def counted_find_row(self, *args, **kwargs):
        counts["find_row"] += 1
        return find_row(self, *args, **kwargs)

    monkeypatch.setattr(Deck, "_load_selected", counted_load_selected)
    monkeypatch.setattr(DeckTrackLoader, "_find_row", counted_find_row)
    return counts


@pytest.fixture
def load(mx):
    """Loads the track with a title, and checks that it is the one that loaded."""

    def load_title(title, deck=1):
        mx.deck(deck).load(path_of(title))
        assert mx.deck(deck).duration == TRACKS[title], f"wrong track for {title!r}"

    return load_title


@pytest.mark.timeout(900)
def test_every_track_in_shuffled_order(mx, calls):
    seed = int(os.environ.get("PY_MIXXX_TEST_SEED") or random.randrange(1_000_000))
    print(f"PY_MIXXX_TEST_SEED={seed}")
    titles = list(TRACKS)
    random.Random(seed).shuffle(titles)

    failures = []
    for i, title in enumerate(titles):
        row_was_known = mx.deck(1)._track_loader._library.row is not None
        calls.clear()
        try:
            mx.deck(1).load(path_of(title))
        except SystemExit as error:
            failures.append(f"{title!r}: {error}")
            continue
        duration = mx.deck(1).duration
        if duration != TRACKS[title]:
            failures.append(f"{title!r}: loaded the {duration} s track")
        elif i > 0 and not row_was_known:
            failures.append(f"{title!r}: the row wasn't remembered from the last load")
        elif row_was_known and calls != ONE_LOAD:
            # It recovered, but the retry would hide a sorting or timing bug.
            failures.append(
                f"{title!r}: took {calls['load_selected']} loads and "
                f"{calls['find_row']} searches"
            )
    assert not failures, "\n".join(failures)


def test_same_row_is_used_for_different_decks(load, calls):
    load("apple", deck=1)
    calls.clear()

    load("Zebra", deck=2)

    assert calls == ONE_LOAD


def test_replaces_a_playing_track(mx, load):
    deck = mx.deck(1)
    load("apple")
    play(mx, 1)

    load("mango")

    assert deck.is_playing is False


def test_reloads_the_same_track(load):
    load("apple")
    load("apple")


def test_loading_leaves_another_deck_playing(mx, load):
    load("apple", deck=1)
    play(mx, 1)

    load("10", deck=2)

    time.sleep(SETTLE)
    assert mx.deck(1).is_playing
    assert mx.deck(1).duration == TRACKS["apple"]


def test_library_has_changed_since_the_script_started(mx, load):
    load("mango")
    # What Python would have if "apple" had been added to Mixxx after it started.
    loader = mx.deck(1)._track_loader
    others = [track for track in loader._tracks if track.title != "apple"]
    old = [replace(track, index=i) for i, track in enumerate(others)]
    loader.set_tracks(old)
    loader._library.row = next(track.index for track in old if track.title == "mango")

    load("apple")


def test_restores_ascending_order(mx, load):
    load("mango")
    sorting = mx.deck(1)._track_loader._sorting
    sorting._commands.descending.on()
    wait_until(mx, lambda: sorting._readings.is_descending, "Mixxx to sort descending")

    load("apple")

    assert sorting._readings.is_descending is False


def test_file_outside_the_library(mx, tmp_path):
    with pytest.raises(LoadError, match="Not a track in your Mixxx library"):
        mx.deck(1).load(tmp_path / "missing.wav")
    assert mx.deck(1).is_loaded is False


def test_path_spelling(mx):
    path = str(path_of("apple")).replace("\\", "/").upper()

    mx.deck(1).load(path)

    assert mx.deck(1).duration == TRACKS["apple"]
