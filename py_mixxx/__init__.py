"""
Control Mixxx from Python.
"""

# TODO add a link to usage documentation

from ._client import PyMixxx
from ._commands import Deck
from ._console import enable_colored_tracebacks

enable_colored_tracebacks()

__all__ = ["PyMixxx", "Deck"]
