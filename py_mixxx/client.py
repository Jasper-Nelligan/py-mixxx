import sqlite3
import sys
from pathlib import Path

from . import config, generate_mapping
from .commands import Deck, Library, SearchBox, Sorting
from .connection import Connection
from .console import redText, yellowText
from .protocol import DECKS
from .deck_track_loader import DeckTrackLoader, LoadError
from .tracks import TracksError, read_all_tracks


class PyMixxx:
    def __init__(self, settings_path=None):
        """Install the mapping, read the tracks, then open the MIDI ports.

        settings_path is the Mixxx settings directory. It defaults to
        %LOCALAPPDATA%\\Mixxx.

        Exits the script if the mapping is installed or updated, so that it can be
        loaded in Mixxx. Also exits if the directory or its database is missing or
        invalid, the mapping can't be written, a port can't be opened, or Mixxx does
        not answer.
        """
        try:
            directory = config.check_directory(settings_path)
        except ValueError as error:
            sys.exit(redText(f"py-mixxx: {error}"))

        try:
            generate_mapping.install(directory)  # exits the script if mapping changed
        except OSError as error:
            sys.exit(
                redText(
                    f"py-mixxx: Could not install the mapping in {directory}: {error}"
                )
            )
        self._directory = directory

        self._tracks = self._read_tracks()  # in the order of their indexes

        try:
            self._connection = Connection()
        except OSError as error:  # includes ConnectionError
            color = yellowText if getattr(error, "is_warning", False) else redText
            sys.exit(color(f"py-mixxx: {error}"))
        self._decks = {deck: Deck(self._connection, deck) for deck in DECKS}
        self._library = Library(self._connection)
        self._track_loader = DeckTrackLoader(
            self._tracks,
            self._library,
            SearchBox(self._connection),
            Sorting(self._connection),
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._connection.close()

    def _read_tracks(self):
        try:
            return read_all_tracks(self._directory)
        except (sqlite3.Error, TracksError) as error:
            sys.exit(
                redText(
                    f"py-mixxx: Could not read the tracks in {self._directory}: {error}"
                )
            )

    def deck(self, number):
        if number not in DECKS:
            raise ValueError(f"deck must be one of {DECKS}, got {number!r}")
        return self._decks[number]

    def load_track(self, deck, path):
        """Load the track at path onto a deck, replacing its track.

        Exits the script if the file is not a track in the Mixxx library, the library
        can't be read, or the track can't be loaded.

        Reads the tracks again first, in case Mixxx's library has changed. Shows the
        main Tracks view in Mixxx and empties the search box. Don't change the
        selection in Mixxx while the script is running.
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
                    sys.exit(redText(f"py-mixxx: {error}"))
                return
        sys.exit(redText(f"py-mixxx: Not a track in your Mixxx library: {wanted}"))
