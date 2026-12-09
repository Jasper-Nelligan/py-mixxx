import sys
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

    def load(self, path):
        r"""Load a track from your Mixxx library onto the deck, replacing its track.

        Stops and empties the deck first. Reads your track library again each
        time, so changes from a Mixxx library scan are picked up without
        restarting your script. Shows the main Tracks view in Mixxx, empties
        the search box and sorts the tracks by title. Other tracks may briefly
        appear on the deck while it finds yours. Don't change the selection in
        Mixxx while the script is running.

        Args:
            path: The track's file. For a path with backslashes, add r before
                the opening quote: r"C:\Music\song.mp3". Forward slashes also
                work: "C:/Music/song.mp3".

        Returns:
            The track's length in seconds.

        Raises:
            LoadError: The file isn't in your library, the library can't be
                read, or the track can't be found or loaded.
            TimeoutError: The deck can't be stopped or emptied, or Mixxx
                doesn't confirm that the library is sorted by title.
        """
        print("py-mixxx: Loading tracks...", file=sys.stderr, flush=True)
        self._track_loader.load_path(self, path)
        return self.duration

    def _load_selected(self, timeout=10.0):
        """Load the track selected in Mixxx, and return its length.

        Stops and empties the deck first. Returns None if nothing loads within
        the timeout. Raises TimeoutError if the deck can't be stopped or emptied.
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
