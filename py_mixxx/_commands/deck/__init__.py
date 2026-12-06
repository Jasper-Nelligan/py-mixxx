"""The Deck class, put together from one file per feature.

Each feature file declares its COMMANDS and READINGS beside a mixin class with
the methods that use them. To add a feature, add a file and list it here.
"""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import beats, crossfader, cue, loading, position, transport
from .beats import Beats
from .crossfader import Crossfader
from .cue import Cue
from .loading import Loading
from .position import Position
from .transport import Transport

# Mixxx sends the readings in this order when the mapping starts.
_FEATURES = (position, transport, loading, crossfader, beats, cue)



class Deck(Transport, Loading, Position, Beats, Cue, Crossfader, ControlGroup):
    """One of Mixxx's four decks.

    Get a deck with mx.deck(number).
    """

    _name = "[Channel{deck}]"

    _commands = CommandSet(**combine("Deck", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Deck", _FEATURES, "READINGS"))
