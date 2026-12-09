import sqlite3
import sys
from pathlib import Path

from . import _config as config, _generate_mapping as generate_mapping
from ._commands import Deck, Library, Mixer, Recording, SearchBox, Sorting
from ._connection import Connection
from ._console import redText, yellowText
from ._protocol import DECKS
from ._deck_track_loader import DeckTrackLoader
from ._effects import read_effect_names
from ._errors import LoadError, MixxxNotReadyError, TracksError
from ._tracks import read_all_tracks


def _exit(error, context=None, warning=False):
    color = yellowText if warning else redText
    message = error if context is None else f"{context}: {error}"
    sys.exit(color(f"py-mixxx: {message}"))


# TODO the whole "Use it in a `with` statement" bit should be in the api doc, not in the code. Should check all the docstrings everywhere when creating the api reference
class PyMixxx:
    r"""Connects and controls a running Mixxx instance through MIDI signals.

    Use it in a `with` statement so the connection is closed when your script
    finishes. Leaving the block also lets go of any loop rolls still held.

    Exits your script if a failure occurs.

    Example:
        from py_mixxx import PyMixxx

        with PyMixxx() as mx:
            mx.load_track(1, r"C:\Music\song.mp3")
            mx.deck(1).play()

        # With a custom settings directory:
        with PyMixxx(r"D:\Mixxx") as mx:
            ...
    """

    def __init__(self, settings_path=None):
        r"""Connect to Mixxx.

        Mixxx must be running, with the mapping enabled, before you create the
        object.

        What it does:
            1. Installs or updates the py-mixxx controller mapping if needed. On
               the first run, it installs the mapping and exits with instructions
               for enabling it in Mixxx.
            2. Connects to Mixxx. If Mixxx is still loading, it waits up to five
               minutes.
            3. Reads your track library.
            4. Reads your effect list from Mixxx's effects.xml. If it can't be
               read, warns, and Deck.load_effect() won't load anything.

        Args:
            settings_path: Your Mixxx settings directory. Defaults to
                %LOCALAPPDATA%\Mixxx. Backslash paths need an r prefix
                (r"C:\path\to\Mixxx"); forward slashes also work
                ("C:/path/to/Mixxx").

        Exits the script with an error message if:
            - the settings directory doesn't exist or has no mixxx.cfg
            - the track library can't be read
            - the mapping can't be written
            - the MIDI port is missing or can't be opened
            - Mixxx doesn't answer, or takes more than five minutes to finish
              loading
        """
        try:
            directory = config.check_directory(settings_path)
        except ValueError as error:
            _exit(error)

        try:
            generate_mapping.install(directory)  # exits the script if mapping changed
        except OSError as error:
            _exit(error, f"Could not install the mapping in {directory}")
        self._directory = directory

        self._tracks = self._read_tracks()
        effect_names = read_effect_names(directory)

        try:
            self._connection = Connection()
        except MixxxNotReadyError as error:
            _exit(error, warning=True)
        except OSError as error:
            _exit(error)
        self._decks = {
            deck: Deck(self._connection, deck, effect_names) for deck in DECKS
        }
        self._library = Library(self._connection)
        self._mixer = Mixer(self._connection)
        self._recording = Recording(self._connection)
        self._track_loader = DeckTrackLoader(
            self._tracks,
            self._library,
            SearchBox(self._connection),
            Sorting(self._connection),
        )

    def __enter__(self):
        return self

    def __exit__(self, *_exc_info):
        # A roll left held would keep the deck looping after the script ends.
        try:
            for deck in self._decks.values():
                deck.end_roll()
        finally:
            self._connection.close()

    def _read_tracks(self):
        try:
            return read_all_tracks(self._directory)
        except (sqlite3.Error, TracksError) as error:
            _exit(error, f"Could not read the tracks in {self._directory}")

    def deck(self, number):
        """Return the Deck with this number.

        Args:
            number: The deck number, 1 to 4.

        Raises:
            ValueError: The number isn't 1 to 4.
        """
        if number not in DECKS:
            raise ValueError(f"deck must be one of {DECKS}, got {number!r}")
        return self._decks[number]

    def set_crossfader(self, position):
        """Move the crossfader.

        The crossfader blends only the decks assigned to its left or right side.
        Decks in the center ignore it. See Deck.set_orientation(). Moves
        straight to the position, and doesn't wait for Mixxx to confirm.

        Args:
            position: -1.0 for full left, 0.0 for the middle, 1.0 for full
                right, or anything in between.

        Raises:
            ValueError: position is outside -1.0 to 1.0.
        """
        self._mixer.set_crossfader(position)

    @property
    def crossfader(self):
        """The crossfader's position, from -1.0 (full left) to 1.0 (full right).

        Returns:
            The latest position Mixxx reported, or None if unknown.
        """
        return self._mixer.crossfader

    def set_main_volume(self, volume):
        """Turn the main volume knob, to set the loudness of the whole mix.

        Applies after the decks are mixed together. To match the loudness of
        different tracks, use Deck.set_gain() instead. Turning this down
        doesn't fix distortion that already happens on a deck. Doesn't wait
        for Mixxx to confirm.

        Args:
            volume: From 0.0 (silent) to 5.0, where 1.0 leaves the mix
                unchanged.

        Raises:
            ValueError: volume is outside 0.0 to 5.0.
        """
        self._mixer.set_main_volume(volume)

    @property
    def main_volume(self):
        """Where the main volume knob is set.

        Returns:
            A float from 0.0 to 5.0, where 1.0 leaves the mix unchanged. None
            if unknown.
        """
        return self._mixer.main_volume

    @property
    def main_level(self):
        """How loud the whole mix is right now, as shown on the main level meter.

        Returns:
            A float from 0.0 (silent) to 1.0 (full scale). None if unknown.
        """
        return self._mixer.main_level

    @property
    def is_main_clipping(self):
        """Whether the whole mix is clipping right now: True or False.

        Turns on and off with the music, so a single read can miss it. Lower
        the main volume, or the gain of the loudest deck, if it keeps turning
        on.

        Returns:
            True while the mix is clipping, False otherwise. None if unknown.
        """
        return self._mixer.is_main_clipping

    def start_recording(self):
        """Start recording the main mix to a file.

        Does nothing if Mixxx is already recording. Set the file's folder and
        format in Mixxx under Preferences -> Recording. Waits for Mixxx to
        confirm that it is starting.

        Exits the script with an error message if Mixxx doesn't start recording
        within five seconds, for example because it can't write to the folder.
        """
        try:
            self._recording.start_recording()
        except TimeoutError as error:
            _exit(error)

    def stop_recording(self):
        """Stop recording the main mix, and finish the file.

        Does nothing if Mixxx isn't recording. Waits for Mixxx to confirm that
        it has stopped.

        Exits the script with an error message if Mixxx doesn't stop recording
        within five seconds.
        """
        try:
            self._recording.stop_recording()
        except TimeoutError as error:
            _exit(error)

    @property
    def recording_status(self):
        """Whether Mixxx is recording the main mix.

        Returns:
            "off", "starting" (getting ready to record), or "recording". None if
            unknown.
        """
        return self._recording.recording_status

    @property
    def is_recording(self):
        """Whether Mixxx is recording or starting to record.

        Returns:
            True if recording_status is "starting" or "recording", False if it
            is "off". None if unknown.
        """
        status = self._recording.recording_status
        return None if status is None else status != "off"

    def load_track(self, deck, path):
        r"""Load a library track onto a deck, replacing its track.

        Reads your track library again each time, so changes from a Mixxx library
        scan are picked up without restarting your script. Shows the main Tracks
        view in Mixxx and empties the search box. Don't change the selection in
        Mixxx while the script is running.

        Args:
            deck: The deck number, 1 to 4.
            path: The track's file. For a path with backslashes, add r before
                the opening quote: r"C:\Music\song.mp3". Forward slashes also
                work: "C:/Music/song.mp3".

        Raises:
            ValueError: The deck number isn't 1 to 4.

        Exits the script with an error message if:
            - the file isn't in your library
            - the track library can't be read or the track can't be loaded
            - the deck can't be stopped or emptied
            - Mixxx doesn't confirm that the library is sorted by title
        """
        target = self.deck(deck)
        print("py-mixxx: Loading tracks...", file=sys.stderr, flush=True)
        self._tracks = self._read_tracks()
        self._track_loader.set_tracks(self._tracks)

        wanted = Path(path).resolve()
        for track in self._tracks:
            if Path(track.location).resolve() == wanted:
                try:
                    self._track_loader.load(target, track.index)
                except (LoadError, TimeoutError) as error:
                    _exit(error)
                return
        _exit(wanted, "Not a track in your Mixxx library")
