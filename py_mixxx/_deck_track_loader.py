"""
Load a track onto a deck by its index, by moving Mixxx's library selection over MIDI.

Mixxx doesn't report which row is selected, so the row is remembered between loads.
When it's unknown, it is worked out by loading tracks and comparing their durations.
"""

import sqlite3
from difflib import SequenceMatcher
from pathlib import PureWindowsPath

from ._errors import LoadError, TracksError


class DeckTrackLoader:
    def __init__(self, tracks, library, search_box, sorting, read_tracks):
        self._tracks = tracks
        self._library = library
        self._search_box = search_box
        self._sorting = sorting
        self._read_tracks = read_tracks  # gives the library's tracks as they are now

    def set_tracks(self, tracks):
        """Replace the tracks, forgetting the selected row if they have changed."""
        if tracks != self._tracks:
            self._tracks = tracks
            self._library.row = None

    def load_file_name(self, deck, file_name):
        """Load the track whose file has this name, reading the library again first.

        The name may leave out the file type. A whole file name that matches wins
        over one that only matches without its file type, so "song.mp3" picks
        song.mp3 over song.mp3.flac. Returns the track that was loaded.
        """
        name = str(file_name)
        if not name or PureWindowsPath(name).name != name:
            raise ValueError(
                f"Give only the track's file name, like 'song' or 'song.mp3', "
                f"not {name!r}"
            )
        try:
            self.set_tracks(self._read_tracks())
        except (sqlite3.Error, TracksError) as error:
            raise LoadError(f"Could not read your Mixxx library: {error}") from error
        # Windows file names ignore case.
        wanted = name.casefold()
        files = [(track, PureWindowsPath(track.location)) for track in self._tracks]
        matches = [track for track, path in files if path.name.casefold() == wanted]
        if not matches:
            matches = [
                track for track, path in files if path.stem.casefold() == wanted
            ]
        if not matches:
            message = f"No track in your Mixxx library has the file name {name!r}"
            close = _close_file_names(wanted, [path for _, path in files])
            if close:
                message += ". Did you mean:\n" + "\n".join(f"  {c}" for c in close)
            raise LoadError(message)
        if len(matches) > 1:
            locations = "\n".join(f"  {track.location}" for track in matches)
            types = {PureWindowsPath(t.location).suffix.casefold() for t in matches}
            advice = (
                "Add the file type, like 'song.mp3', or rename all but one of them"
                if len(types) == len(matches)
                else "Rename all but one of them"
            )
            raise LoadError(
                f"More than one track in your Mixxx library has the file name "
                f"{name!r}. {advice}:\n{locations}"
            )
        self.load(deck, matches[0].index)
        return matches[0]

    def load(self, deck, index):
        if not self._tracks:
            raise LoadError("There are no tracks in your Mixxx library")
        if index not in range(len(self._tracks)):
            raise IndexError(
                f"index must be from 0 to {len(self._tracks) - 1}, got {index!r}"
            )
        target = self._tracks[index]
        self._library.show_tracks()
        # clear the search box after showing the main tracks view
        self._search_box.clear()
        self._sorting.sort_by_title()

        for _ in range(2):
            # Unknown until the load is verified, in case it is interrupted.
            row, self._library.row = self._library.row, None
            if row is None:
                row = self._find_row(deck)  # leaves that track loaded
                if row == index:
                    self._library.row = index
                    return
            self._library.move(index - row)  # both are in the list: can't wrap
            if deck._load_selected() == target.reported_duration:
                self._library.row = index
                return

        raise LoadError(
            f"Could not load {target.title!r}: the Python and Mixxx sort orders "
            "probably differ"
        )

    def _find_row(self, deck):
        """Return the selected row, whose track is left loaded on the deck."""
        duration = deck._load_selected()

        if duration is None:
            # With nothing selected, moving down selects the first row.
            self._library.move(1)
            duration = deck._load_selected()
            if duration is None:
                raise LoadError(
                    "Could not load tracks. Please make sure tracks exist in your "
                    "Mixxx library"
                )
            if duration == self._tracks[0].reported_duration:
                return 0

        count = len(self._tracks)
        candidates = range(count)  # the rows that the search may have started on
        for step in range(count):
            if step > 0:
                self._library.move(1)
                duration = deck._load_selected()
                if duration is None:
                    raise LoadError("Track failed to load")

            candidates = [
                start
                for start in candidates
                if self._tracks[(start + step) % count].reported_duration == duration
            ]
            if not candidates:
                raise LoadError("Order or durations don't match Mixxx")
            if len(candidates) == 1:
                return (candidates[0] + step) % count

        raise LoadError("Could not determine the current track")


_MAX_CLOSE_NAMES = 5
_CLOSE_RATIO = 0.6  # difflib's usual cutoff for a close match


def _close_file_names(wanted, paths):
    """Return the file names most like the wanted one, best first.

    A name that contains the wanted one, like "song - artist.mp3" for "song",
    comes first. The file type is left out when comparing, as it may be when loading.
    """
    scored = []
    for path in paths:
        name = path.name.casefold()
        if wanted in name:
            score = 2.0  # beats any ratio, which is at most 1
        else:
            score = max(
                SequenceMatcher(None, wanted, name).ratio(),
                SequenceMatcher(None, wanted, path.stem.casefold()).ratio(),
            )
        if score >= _CLOSE_RATIO:
            scored.append((-score, path.name))
    names = dict.fromkeys(name for _, name in sorted(scored))  # drops repeats
    return list(names)[:_MAX_CLOSE_NAMES]
