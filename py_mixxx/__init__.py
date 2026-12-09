"""
Control Mixxx from Python.
"""

# TODO add a link to usage documentation

from ._client import PyMixxx
from ._commands import Deck, Mixer, Recording
from ._console import enable_colored_tracebacks
from ._errors import LoadError

enable_colored_tracebacks()

__all__ = ["PyMixxx", "Deck", "Mixer", "Recording", "LoadError"]
