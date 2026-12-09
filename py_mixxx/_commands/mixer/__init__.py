"""The Mixer class, put together from one file per feature, like Deck."""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import crossfader, volume
from .crossfader import Crossfader
from .volume import Volume

_FEATURES = (crossfader, volume)


class Mixer(Crossfader, Volume, ControlGroup):
    """Mixxx's mixer: the crossfader and the main volume of the whole mix.

    Get the mixer with mx.mixer.
    """

    _name = "[Master]"

    _commands = CommandSet(**combine("Mixer", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Mixer", _FEATURES, "READINGS"))
