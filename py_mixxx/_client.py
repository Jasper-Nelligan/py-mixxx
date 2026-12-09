import sqlite3
import sys

from . import _config as config, _generate_mapping as generate_mapping
from ._commands import Deck, Library, Mixer, Recording, SearchBox, Sorting
from ._connection import Connection
from ._console import redText, yellowText
from ._protocol import DECKS
from ._deck_track_loader import DeckTrackLoader
from ._effects import read_effect_names
from ._errors import MixxxNotReadyError, TracksError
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
            deck = mx.deck(1)
            deck.load(r"C:\Music\song.mp3")
            deck.play()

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

        # Read now, so a library that can't be read is reported at the start.
        try:
            tracks = read_all_tracks(directory)
        except (sqlite3.Error, TracksError) as error:
            _exit(error, f"Could not read the tracks in {directory}")
        effect_names = read_effect_names(directory)

        try:
            self._connection = Connection()
        except MixxxNotReadyError as error:
            _exit(error, warning=True)
        except OSError as error:
            _exit(error)
        track_loader = DeckTrackLoader(
            tracks,
            Library(self._connection),
            SearchBox(self._connection),
            Sorting(self._connection),
            lambda: read_all_tracks(directory),
        )
        self._decks = {
            deck: Deck(self._connection, deck, effect_names, track_loader)
            for deck in DECKS
        }
        self._mixer = Mixer(self._connection)
        self._recording = Recording(self._connection)

    def __enter__(self):
        return self

    def __exit__(self, *_exc_info):
        # A roll left held would keep the deck looping after the script ends.
        try:
            for deck in self._decks.values():
                deck.end_roll()
        finally:
            self._connection.close()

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

    @property
    def mixer(self):
        """Mixxx's mixer, for the crossfader and the main volume.

        Returns:
            The Mixer. It's the same object every time, so you can keep it in
            a variable: mixer = mx.mixer.
        """
        return self._mixer

    @property
    def recording(self):
        """Mixxx's recorder, for recording the main mix to a file.

        Returns:
            The Recording. It's the same object every time, so you can keep it
            in a variable: recording = mx.recording.
        """
        return self._recording
