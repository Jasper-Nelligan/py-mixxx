import time

from ..controls import Group, Reading, FixedValue, Switch

_TITLE = 2
_TIMEOUT = 5.0


class Sorting(Group):
    _name = "[Library]"

    # Sent to Mixxx
    _by_title = FixedValue("sort_column", _TITLE, note=12)
    _descending = Switch("sort_order", note=13)

    # Reported by Mixxx
    _column = Reading("sort_column", "integer", cc=0x10, lsb=0x30)
    _is_descending = Reading("sort_order", "switch", note=0x21)

    def sort_by_title(self):
        """Sort the library by title, ascending."""
        wait = self._connection.wait
        if self._column != _TITLE:
            self._by_title.fire()
            wait(lambda: self._column == _TITLE, _TIMEOUT, "Mixxx to sort by title")
            # Mixxx flips the sort order itself, just after the column changes.
            time.sleep(0.3)
        if self._is_descending:
            self._descending.off()
            wait(lambda: not self._is_descending, _TIMEOUT, "Mixxx to sort ascending")
