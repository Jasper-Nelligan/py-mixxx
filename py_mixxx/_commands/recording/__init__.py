"""The Recording class, put together from one file per feature, like Deck."""

from ..._controls import CommandSet, ControlGroup, ReadingSet
from .._features import combine
from . import recording
from .recording import MixRecording

_FEATURES = (recording,)


class Recording(MixRecording, ControlGroup):
    """Mixxx's recorder, for recording the main mix to a file.

    Get the recorder with mx.recording.
    """

    _name = "[Recording]"

    _commands = CommandSet(**combine("Recording", _FEATURES, "COMMANDS"))
    _readings = ReadingSet(**combine("Recording", _FEATURES, "READINGS"))
