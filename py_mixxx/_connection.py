"""Send MIDI commands to Mixxx and track the state it reports back."""

import sys
import threading
import time

import mido

from ._commands import ALL_GROUPS
from ._controls import Reading
from ._errors import MixxxNotReadyError
from ._midi_input import MidiInput
from ._protocol import (
    COMMAND_CHANNEL,
    FEEDBACK_CHANNEL,
    LOADING_NOTE,
    RANGE_STEPS,
    RESEND_NOTE,
    RESENT_NOTE,
    feedback_channel,
)

PORT_NAME = "py-mixxx"

_ANSWER_TIMEOUT = 3.0
_LOADING_TIMEOUT = 300.0


def _find_port(names, wanted):
    for name in names:
        # Windows appends an index to port names, e.g. "py-mixxx 1"
        if name == wanted or name.rsplit(" ", 1)[0] == wanted:
            return name
    raise ConnectionError(
        f"MIDI port {wanted!r} not found (available: {names}). Is loopMIDI running?"
    )


def _build_reading_lookups():
    by_note = {}  # (channel, note) -> (reading, deck)
    # (channel, low-bits CC) -> (reading, deck, the higher-bits CCs, highest first)
    values = {}
    for group in ALL_GROUPS:
        for reading in group._controls(Reading):
            for deck, _ in group._instances():
                channel = feedback_channel(deck)
                if reading.kind in ("switch", "small_integer"):
                    by_note[channel, reading.number] = (reading, deck)
                    continue
                higher = (reading.number,)
                if reading.mid is not None:
                    higher += (reading.mid,)
                values[channel, reading.lsb] = (reading, deck, higher)
    return by_note, values


_READING_BY_NOTE, _VALUE_BY_LSB_CC = _build_reading_lookups()
_FEEDBACK_CHANNELS = {channel for channel, _ in (*_READING_BY_NOTE, *_VALUE_BY_LSB_CC)}
_FEEDBACK_CHANNELS.add(FEEDBACK_CHANNEL)  # for RESENT_NOTE and LOADING_NOTE


class Connection:
    """The MIDI ports, and the state that Mixxx has reported over them."""

    def __init__(self):
        self.changed = threading.Condition()  # notified when state is updated
        self.state = {}  # (reading, deck) -> value
        self._msb = {}  # (channel, high-bits CC) -> value
        self._resent = False  # whether Mixxx has sent all of its state
        self._loading = False  # whether Mixxx has said that it is still loading
        self._send_lock = threading.Lock()
        self._out = mido.open_output(_find_port(mido.get_output_names(), PORT_NAME))
        try:
            self._in = MidiInput(
                _find_port(mido.get_input_names(), PORT_NAME), self._receive
            )
        except Exception:
            self._out.close()
            raise
        try:
            self._request_state()
        except BaseException:
            self.close()
            raise

    def _request_state(self):
        self.send("note_on", channel=COMMAND_CHANNEL, note=RESEND_NOTE, velocity=127)
        self._wait_to_connect(
            lambda: self._resent or self._loading,
            _ANSWER_TIMEOUT,
            "Mixxx did not answer. Check that it is running with the current "
            "py-mixxx mapping enabled, or restart it.",
        )
        if self._resent:
            return
        print(
            "py-mixxx: Waiting for Mixxx to finish loading...",
            file=sys.stderr,
            flush=True,
        )
        self._wait_to_connect(
            lambda: self._resent,
            _LOADING_TIMEOUT,
            "Mixxx did not finish loading. Check whether it is showing a message, or "
            "restart it.",
        )

    def sync(self):
        """Wait until the state includes every command sent before this call."""
        with self.changed:
            self._resent = False
        # Mixxx handles messages in order, and sends all of its state first.
        self.send("note_on", channel=COMMAND_CHANNEL, note=RESEND_NOTE, velocity=127)
        self.wait(lambda: self._resent, _ANSWER_TIMEOUT, "Mixxx to answer")

    def _wait_to_connect(self, predicate, timeout, message):
        try:
            self.wait(predicate, timeout, "Mixxx")
        except TimeoutError:
            raise MixxxNotReadyError(message) from None

    def close(self):
        self._in.close()
        self._out.close()

    def send(self, kind, **fields):
        # Background fades send from their own threads
        with self._send_lock:
            self._out.send(mido.Message(kind, **fields))

    def wait(self, predicate, timeout, what):
        deadline = None if timeout is None else time.monotonic() + timeout
        with self.changed:
            while not predicate():
                if deadline is not None and time.monotonic() >= deadline:
                    raise TimeoutError(f"timed out waiting for {what}")
                # short slices keep Ctrl+C responsive on Windows
                self.changed.wait(0.1)

    def _receive(self, message):
        # The loopback port echoes our own commands; only take feedback.
        channel = getattr(message, "channel", None)
        if channel not in _FEEDBACK_CHANNELS:
            return
        with self.changed:
            if message.type == "note_on":
                if (channel, message.note) == (FEEDBACK_CHANNEL, RESENT_NOTE):
                    self._resent = True
                if (channel, message.note) == (FEEDBACK_CHANNEL, LOADING_NOTE):
                    self._loading = True
                key = _READING_BY_NOTE.get((channel, message.note))
                if key is not None:
                    self.state[key] = self._note_value(key[0], message.velocity)
            elif message.type == "control_change":
                self._receive_cc(channel, message.control, message.value)
            self.changed.notify_all()

    @staticmethod
    def _note_value(reading, velocity):
        if reading.kind == "small_integer":
            return velocity - 1
        return velocity >= 64

    def _receive_cc(self, channel, control, value):
        if (channel, control) not in _VALUE_BY_LSB_CC:
            self._msb[channel, control] = value  # high 7 bits: wait for the low ones
            return
        reading, deck, higher_controls = _VALUE_BY_LSB_CC[channel, control]
        combined = 0
        for higher_control in higher_controls:
            bits = self._msb.get((channel, higher_control))
            if bits is None:
                return
            combined = (combined << 7) | bits
        combined = (combined << 7) | value
        if reading.kind == "track_length":
            combined /= 10
        elif reading.kind == "track_time":
            combined = None if combined == 0 else (combined - 1) / 100
        elif reading.kind == "hundredths":
            combined /= 100
        elif reading.kind == "ratio":
            combined /= 100000
        elif reading.kind == "fraction":
            combined /= 16383
        elif reading.kind in ("range", "fader"):
            span = reading.maximum - reading.minimum
            step = min(combined, RANGE_STEPS)
            combined = reading.minimum + span * step / RANGE_STEPS
        self.state[reading, deck] = combined
