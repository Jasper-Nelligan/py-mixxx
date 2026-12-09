"""Custom internal errors for py-mixxx"""


class PyMixxxError(Exception):
    """A problem with Mixxx or the setup that ends the script."""


class MixxxNotReadyError(PyMixxxError, ConnectionError):
    """Mixxx did not answer, or did not finish loading."""


class LoadError(PyMixxxError, RuntimeError):
    """A track could not be loaded by its index."""


class TracksError(PyMixxxError, RuntimeError):
    """The tracks could not be sorted."""
