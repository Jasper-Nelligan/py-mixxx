"""Errors for py-mixxx. LoadError is public; the rest are internal."""


class PyMixxxError(Exception):
    """A problem with Mixxx or the setup that ends the script."""


class MixxxNotReadyError(PyMixxxError, ConnectionError):
    """Mixxx did not answer, or did not finish loading."""


class LoadError(PyMixxxError, RuntimeError):
    """A track couldn't be loaded onto a deck.

    Raised by Deck.load() when no track in your Mixxx library has the file
    name, more than one does, the library can't be read, or the track can't
    be found or loaded.
    """


class TracksError(PyMixxxError, RuntimeError):
    """The tracks could not be sorted."""
