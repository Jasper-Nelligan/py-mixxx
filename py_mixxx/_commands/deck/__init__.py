"""The Deck class, put together from one file per feature.

Each feature file declares its COMMANDS and READINGS beside a mixin class with
the methods that use them. To add a feature, add a file and list it here.
"""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import (
    beats,
    crossfader,
    cue,
    effects,
    eq,
    gain,
    hotcues,
    key,
    keylock,
    loading,
    loops,
    pitch,
    position,
    quantize,
    sync,
    tempo,
    transport,
    volume,
)
from .beats import Beats
from .crossfader import Crossfader
from .cue import Cue
from .effects import Effects
from .eq import Eq
from .gain import Gain
from .hotcues import Hotcues
from .key import Key
from .keylock import KeyLock
from .loading import Loading
from .loops import Loops
from .pitch import Pitch
from .position import Position
from .quantize import Quantize
from .sync import Sync
from .tempo import Tempo
from .transport import Transport
from .volume import Volume

# Mixxx sends the readings in this order when the mapping starts.
_FEATURES = (
    position,
    transport,
    loading,
    crossfader,
    beats,
    cue,
    hotcues,
    loops,
    quantize,
    sync,
    tempo,
    keylock,
    pitch,
    volume,
    gain,
    eq,
    effects,
    key,
)


class Deck(
    Transport,
    Loading,
    Position,
    Beats,
    Cue,
    Hotcues,
    Loops,
    Quantize,
    Sync,
    Tempo,
    KeyLock,
    Pitch,
    Crossfader,
    Volume,
    Gain,
    Eq,
    Effects,
    Key,
    ControlGroup,
):
    """One of Mixxx's four decks.

    Get a deck with mx.deck(number).
    """

    _name = "[Channel{deck}]"

    _commands = CommandSet(**combine("Deck", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Deck", _FEATURES, "READINGS"))

    def __init__(self, connection, deck=None, effect_names=()):
        super().__init__(connection, deck)
        self._held_rolls = []  # loop roll lengths in beats, in the order held
        self._effect_names = tuple(effect_names)  # Mixxx's effect list, in order
