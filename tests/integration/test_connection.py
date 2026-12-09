import subprocess
import sys

from py_mixxx import PyMixxx
from py_mixxx._commands import Deck
from py_mixxx._controls import Reading
from py_mixxx._protocol import DECKS

from ..make_test_library import TRACKS
from .helpers import file_name_of, play
from .mixxx import ROOT


def test_state_of_empty_decks(mx):
    for number in DECKS:
        for reading in Deck._controls(Reading):
            assert (reading, number) in mx._connection.state, (reading.label, number)
        deck = mx.deck(number)
        assert deck.is_loaded is False, number
        assert deck.is_playing is False, number
        assert deck.is_sync_locked is False, number
        assert deck.duration is None, number
        assert deck.position is None, number
        assert deck.time_left is None, number


def test_next_connection_sees_a_playing_deck(profile, clean_decks):
    with PyMixxx(profile) as first:
        first.deck(1).load(file_name_of("apple"))
        play(first, 1)

    with PyMixxx(profile) as second:
        assert second.deck(1).is_loaded is True
        assert second.deck(1).is_playing is True
        assert second.deck(1).duration == TRACKS["apple"]


def test_closing_releases_the_ports(profile, clean_decks):
    for _ in range(3):
        with PyMixxx(profile) as mixxx:
            connection = mixxx._connection
        assert connection._in.closed
        assert connection._out.closed


_CLOSE_REPEATEDLY = """
import time
from py_mixxx._connection import Connection
i, end = 0, time.monotonic() + 15
while time.monotonic() < end:
    i += 1
    connection = Connection()
    time.sleep(0.01 * (i % 5))  # so as not to keep closing at the same moment
    connection.close()
"""


def test_closing_while_decks_are_playing(mx):
    # Every deck, as more messages make it likelier to close while one is arriving.
    for number in DECKS:
        mx.deck(number).load(file_name_of("A-B"))
    for number in DECKS:
        play(mx, number)

    # In another process, as a hang would also stop pytest's timeout from working.
    subprocess.run(
        [sys.executable, "-c", _CLOSE_REPEATEDLY],
        cwd=ROOT,
        check=True,
        timeout=45,
    )

    assert mx.deck(1).is_playing, "the track ended before the test did"
