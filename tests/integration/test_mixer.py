import time

import pytest

from py_mixxx._protocol import DECKS

from .helpers import (
    DEFAULT_CROSSFADER,
    DEFAULT_SIDES,
    SETTLE,
    file_name_of,
    play,
    wait_until,
)


# -- crossfader -------------------------------------------------------------------


# These fall exactly on a step, so they should come back exactly.
@pytest.mark.parametrize("position", [-1.0, -0.5, 0.0, 0.5, 1.0])
def test_crossfader_round_trip(mx, position):
    if position == 0.0:
        mx.mixer.set_crossfader(1.0)  # 0.0 is where it starts, so move it away first
        wait_until(mx, lambda: mx.mixer.crossfader == 1.0, "the crossfader to move")
    mx.mixer.set_crossfader(position)
    wait_until(
        mx, lambda: mx.mixer.crossfader == position, f"the crossfader to reach {position}"
    )


def test_crossfader_between_steps(mx):
    mx.mixer.set_crossfader(0.123)
    wait_until(
        mx,
        lambda: mx.mixer.crossfader == pytest.approx(0.123, abs=1e-3),
        "the crossfader to reach 0.123",
    )


def test_crossfader_starts_known(mx):
    assert mx.mixer.crossfader == DEFAULT_CROSSFADER


# -- deck sides -------------------------------------------------------------------


def test_sides_start_known(mx):
    assert {n: mx.deck(n).orientation for n in DECKS} == DEFAULT_SIDES


@pytest.mark.parametrize("number", DECKS)
@pytest.mark.parametrize("side", ["left", "center", "right"])
def test_set_orientation(mx, number, side):
    deck = mx.deck(number)
    if deck.orientation == side:
        other = "center" if side != "center" else "left"
        deck.set_orientation(other)
        wait_until(mx, lambda: deck.orientation == other, f"deck {number} to move")
    deck.set_orientation(side)
    wait_until(
        mx, lambda: deck.orientation == side, f"deck {number} to be on the {side}"
    )

    time.sleep(SETTLE)
    others = {n: mx.deck(n).orientation for n in DECKS if n != number}
    assert others == {n: s for n, s in DEFAULT_SIDES.items() if n != number}


def test_centre_spelling(mx):
    deck = mx.deck(1)
    deck.set_orientation("centre")
    wait_until(mx, lambda: deck.orientation == "center", "deck 1 to be in the center")


# -- main volume ------------------------------------------------------------------


def test_main_volume(mx):
    try:
        mx.mixer.set_volume(2.0)
        wait_until(mx, lambda: mx.mixer.volume == 2.0, "the main volume to double")
    finally:
        mx.mixer.set_volume(1.0)
    wait_until(mx, lambda: mx.mixer.volume == 1.0, "the main volume to reset")


def test_main_level(mx):
    mx.deck(1).load(file_name_of("apple"))
    play(mx, 1)
    wait_until(mx, lambda: mx.mixer.level > 0, "the main level meter to move")
    assert mx.mixer.is_clipping in (True, False)
