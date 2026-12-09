"""Runs first, as it needs a Mixxx that has only just started."""

from py_mixxx import PyMixxx

from ..make_test_library import TRACKS
from . import mixxx
from .helpers import file_name_of


def test_connecting_waits_for_mixxx_to_load(profile):
    assert mixxx.saw_loading(), "Mixxx never replied that it was still loading"


def test_track_loads_straight_after_booting(profile):
    with PyMixxx(profile) as mx:
        mx.deck(1).load(file_name_of("apple"))
        assert mx.deck(1).duration == TRACKS["apple"]
