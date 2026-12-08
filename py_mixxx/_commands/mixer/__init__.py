"""The Mixer class, put together from one file per feature, like Deck."""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import crossfader, main_volume
from .crossfader import Crossfader
from .main_volume import MainVolume

_FEATURES = (crossfader, main_volume)


class Mixer(Crossfader, MainVolume, ControlGroup):
    _name = "[Master]"

    _commands = CommandSet(**combine("Mixer", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Mixer", _FEATURES, "READINGS"))
