import time

import pytest

from py_mixxx._protocol import DECKS

from ..make_test_library import TRACKS
from .helpers import SETTLE, path_of, play, wait_until

TITLE = "apple"
DURATION = TRACKS[TITLE]


@pytest.fixture
def deck(mx):
    """Deck 1, with a track loaded."""
    mx.load_track(1, path_of(TITLE))
    return mx.deck(1)


def test_play_and_pause(mx, deck):
    assert deck.is_loaded is True
    assert deck.is_playing is False

    play(mx, 1)
    deck.wait_position(1, timeout=10)
    deck.pause()
    wait_until(mx, lambda: not deck.is_playing, "deck 1 to pause")
    time.sleep(0.5)  # for the last position to arrive
    position = deck.position

    time.sleep(1)

    assert deck.position == pytest.approx(position, abs=0.1)
    assert deck.remaining == pytest.approx(DURATION - position, abs=0.1)


def test_wait_position(deck):
    deck.play()
    deck.wait_position(2, timeout=10)
    assert 2 <= deck.position < 4


def test_wait_remaining(deck):
    deck.play()
    deck.wait_remaining(DURATION - 2, timeout=10)
    assert DURATION - 4 < deck.remaining <= DURATION - 2


def test_length(deck):
    assert deck.length == pytest.approx(DURATION, abs=0.1)


def test_seek(mx, deck):
    deck.seek(DURATION / 2)
    wait_until(
        mx,
        lambda: deck.position == pytest.approx(DURATION / 2, abs=0.1),
        "deck 1 to seek",
    )
    assert deck.remaining == pytest.approx(DURATION / 2, abs=0.1)


@pytest.mark.parametrize("number", DECKS)
def test_decks_are_independent(mx, number):
    mx.load_track(number, path_of(TITLE))
    assert mx.deck(number).duration == DURATION
    play(mx, number)

    time.sleep(SETTLE)
    for other in set(DECKS) - {number}:
        assert mx.deck(other).is_playing is False
        assert mx.deck(other).is_loaded is False


def test_load_loads_the_selected_track(mx, deck):
    assert mx.deck(2).load() == DURATION
    assert mx.deck(2).duration == DURATION


def test_sync(mx, deck):
    mx.load_track(2, path_of("banana"))
    other = mx.deck(2)
    assert deck.is_synced is False

    deck.sync()
    wait_until(mx, lambda: deck.is_synced, "deck 1 to sync")
    time.sleep(SETTLE)
    assert other.is_synced is False

    other.sync()
    wait_until(mx, lambda: other.is_synced, "deck 2 to sync")

    deck.sync(False)
    wait_until(mx, lambda: not deck.is_synced, "deck 1 to turn sync off")
    time.sleep(SETTLE)
    assert other.is_synced is True


def test_beats(deck):
    deck.play()
    deck.wait_beat(timeout=5)
    # The test tracks are 120 BPM, so the flash lasts about 0.1 s.
    assert deck.is_on_beat is True or deck.beat_distance < 0.2

    distances = set()
    for _ in range(10):
        time.sleep(0.05)
        distances.add(deck.beat_distance)
    assert all(0.0 <= d <= 1.0 for d in distances)
    assert len(distances) > 1
    assert deck.beat_offset(deck) == 0.0


def test_main_cue(mx, deck):
    assert deck.cue is None
    deck.seek(2)
    wait_until(mx, lambda: deck.position == pytest.approx(2, abs=0.1), "deck 1 to seek")
    deck.set_cue()
    # Quantize may snap the cue to a beat, which are 0.5 s apart.
    wait_until(mx, lambda: deck.cue is not None, "the cue to be set")
    assert deck.cue == pytest.approx(2, abs=0.25)
    cue = deck.cue

    deck.seek(5)
    wait_until(mx, lambda: deck.position > 4, "deck 1 to seek")
    deck.jump_to_cue()
    wait_until(mx, lambda: deck.position < 4, "deck 1 to jump to the cue")
    time.sleep(SETTLE)
    assert deck.position == pytest.approx(cue, abs=0.1)
    assert deck.is_playing is False

    deck.jump_to_cue(play=True)
    wait_until(mx, lambda: deck.is_playing, "deck 1 to play from the cue")

    deck.wait_position(cue + 1, timeout=10)
    deck.jump_to_cue(play=False)
    wait_until(mx, lambda: not deck.is_playing, "deck 1 to stop at the cue")
    time.sleep(SETTLE)
    assert deck.position == pytest.approx(cue, abs=0.1)
