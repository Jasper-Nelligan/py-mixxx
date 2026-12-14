import sys
import time
from pathlib import PureWindowsPath

from ..._controls import Reading, Trigger
from ..._errors import LoadError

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
        self._loaded_track = None  # the last track that load put on the deck

    def load(self, file_name):
        """Load a track from your Mixxx library onto the deck, replacing its track.

        Finds the track by its file name, wherever the file is in your library
        folders. Stops and empties the deck first. Reads your track library
        again each time, so changes from a Mixxx library scan are picked up
        without restarting your script. Shows the main Tracks view in Mixxx,
        empties the search box and sorts the tracks by title. Other tracks may
        briefly appear on the deck while it finds yours. Don't change the
        selection in Mixxx while the script is running.

        Args:
            file_name: The name of the track's file, without its folder, like
                "song" or "song.mp3". The file type is optional: without it,
                song.mp3 and song.flac both count as "song", so add it to pick
                one. Upper and lower case don't matter.

        Returns:
            The track's length in seconds.

        Raises:
            ValueError: file_name includes a folder, or is empty.
            LoadError: No track in your library has that file name, more than
                one does (such as song.mp3 and song.flac for "song"), the library can't be read, or the track can't be
                found or loaded.
            TimeoutError: The deck can't be stopped or emptied, or Mixxx
                doesn't confirm that the library is sorted by title.
        """
        print("py-mixxx: Loading tracks...", file=sys.stderr, flush=True)
        try:
            track = self._track_loader.load_file_name(self, file_name)
        except LoadError as error:
            raise LoadError(f"Deck {self._deck}: {error}") from error.__cause__
        self._loaded_track = track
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

    def _describe(self):
        """Name the deck for an error message, with its track's file if known."""
        name = f"deck {self._deck}"
        track = self._loaded_track
        # A track loaded by hand in Mixxx can only be told apart by its length.
        if track and self.is_loaded and self.duration == track.reported_duration:
            name += f" ({PureWindowsPath(track.location).name})"
        return name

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
