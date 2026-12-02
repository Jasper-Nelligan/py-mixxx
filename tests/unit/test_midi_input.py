import threading

import pytest

from py_mixxx import _midi_input as midi_input
from py_mixxx._midi_input import MidiInput

NOTE_ON = [0x98, 0x10, 0x7F]
NOTE_ON_2 = [0x98, 0x11, 0x7F]


class FakeMidiIn:
    """Stands in for rtmidi's port. It has no set_callback(), as that can hang."""

    def __init__(self):
        self.names = ["other 0", "py-mixxx 1"]
        self.messages = []
        self.opened = None
        self.closed = False
        self.error = None

    def get_ports(self):
        return self.names

    def open_port(self, index):
        if self.error:
            raise self.error
        self.opened = index

    def get_message(self):
        return (self.messages.pop(0), 0.0) if self.messages else None

    def close_port(self):
        self.closed = True

    def delete(self):
        pass


@pytest.fixture
def port(monkeypatch):
    fake = FakeMidiIn()
    monkeypatch.setattr(midi_input.rtmidi, "MidiIn", lambda **options: fake)
    return fake


def receive_until_last(port, *messages, handle=lambda message: None):
    """Receive the messages, and return the ones that were passed on.

    The last one must be valid, as it shows that the others have been received.
    """
    port.messages = list(messages)
    received, done = [], threading.Event()

    def receive(message):
        received.append(message.bytes())
        if message.bytes() == messages[-1]:
            done.set()
        handle(message)

    midi = MidiInput("py-mixxx 1", receive)
    try:
        assert done.wait(5), "the last message never arrived"
    finally:
        midi.close()
    return received


def test_opens_the_port_with_that_name(port):
    MidiInput("py-mixxx 1", lambda message: None).close()
    assert port.opened == 1


def test_receives_messages_in_order(port):
    assert receive_until_last(port, NOTE_ON, NOTE_ON_2) == [NOTE_ON, NOTE_ON_2]


def test_invalid_messages_are_skipped(port):
    assert receive_until_last(port, [0x98], NOTE_ON) == [NOTE_ON]


def test_error_is_reported_and_later_messages_still_arrive(port, capsys):
    def handle(message):
        if message.note == NOTE_ON[1]:
            raise KeyError("bad reading")

    received = receive_until_last(port, NOTE_ON, NOTE_ON_2, handle=handle)

    assert received == [NOTE_ON, NOTE_ON_2]
    output = capsys.readouterr().err
    assert "Could not handle a MIDI message" in output
    assert "bad reading" in output


def test_missing_port(port):
    with pytest.raises(ConnectionError, match="no longer available"):
        MidiInput("missing", lambda message: None)


@pytest.mark.parametrize(
    "error", [midi_input.rtmidi.SystemError("in use"), RuntimeError("in use")]
)
def test_port_that_cannot_be_opened(port, error):
    port.error = error
    with pytest.raises(OSError, match="Could not open MIDI port .*in use"):
        MidiInput("py-mixxx 1", lambda message: None)


def test_close_stops_the_thread_and_closes_the_port(port):
    midi = MidiInput("py-mixxx 1", lambda message: None)
    midi.close()
    midi.close()  # does nothing
    assert midi.closed
    assert port.closed
    assert not midi._thread.is_alive()
