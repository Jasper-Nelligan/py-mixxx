import time

from ..._controls import CommandSet, ControlGroup, FixedValue, Trigger

# Moving up this many times reaches the top of the sidebar, even with a lot expanded.
_MAX_SIDEBAR_ROWS = 250


class Library(ControlGroup):
    _name = "[Playlist]"

    _commands = CommandSet(
        select_down=FixedValue("SelectTrackKnob", 1, note=10),
        select_up=FixedValue("SelectTrackKnob", -1, note=11),
        sidebar_up=FixedValue("SelectPlaylist", -1, note=14),
        toggle_sidebar_item=Trigger("ToggleSelectedSidebarItem", note=15),
    )

    def __init__(self, connection):
        super().__init__(connection)
        self.row = None  # index of the selected track, or None if unknown

    def show_tracks(self):
        """Show the main Tracks view, which is the top item in the sidebar."""
        for _ in range(_MAX_SIDEBAR_ROWS):
            self._commands.sidebar_up.fire()
        # Each toggle shows the item, and also expands or collapses it.
        self._commands.toggle_sidebar_item.fire()
        self._commands.toggle_sidebar_item.fire()

    def move(self, rows):
        """Move the selection down, or up if rows is negative.

        Mixxx wraps around at either end of the list.
        """
        step = self._commands.select_down if rows > 0 else self._commands.select_up
        row, self.row = self.row, None  # unknown if interrupted part-way
        for _ in range(abs(rows)):
            step.fire()
        self._settle()
        if row is not None:
            self.row = row + rows

    def _settle(self):
        time.sleep(0.1)  # let Mixxx move the selection before a load
