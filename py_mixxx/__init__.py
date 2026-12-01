"""
Control Mixxx from Python.
"""

# TODO update docstring to refer to docs for this library

from .client import PyMixxx
from .console import install_excepthook

install_excepthook()

__all__ = ["PyMixxx"]
