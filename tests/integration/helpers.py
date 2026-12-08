"""Shared by the integration tests."""

from ..make_test_library import file_names
from . import mixxx

# Long enough for an unwanted change to be reported, before checking there is none.
SETTLE = 0.5

# Mixxx's defaults. It saves both between sessions, so a test that changes them
# would otherwise change them for the tests after it, and for later runs.
DEFAULT_SIDES = {1: "left", 2: "right", 3: "left", 4: "right"}
DEFAULT_CROSSFADER = 0.0
# RateRangePercent in the test profile's mixxx.cfg
DEFAULT_TEMPO_RANGE = 0.08


def path_of(title):
    """The path of the track with a title."""
    return mixxx.MUSIC / file_names()[title]


def wait_until(mx, predicate, what, timeout=5.0):
    mx._connection.wait(predicate, timeout, what)


def play(mx, number):
    """Play a deck, and wait for Mixxx to report that it is playing."""
    deck = mx.deck(number)
    deck.play()
    wait_until(mx, lambda: deck.is_playing, f"deck {number} to play")
