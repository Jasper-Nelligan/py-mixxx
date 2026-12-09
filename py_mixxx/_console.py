"""Add colors to terminal output"""

import functools
import os
import sys
import traceback

_STD_ERROR_HANDLE = -12
_VIRTUAL_TERMINAL_PROCESSING = 0x0004
_PACKAGE_PREFIX = os.path.dirname(__file__) + os.sep


def redText(text):
    return _color(text, 31)


def yellowText(text):
    return _color(text, 33)


def _color(text, code):
    """Return text unchanged if stderr is not a terminal, such as a log file."""
    if sys.stderr is None or not sys.stderr.isatty():
        return text
    _enable_windows_color_codes()
    return f"\033[{code}m{text}\033[0m"


@functools.cache
def _enable_windows_color_codes():
    """Make the Windows console interpret color codes"""
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(_STD_ERROR_HANDLE)
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | _VIRTUAL_TERMINAL_PROCESSING)


def enable_colored_tracebacks():
    """Show the traceback in color for an uncaught error that came through py-mixxx.

    Errors that did not come through py-mixxx are passed to the previous hook.
    """
    previous = sys.excepthook

    def colored_excepthook(exc_type, error, trace):
        passed_through_py_mixxx = issubclass(exc_type, Exception) and any(
            frame.f_code.co_filename.startswith(_PACKAGE_PREFIX)
            for frame, _ in traceback.walk_tb(trace)
        )
        if not passed_through_py_mixxx or sys.stderr is None:
            previous(exc_type, error, trace)
            return
        text = "".join(traceback.format_exception(exc_type, error, trace))
        sys.stderr.write(redText(text.rstrip("\n")) + "\n")

    sys.excepthook = colored_excepthook
