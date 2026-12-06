import time

from .._controls import (
    CommandSet,
    ControlGroup,
    FixedValue,
    Reading,
    ReadingSet,
    Switch,
    Trigger,
)

# Two ejects within 0.5 s bring back an earlier track, and two loads within 0.5 s
# can clone another deck.
_DOUBLE_TAP_GAP = 0.6
_REACTION_TIMEOUT = 5.0

# Mixxx's orientation values, in order
_SIDES = ("left", "center", "right")


def _wait_out_double_tap(since):
    time.sleep(max(0.0, since + _DOUBLE_TAP_GAP - time.monotonic()))


class Deck(ControlGroup):
    """One of Mixxx's four decks.

    Get a deck with mx.deck(number).
    """

    _name = "[Channel{deck}]"

    _commands = CommandSet(
        play=Switch("play", note=1),
        load=Trigger("LoadSelectedTrack", note=5),
        sync=Switch("sync_enabled", note=7),
        eject=Trigger("eject", note=11),
        orientation_left=FixedValue("orientation", 0, note=12),
        orientation_center=FixedValue("orientation", 1, note=13),
        orientation_right=FixedValue("orientation", 2, note=14),
    )

    # In this order when the mapping starts
    _readings = ReadingSet(
        duration=Reading("duration", "integer", cc=0x15, lsb=0x35),
        is_playing=Reading("play", "switch", note=0x21),
        is_loaded=Reading("track_loaded", "switch", note=0x22),
        is_synced=Reading("sync_enabled", "switch", note=0x23),
        position=Reading("playposition", "fraction", cc=0x11, lsb=0x31),
        orientation=Reading("orientation", "integer", cc=0x12, lsb=0x32),
    )

    def __init__(self, connection, deck):
        super().__init__(connection, deck)
        # A previous script may have only just used the deck.
        self._last_eject = self._last_load = time.monotonic()

    # -- commands ---------------------------------------------------------

    def play(self):
        """Start playing. Doesn't wait for Mixxx to confirm."""
        self._commands.play.on()

    def pause(self):
        """Pause. Doesn't wait for Mixxx to confirm."""
        self._commands.play.off()

    # TODO is this beat sync? Should rename it if it is
    def sync(self, enabled=True):
        """Turn tempo sync on or off. Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to turn sync on, False to turn it off.
        """
        self._commands.sync.set(enabled)

    def set_orientation(self, side):
        """Assign the deck to a side of the crossfader.

        A deck on the left or right is blended by the crossfader. A deck in the
        center ignores the crossfader and always plays at full volume. Mixxx
        keeps the assignment between sessions. Doesn't wait for Mixxx to
        confirm.

        Args:
            side: "left", "center" or "right". "centre" also works.

        Raises:
            ValueError: side isn't one of those.
        """
        side = "center" if side == "centre" else side
        if side not in _SIDES:
            raise ValueError(f"side must be 'left', 'center' or 'right', got {side!r}")
        getattr(self._commands, f"orientation_{side}").fire()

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

    # -- state ------------------------------------------------------------

    @property
    def is_playing(self):
        """True or False. None if unknown."""
        return self._readings.is_playing

    @property
    def is_loaded(self):
        """True or False. None if unknown."""
        return self._readings.is_loaded

    @property
    def is_synced(self):
        """Whether tempo sync is on: True or False. None if unknown."""
        return self._readings.is_synced

    @property
    def orientation(self):
        """The side of the crossfader the deck is assigned to.

        Mixxx keeps each deck's side between sessions, so read this rather than
        assuming the defaults (decks 1 and 3 on the left, 2 and 4 on the right).

        Returns:
            "left", "center" or "right". None if unknown.
        """
        value = self._readings.orientation
        if value is None or not 0 <= value < len(_SIDES):
            return None
        return _SIDES[value]

    @property
    def duration(self):
        """Length of the track in whole seconds.

        None if unknown or the deck is empty.
        """
        return self._readings.duration or None

    @property
    def position(self):
        """Seconds from the start of the track. None if unknown."""
        fraction, duration = self._readings.position, self.duration
        if fraction is None or duration is None:
            return None
        return fraction * duration

    @property
    def remaining(self):
        """Seconds until the end of the track. None if unknown."""
        position = self.position
        return None if position is None else self.duration - position

    # -- waiting ----------------------------------------------------------

    def wait_position(self, seconds, timeout=None):
        """Block until the deck reaches this many seconds from the start.

        Args:
            seconds: The position to wait for.
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused or empty.

        Raises:
            TimeoutError: The timeout runs out.
        """
        self._connection.wait(
            lambda: (p := self.position) is not None and p >= seconds,
            timeout,
            f"deck {self._deck} to reach {seconds} s",
        )

    def wait_remaining(self, seconds, timeout=None):
        """Block until the deck has this many seconds or less left.

        Args:
            seconds: The time left to wait for.
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused or empty.

        Raises:
            TimeoutError: The timeout runs out.
        """
        self._connection.wait(
            lambda: (r := self.remaining) is not None and r <= seconds,
            timeout,
            f"deck {self._deck} to have {seconds} s left",
        )
