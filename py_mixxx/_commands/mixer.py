from .._controls import CommandSet, ControlGroup, Range, Reading, ReadingSet


class Mixer(ControlGroup):
    _name = "[Master]"

    _commands = CommandSet(
        crossfader=Range("crossfader", -1.0, 1.0, cc=0),
    )
    _readings = ReadingSet(
        crossfader=Reading(
            "crossfader", "range", cc=0x01, lsb=0x41, minimum=-1.0, maximum=1.0
        ),
    )

    def set_crossfader(self, position):
        self._commands.crossfader.set(position)

    @property
    def crossfader(self):
        return self._readings.crossfader
