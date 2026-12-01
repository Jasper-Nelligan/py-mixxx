import time

from ..controls import Group, FixedValue, Trigger

_TRACKS_TABLE = 3


class SearchBox(Group):
    _name = "[Library]"

    _clear = Trigger("clear_search", note=16)
    _focus_tracks = FixedValue("focused_widget", _TRACKS_TABLE, note=17)

    def clear(self):
        """Empty the search box of the view that Mixxx is showing."""
        self._clear.fire()
        self._focus_tracks.fire()  # clearing moves the cursor into the search box
        # Mixxx searches 0.3 s after the text changes, by default. This also gives it
        # time to report the sort column of a view that has only just been shown.
        time.sleep(0.5)
