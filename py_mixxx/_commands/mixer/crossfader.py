from ..._controls import Range, Reading

COMMANDS = dict(
    crossfader=Range("crossfader", -1.0, 1.0, cc=0),
)

READINGS = dict(
    crossfader=Reading(
        "crossfader", "range", cc=0x01, lsb=0x41, minimum=-1.0, maximum=1.0
    ),
)


class Crossfader:
    """Mixer methods for the crossfader."""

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
        self._commands.crossfader.set(position)

    @property
    def crossfader(self):
        """The crossfader's position, from -1.0 (full left) to 1.0 (full right).

        Returns:
            The latest position Mixxx reported, or None if unknown.
        """
        return self._readings.crossfader
