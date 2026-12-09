"""Create the test profile, and run Mixxx with it."""

import json
import re
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing
from pathlib import Path
from unittest import mock

import mido
from dotenv import dotenv_values

from py_mixxx import _connection as connection, _generate_mapping as generate_mapping
from py_mixxx._connection import PORT_NAME, Connection, _find_port
from py_mixxx._tracks import read_all_tracks

from ..make_test_library import (
    HOTCUES,
    SAVED_LOOPS,
    TRACKS,
    file_names,
    hotcue_rows,
    make_library,
    saved_loop_rows,
)

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "tests" / "mixxx_test_profile"
MUSIC = PROFILE / "library"
# Keeps the tests' recordings out of your own recordings folder.
RECORDINGS = PROFILE / "recordings"

# Written once the profile is complete. The profile is made again if it's out of date.
_MARKER = PROFILE / "py-mixxx-test-profile.json"
_DATABASE = PROFILE / "mixxxdb.sqlite"
_SETTINGS = f"""\
[Config]
show_menubar_hint 0

[Controller]
py-mixxx 1

[ControllerPreset]
py-mixxx {(PROFILE / "controllers" / "py-mixxx.midi.xml").as_posix()}

[Library]
RescanOnStartup 1

[Recording]
Directory {RECORDINGS.as_posix()}
"""  # the first stops a popup about hiding the menu bar
_MIXXX_EXE = r"C:\Program Files\Mixxx\mixxx.exe"
_LOOPMIDI_EXE = r"C:\Program Files (x86)\Tobias Erichsen\loopMIDI\loopMIDI.exe"
_ENV_FILE = ROOT / ".env"

_DELETE_PROFILE = f"Delete {PROFILE} and run again."
_CHECK_FOR_DIALOG = (
    "Run again and look for an error dialog in Mixxx, such as one about sound "
    f"hardware. If there isn't one, delete {PROFILE}."
)


class SetupError(Exception):
    """Mixxx could not be prepared for the tests."""


def start(log):
    """Start Mixxx with the test profile, and return its process once it is ready."""
    exe = _find_exe("Mixxx", _MIXXX_EXE, "MIXXX_EXE")
    _ensure_port(log)
    _close_leftover(log)
    if not _is_current():
        _create(exe, log)
    # Mixxx isn't running, so it will load this version.
    generate_mapping.generate(PROFILE / "controllers")
    _clear_main_cues()

    process = _launch(exe)
    try:
        _wait_until(
            _answers,
            240,
            "answer over MIDI and finish loading",
            process,
            _CHECK_FOR_DIALOG,
        )
        _wait_until(
            _library_is_ready, 60, "scan the test tracks", process, _DELETE_PROFILE
        )
    except BaseException:
        stop(process, log)
        raise
    return process


def stop(process, log):
    """Close Mixxx, and force it to exit if it doesn't."""
    if process.poll() is not None:
        return
    _request_close(process.pid)
    try:
        process.wait(30)
    except subprocess.TimeoutExpired:
        log(
            "Mixxx did not close within 30 s. Killing it. Run again and look for a "
            "popup when Mixxx closes."
        )
        process.kill()
        process.wait()


# -- checks -----------------------------------------------------------------------


def _find_exe(name, default, variable):
    """The location in the .env file if it has one, or else the default location."""
    # utf-8-sig, as Windows PowerShell can write a byte order mark.
    env = dotenv_values(_ENV_FILE, interpolate=False, encoding="utf-8-sig")
    # A path in .env never falls back to the default, which may be another version.
    exe = env.get(variable) or default
    if not Path(exe).is_file():
        raise SetupError(
            f"{name} not found at {exe}. Install it, or set {variable} to its "
            f"path in {_ENV_FILE}"
        )
    return exe


def _ensure_port(log):
    """Start loopMIDI if its port is missing. It is left running afterwards."""
    if _port_error() is None:
        return
    if not _loopmidi_is_running():
        exe = _find_exe("loopMIDI", _LOOPMIDI_EXE, "LOOPMIDI_EXE")
        log("Starting loopMIDI...")
        try:
            # Detached, so that it outlives the tests and doesn't hold their output.
            subprocess.Popen(
                [exe],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.DETACHED_PROCESS,
            )
        except OSError as error:
            raise SetupError(
                f"Could not start loopMIDI: {error}\nStart it yourself, then run again."
            ) from None
    # Also waits for a loopMIDI that was started just before the tests.
    _poll(lambda: _port_error() is None, 15)
    if (error := _port_error()) is not None:
        raise SetupError(f"{error} Add a port named {PORT_NAME!r} in loopMIDI.")


def _port_error():
    """Why the MIDI port can't be used, or None if it can."""
    try:
        _find_port(mido.get_output_names(), PORT_NAME)
        _find_port(mido.get_input_names(), PORT_NAME)
    except ConnectionError as error:
        return error
    return None


def _loopmidi_is_running():
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq loopMIDI.exe", "/NH"],
        capture_output=True,
        check=True,
        timeout=60,
    )
    return b"loopmidi.exe" in result.stdout.lower()


def _running():
    """(process id, command line) for each Mixxx."""
    script = (
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
        "Get-CimInstance Win32_Process -Filter \"Name='mixxx.exe'\" "
        "| ForEach-Object { [string]$_.ProcessId + ' ' + $_.CommandLine }"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=60,
    )
    lines = [line.partition(" ") for line in result.stdout.splitlines() if line]
    return [(int(pid), command_line) for pid, _, command_line in lines]


def _uses_profile(command_line):
    match = re.search(r'--settings-?path(?:=|\s+)(?:"([^"]*)"|(\S+))', command_line, re.I)
    return bool(match) and Path(match[1] or match[2]).resolve() == PROFILE


def _close_leftover(log):
    """Close a Mixxx left by an interrupted run, but never one with another profile."""
    leftover = _running()
    for _, command_line in leftover:
        if not _uses_profile(command_line):
            # It would share the MIDI port, and so obey the tests.
            raise SetupError(
                f"Close Mixxx before running the tests: {command_line}\n"
                "The tests never close a Mixxx that is using another profile."
            )
    if not leftover:
        return
    log("Closing the Mixxx left open by an earlier run...")
    if _try_close(force=False):
        return
    # Such as because it is asking for confirmation, as a deck is playing.
    log("It did not close. Killing it.")
    if not _try_close(force=True):
        raise SetupError("Mixxx is still open. Close it before running the tests.")


def _try_close(force):
    """Close each Mixxx with the test profile, and return whether none are left."""
    # Looked up again, so that a process id that has been reused isn't killed.
    for pid, command_line in _running():
        if _uses_profile(command_line):
            _request_close(pid, force)
    return _poll(lambda: not _running(), 15)


# -- the profile ------------------------------------------------------------------


def _description():
    # Mixxx stores absolute paths, so moving the repository makes it out of date too.
    return {
        "profile": str(PROFILE),
        "tracks": TRACKS,
        "hotcues": {title: dict(cues) for title, cues in HOTCUES.items()},
        "saved_loops": {title: list(loops) for title, loops in SAVED_LOOPS.items()},
        "settings": _SETTINGS,
    }


def _is_current():
    try:
        # Round-trip the description, as JSON turns the hotcue numbers into strings.
        return json.loads(_MARKER.read_text(encoding="utf-8")) == json.loads(
            json.dumps(_description())
        )
    except (OSError, ValueError):
        return False


def _create(exe, log):
    sound = PROFILE / "soundconfig.xml"
    saved_sound = sound.read_bytes() if sound.is_file() else None
    if PROFILE.exists():
        shutil.rmtree(PROFILE)
    PROFILE.mkdir()
    make_library(MUSIC)
    _create_database(exe)

    (PROFILE / "mixxx.cfg").write_text(_SETTINGS, encoding="utf-8")
    if saved_sound is not None:
        sound.write_bytes(saved_sound)
    _add_saved_loops(exe, log)
    _MARKER.write_text(json.dumps(_description()), encoding="utf-8")


def _create_database(exe):
    """Let Mixxx create its database, then add the music folder to it.

    Mixxx then waits for the user to choose a folder. It is forced to exit instead.
    """
    process = _launch(exe)
    try:
        seen = []

        def schema_is_stable():
            seen.append(_schema_version())
            return len(seen) >= 10 and seen[-1] and len(set(seen[-10:])) == 1

        _wait_until(
            schema_is_stable, 60, "create its database", process, _DELETE_PROFILE
        )
    finally:
        process.kill()
        process.wait()
    with closing(sqlite3.connect(_DATABASE)) as db, db:
        db.execute("INSERT INTO directories VALUES (?)", (MUSIC.as_posix(),))


def _add_saved_loops(exe, log):
    """Let Mixxx scan the test tracks, then add the hotcues and saved loops to them.

    Cues need the tracks' ids, so Mixxx must scan first. It is closed before the
    database is changed.
    """
    log("Scanning the test tracks...")
    generate_mapping.generate(PROFILE / "controllers")
    process = _launch(exe)
    try:
        _wait_until(
            _library_is_ready, 240, "scan the test tracks", process, _CHECK_FOR_DIALOG
        )
    finally:
        stop(process, log)
    with closing(sqlite3.connect(_DATABASE)) as db, db:
        for title, *cue in hotcue_rows() + saved_loop_rows():
            (track_id,) = db.execute(
                "SELECT id FROM library WHERE title = ?", (title,)
            ).fetchone()
            db.execute(
                "INSERT INTO cues (track_id, type, position, length, hotcue, color) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (track_id, *cue),
            )


def _clear_main_cues():
    """Remove main cues that earlier runs left in the library.

    Mixxx keeps them between sessions, so a test that sets one would otherwise
    change what the tests after it, and later runs, start with. Mixxx isn't running.
    """
    with closing(sqlite3.connect(_DATABASE)) as db, db:
        db.execute("DELETE FROM cues WHERE type = 2")
        db.execute("UPDATE library SET cuepoint = -1")


def _schema_version():
    try:
        uri = _DATABASE.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            row = db.execute(
                "SELECT value FROM settings WHERE name = 'mixxx.schema.version'"
            ).fetchone()
    except sqlite3.Error:
        return None
    return row and row[0]


# -- running ----------------------------------------------------------------------


def _launch(exe):
    return subprocess.Popen([exe, "--settings-path", str(PROFILE)])


def _request_close(pid, force=False):
    # Without /F, this asks the windows to close, so that Mixxx exits normally.
    command = ["taskkill", "/PID", str(pid)]
    subprocess.run(command + ["/F"] if force else command, capture_output=True)


def _poll(predicate, timeout):
    """Whether predicate becomes true within the timeout."""
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.5)
    return True


def _wait_until(predicate, timeout, what, process, advice):
    deadline = time.monotonic() + timeout
    while not predicate():
        if process.poll() is not None:
            raise SetupError(f"Mixxx exited before it could {what}")
        if time.monotonic() >= deadline:
            raise SetupError(
                f"Mixxx did not {what}. Details are in {PROFILE / 'mixxx.log'}\n"
                f"{advice}"
            )
        time.sleep(0.5)


class _Probe(Connection):
    saw_loading = False

    def _receive(self, message):
        super()._receive(message)
        if self._loading:
            _Probe.saw_loading = True


def saw_loading():
    """Whether Mixxx replied that it was still loading while it was starting."""
    return _Probe.saw_loading


def _answers():
    # Short timeouts, so that a Mixxx that is stuck or has exited is noticed, and the
    # first reply comes soon after the mapping starts.
    timeouts = {"_ANSWER_TIMEOUT": 0.5, "_LOADING_TIMEOUT": 20.0}
    try:
        with mock.patch.multiple(connection, **timeouts):
            _Probe().close()
    except OSError:
        return False
    return True


def _library_is_ready():
    expected = {
        (MUSIC / name, title, TRACKS[title]) for title, name in file_names().items()
    }
    try:
        tracks = read_all_tracks(PROFILE)
    except sqlite3.Error:
        return False
    return expected == {
        (Path(t.location).resolve(), t.title, t.reported_duration) for t in tracks
    }
