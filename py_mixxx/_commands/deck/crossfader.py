from ..._controls import FixedValue, Reading

# Mixxx's orientation values, in order
_SIDES = ("left", "center", "right")

COMMANDS = dict(
    orientation_left=FixedValue("orientation", 0, note=12),
    orientation_center=FixedValue("orientation", 1, note=13),
    orientation_right=FixedValue("orientation", 2, note=14),
)

READINGS = dict(
    orientation=Reading("orientation", "integer", cc=0x12, lsb=0x32),
)


class Crossfader:
    """Deck methods for the deck's side of the crossfader."""

    def set_orientation(self, side):
        """Assign the deck to a side of the crossfader.

        A deck on the left or right is blended by the crossfader. A deck in the
        center ignores the crossfader and always plays at full volume. Mixxx
        keeps the assignment between sessions. Doesn't wait for Mixxx to
        confirm.

        Args:
            side: "left", "center" or "right". "centre" also works.

        Raises:
            ValueError: side isn't one of those.
        """
        side = "center" if side == "centre" else side
        if side not in _SIDES:
            raise ValueError(f"side must be 'left', 'center' or 'right', got {side!r}")
        getattr(self._commands, f"orientation_{side}").fire()

    @property
    def orientation(self):
        """The side of the crossfader the deck is assigned to.

        Mixxx keeps each deck's side between sessions, so read this rather than
        assuming the defaults (decks 1 and 3 on the left, 2 and 4 on the right).

        Returns:
            "left", "center" or "right". None if unknown.
        """
        value = self._readings.orientation
        if value is None or not 0 <= value < len(_SIDES):
            return None
        return _SIDES[value]
