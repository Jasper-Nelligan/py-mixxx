import time

from ..._controls import Reading, Trigger

# Two ejects within 0.5 s bring back an earlier track, and two loads within 0.5 s
# can clone another deck.
_DOUBLE_TAP_GAP = 0.6
_REACTION_TIMEOUT = 5.0

COMMANDS = dict(
    load=Trigger("LoadSelectedTrack", note=5),
    eject=Trigger("eject", note=11),
)

READINGS = dict(
    is_loaded=Reading("track_loaded", "switch", note=0x22),
)


def _wait_out_double_tap(since):
    time.sleep(max(0.0, since + _DOUBLE_TAP_GAP - time.monotonic()))


class Loading:
    """Deck methods for loading and ejecting tracks."""

    def __init__(self, connection, deck):
        super().__init__(connection, deck)
        # A previous script may have only just used the deck.
        self._last_eject = self._last_load = time.monotonic()

    def load(self, timeout=10.0):
        """Load the track selected in Mixxx and return its length.

        Stops and empties the deck first.

        Args:
            timeout: Seconds to wait for the track to load.

        Returns:
            The track's length in seconds.

        Raises:
            TimeoutError: Nothing loads, or the deck can't be stopped or emptied.
        """
        duration = self.load_selected(timeout)
        if duration is None:
            raise TimeoutError(f"timed out waiting for deck {self._deck} to load")
        return duration

    def load_selected(self, timeout=10.0):
        """Like load(), but returns None if nothing loads.

        Args:
            timeout: Seconds to wait for the track to load.

        Returns:
            The track's length in seconds, or None if nothing loads.

        Raises:
            TimeoutError: The deck can't be stopped or emptied.
        """
        self._empty()
        _wait_out_double_tap(self._last_load)
        self._commands.load.fire()
        try:
            self._connection.wait(
                lambda: self.is_loaded and self.duration,
                timeout,
                f"deck {self._deck} to load",
            )
        except TimeoutError:
            return None
        finally:
            self._last_load = time.monotonic()
        return self.duration

    def _empty(self):
        wait = self._connection.wait
        if self.is_playing:
            self.pause()
            wait(
                lambda: not self.is_playing,
                _REACTION_TIMEOUT,
                f"deck {self._deck} to stop",
            )
        # Ejecting an empty deck would reload the last ejected track.
        ejecting = self.is_loaded
        if ejecting:
            _wait_out_double_tap(self._last_eject)
            self._commands.eject.fire()
        try:
            wait(
                lambda: self.is_loaded is False and self._readings.duration == 0,
                _REACTION_TIMEOUT,
                f"deck {self._deck} to be empty",
            )
        finally:
            # Mixxx times the gap from when it handles the eject, which is before
            # it reports the deck as empty.
            if ejecting:
                self._last_eject = time.monotonic()

    @property
    def is_loaded(self):
        """True or False. None if unknown."""
        return self._readings.is_loaded
