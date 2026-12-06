import time

from ..._controls import CommandSet, ControlGroup, FixedValue, Reading, ReadingSet, Switch

_TITLE = 2
_TIMEOUT = 5.0


class Sorting(ControlGroup):
    _name = "[Library]"

    _commands = CommandSet(
        by_title=FixedValue("sort_column", _TITLE, note=12),
        descending=Switch("sort_order", note=13),
    )
    _readings = ReadingSet(
        column=Reading("sort_column", "integer", cc=0x10, lsb=0x30),
        is_descending=Reading("sort_order", "switch", note=0x21),
    )

    def sort_by_title(self):
        """Sort the library by title, ascending."""
        wait = self._connection.wait
        if self._readings.column != _TITLE:
            self._commands.by_title.fire()
            wait(
                lambda: self._readings.column == _TITLE,
                _TIMEOUT,
                "Mixxx to sort by title",
            )
            # Mixxx flips the sort order itself, just after the column changes.
            time.sleep(0.3)
        if self._readings.is_descending:
            self._commands.descending.off()
            wait(
                lambda: not self._readings.is_descending,
                _TIMEOUT,
                "Mixxx to sort ascending",
            )
