import time

import pytest

from py_mixxx import PyMixxx
from py_mixxx._protocol import DECKS

from . import mixxx
from .helpers import DEFAULT_CROSSFADER, DEFAULT_SIDES, DEFAULT_TEMPO_RANGE


def _reset_mixer(mx):
    mx.mixer.set_crossfader(DEFAULT_CROSSFADER)
    for number, side in DEFAULT_SIDES.items():
        mx.deck(number).set_orientation(side)
    mx._connection.wait(
        lambda: mx.mixer.crossfader == DEFAULT_CROSSFADER
        and all(mx.deck(n).orientation == s for n, s in DEFAULT_SIDES.items()),
        5.0,
        "the crossfader and deck sides to be reset",
    )


def _reset(profile):
    with PyMixxx(profile) as mx:
        _reset_mixer(mx)
        decks = [mx.deck(number) for number in DECKS]
        for deck in decks:
            # A new connection may not know the decks' real state yet, so send
            # these always, not only when a deck looks like it is synced or playing.
            deck.sync_lock(False)
            deck.pause()
            deck.set_tempo_range(DEFAULT_TEMPO_RANGE)
            deck.set_tempo_slider(0)
        time.sleep(0.3)
        for deck in decks:
            deck._empty()
            mx._connection.wait(
                lambda: not deck.is_sync_locked,
                5.0,
                f"deck {deck._deck} to turn sync lock off",
            )


@pytest.fixture(scope="session")
def profile(request):
    """Starts Mixxx once per session and yields its profile path.

    Aborts the whole run if setup or the initial connection fails, and stops
    Mixxx on teardown.
    """
    plugins = request.config.pluginmanager
    reporter = plugins.get_plugin("terminalreporter")
    capture = plugins.get_plugin("capturemanager")

    def log(message):
        """Prints a message to pytest output straight away."""
        with capture.global_and_fixture_disabled():
            reporter.ensure_newline()
            reporter.write_line(message)

    log("Waiting for Mixxx to boot...")
    try:
        process = mixxx.start(log)
    except mixxx.SetupError as error:
        pytest.exit(str(error), returncode=1)
    try:
        # Connect once up front. PyMixxx exits on setup problems, which pytest
        # would otherwise report as an error in every test.
        try:
            with PyMixxx(mixxx.PROFILE):
                pass
        except SystemExit as error:
            pytest.exit(str(error), returncode=1)
        yield mixxx.PROFILE
        _reset(mixxx.PROFILE)  # Mixxx asks before closing if a deck is playing
    finally:
        mixxx.stop(process, log)


@pytest.fixture
def clean_decks(profile):
    """Leaves every deck empty, stopped and unsynced before the test."""
    _reset(profile)


@pytest.fixture
def mx(profile, clean_decks):
    with PyMixxx(profile) as mx:
        yield mx
