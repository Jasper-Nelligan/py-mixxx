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
        self._commands.crossfader.set(position)

    @property
    def crossfader(self):
        return self._readings.crossfader
