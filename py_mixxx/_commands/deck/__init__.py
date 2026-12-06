"""The Deck class, put together from one file per feature.

Each feature file declares its COMMANDS and READINGS beside a mixin class with
the methods that use them. To add a feature, add a file and list it here.
"""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import beats, crossfader, cue, hotcues, loading, loops, position, transport
from .beats import Beats
from .crossfader import Crossfader
from .cue import Cue
from .hotcues import Hotcues
from .loading import Loading
from .loops import Loops
from .position import Position
from .transport import Transport

# Mixxx sends the readings in this order when the mapping starts.
_FEATURES = (position, transport, loading, crossfader, beats, cue, hotcues, loops)



class Deck(
    Transport,
    Loading,
    Position,
    Beats,
    Cue,
    Hotcues,
    Loops,
    Crossfader,
    ControlGroup,
):
    """One of Mixxx's four decks.

    Get a deck with mx.deck(number).
    """

    _name = "[Channel{deck}]"

    _commands = CommandSet(**combine("Deck", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Deck", _FEATURES, "READINGS"))

    def __init__(self, connection, deck=None):
        super().__init__(connection, deck)
        self._held_rolls = []  # loop roll lengths in beats, in the order held
