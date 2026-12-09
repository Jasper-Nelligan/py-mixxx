import pytest

from py_mixxx._commands import Recording
from py_mixxx._generate_mapping import command_tables
from py_mixxx._protocol import COMMAND_CHANNEL

STATUS = Recording._readings.status


class FakeConnection:
    """Mixxx's recording status, which a toggle moves on to next_status."""

    def __init__(self, next_status=None):
        self.sent = []
        self.state = {}
        self.next_status = next_status
        self.waits = []

    def send(self, kind, **fields):
        self.sent.append((kind, fields))
        if self.next_status is not None:
            self.state[STATUS, None] = self.next_status

    def wait(self, predicate, timeout, what):
        self.waits.append(what)
        if not predicate():
            raise TimeoutError(f"timed out waiting for {what}")


def recording(status, next_status=None):
    connection = FakeConnection(next_status)
    if status is not None:
        connection.state[STATUS, None] = status
    return Recording(connection), connection


def toggles_sent(connection):
    notes, _, _ = command_tables()
    toggles = 0
    for kind, fields in connection.sent:
        command = notes[fields["channel"], fields["note"]]
        assert kind == "note_on"
        assert fields["channel"] == COMMAND_CHANNEL
        assert (command["group"], command["key"], command["kind"]) == (
            "[Recording]",
            "toggle_recording",
            "trigger",
        )
        toggles += 1
    return toggles


@pytest.mark.parametrize(
    "value, status, is_active",
    [
        (None, None, None),
        (0, "off", False),
        (1, "starting", True),
        (2, "recording", True),
    ],
)
def test_recording_status(value, status, is_active):
    group, _ = recording(value)
    assert group.status == status
    assert group.is_active is is_active


def test_unknown_status_value():
    group, _ = recording(3)
    assert group.status is None


@pytest.mark.parametrize("before, after", [(0, 1), (0, 2), (None, 1)])
def test_start_recording(before, after):
    group, connection = recording(before, next_status=after)
    group.start()
    assert toggles_sent(connection) == 1
    assert connection.waits == ["Mixxx to start recording"]


@pytest.mark.parametrize("status", [1, 2])
def test_start_recording_while_recording_does_nothing(status):
    group, connection = recording(status)
    group.start()
    assert connection.sent == []
    assert connection.waits == []


def test_start_recording_times_out():
    group, connection = recording(0, next_status=0)
    with pytest.raises(TimeoutError, match="Mixxx to start recording"):
        group.start()
    assert toggles_sent(connection) == 1


@pytest.mark.parametrize("before", [1, 2])
def test_stop_recording(before):
    group, connection = recording(before, next_status=0)
    group.stop()
    assert toggles_sent(connection) == 1
    assert connection.waits == ["Mixxx to stop recording"]


@pytest.mark.parametrize("status", [None, 0])
def test_stop_recording_while_not_recording_does_nothing(status):
    group, connection = recording(status)
    group.stop()
    assert connection.sent == []
    assert connection.waits == []


def test_stop_recording_times_out():
    group, _ = recording(2, next_status=2)
    with pytest.raises(TimeoutError, match="Mixxx to stop recording"):
        group.stop()
