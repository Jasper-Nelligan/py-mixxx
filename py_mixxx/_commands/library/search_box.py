import time

from ..._controls import CommandSet, ControlGroup, FixedValue, Trigger

_TRACKS_TABLE = 3


class SearchBox(ControlGroup):
    _name = "[Library]"

    _commands = CommandSet(
        clear=Trigger("clear_search", note=16),
        focus_tracks=FixedValue("focused_widget", _TRACKS_TABLE, note=17),
    )

    def clear(self):
        """Empty the search box of the view that Mixxx is showing."""
        self._commands.clear.fire()
        # Clearing moves the cursor into the search box.
        self._commands.focus_tracks.fire()
        # Mixxx searches 0.3 s after the text changes, by default. This also gives it
        # time to report the sort column of a view that has only just been shown.
        time.sleep(0.5)
