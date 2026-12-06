"""The Mixer class, put together from one file per feature, like Deck."""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import crossfader
from .crossfader import Crossfader

_FEATURES = (crossfader,)


class Mixer(Crossfader, ControlGroup):
    _name = "[Master]"

    _commands = CommandSet(**combine("Mixer", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Mixer", _FEATURES, "READINGS"))
