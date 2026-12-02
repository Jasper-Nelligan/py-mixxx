"""
Receive MIDI messages without an rtmidi callback.
Prevents freezes on closing if a deck in Mixxx is still playing.
"""

import sys
import threading
import time
import traceback

import mido
import rtmidi

from ._console import redText

_QUEUE_SIZE = 16384  # messages kept while Python is busy
_POLL_INTERVAL = 0.001


class MidiInput:
    """A MIDI input port that passes its messages to a function, on another thread.

    mido's own input isn't used, because it gives rtmidi a Python callback. Closing the
    port, or exiting, while messages are arriving can then hang, as rtmidi waits for a
    callback that is itself waiting for the GIL. Removing the callback first can crash.
    """

    def __init__(self, name, receive):
        self.name = name
        self.closed = False
        self._receive = receive
        self._stopping = threading.Event()
        try:
            self._port = rtmidi.MidiIn(queue_size_limit=_QUEUE_SIZE)
            names = self._port.get_ports()
            if name not in names:
                raise ConnectionError(f"MIDI port {name!r} is no longer available")
            self._port.open_port(names.index(name))
        except (rtmidi.RtMidiError, RuntimeError) as error:
            raise OSError(f"Could not open MIDI port {name!r}: {error}") from error
        # A daemon, so that a script that doesn't close the port can still exit.
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stopping.is_set():
            event = self._port.get_message()
            if event is None:
                time.sleep(_POLL_INTERVAL)
                continue
            try:
                message = mido.Message.from_bytes(event[0])
            except ValueError:
                continue  # not a valid message
            try:
                self._receive(message)
            except Exception:
                # Otherwise the thread would end, and everything would time out.
                _report_error()

    def close(self):
        if self.closed:
            return
        self._stopping.set()
        self._thread.join()
        self._port.close_port()
        self._port.delete()
        self.closed = True


def _report_error():
    if sys.stderr is None:
        return
    text = f"py-mixxx: Could not handle a MIDI message:\n{traceback.format_exc()}"
    print(redText(text.rstrip("\n")), file=sys.stderr, flush=True)
