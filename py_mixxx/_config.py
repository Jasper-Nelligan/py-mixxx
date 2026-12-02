"""Find the Mixxx settings directory and check that it is one."""

import os
from pathlib import Path


def default_directory():
    local = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return Path(local) / "Mixxx"


def check_directory(path=None):
    """Return the settings directory at path, or the default one if path is None."""
    hint = ""
    if path is None:
        path = default_directory()
        hint = (
            "\nIf your Mixxx settings are in another folder, pass it to PyMixxx:\n"
            '  PyMixxx(r"C:\\path\\to\\Mixxx")'
        )
    # PowerShell doesn't expand %USERPROFILE%, so do it here.
    directory = Path(os.path.expandvars(path)).expanduser().resolve()
    if not directory.is_dir():
        raise ValueError(
            f"Mixxx settings directory does not exist: {directory}{hint}"
        )
    # Guards against a wrong path, such as the controllers folder itself.
    if not (directory / "mixxx.cfg").is_file():
        raise ValueError(
            f"Not a Mixxx settings directory (no mixxx.cfg): {directory}{hint}"
        )
    return directory
