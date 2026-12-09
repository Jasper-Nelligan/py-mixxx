"""Errors that py-mixxx raises internally and turns into exit messages."""


class PyMixxxError(Exception):
    """A problem with Mixxx or the setup that ends the script."""


class PyMixxxWarning(PyMixxxError):
    """A PyMixxxError the user can likely fix by checking or restarting Mixxx."""


class MixxxNotReadyError(PyMixxxWarning, ConnectionError):
    """Mixxx did not answer, or did not finish loading."""


class LoadError(PyMixxxError, RuntimeError):
    """A track could not be loaded by its index."""


class TracksError(PyMixxxError, RuntimeError):
    """The tracks could not be sorted."""
