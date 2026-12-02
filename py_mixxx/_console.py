"""Add colors to terminal output"""

import os
import sys
import traceback

_RED = 31
_YELLOW = 33
_PACKAGE_PREFIX = os.path.dirname(__file__) + os.sep


def redText(text):
    return _color(text, _RED)


def yellowText(text):
    return _color(text, _YELLOW)


def _color(text, code):
    """Return text unchanged if stderr is not a terminal, such as a log file."""
    if sys.stderr is None or not sys.stderr.isatty():
        return text
    os.system("")  # makes the Windows console interpret color codes
    return f"\033[{code}m{text}\033[0m"


def install_excepthook():
    """Show the traceback in red for an uncaught error that came through py-mixxx.

    It is yellow instead if the error has a true is_warning attribute. Other errors
    are passed to the previous hook.
    """
    previous = sys.excepthook

    def excepthook(kind, error, trace):
        ours = issubclass(kind, Exception) and any(
            frame.f_code.co_filename.startswith(_PACKAGE_PREFIX)
            for frame, _ in traceback.walk_tb(trace)
        )
        if not ours or sys.stderr is None:
            previous(kind, error, trace)
            return
        text = "".join(traceback.format_exception(kind, error, trace))
        color = yellowText if getattr(error, "is_warning", False) else redText
        sys.stderr.write(color(text.rstrip("\n")) + "\n")

    sys.excepthook = excepthook
