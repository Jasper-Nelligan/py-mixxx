"""
Control Mixxx from Python.
"""

from ._client import PyMixxx
from ._commands import Deck
from ._console import install_excepthook

install_excepthook()

__all__ = ["PyMixxx", "Deck"]
