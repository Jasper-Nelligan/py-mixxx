import pytest

from py_mixxx._commands import Mixer
from py_mixxx._protocol import COMMAND_CHANNEL, RANGE_LSB_OFFSET, RANGE_STEPS


class FakeConnection:
    def __init__(self):
        self.sent = []
        self.state = {}

    def send(self, kind, **fields):
        self.sent.append((kind, fields))


@pytest.fixture
def connection():
    return FakeConnection()


@pytest.fixture
def mixer(connection):
    return Mixer(connection)


def steps_sent(connection):
    """The step number in the high- and low-bits CCs sent."""
    (_, high), (_, low) = connection.sent
    assert high["channel"] == low["channel"] == COMMAND_CHANNEL
    assert low["control"] == high["control"] + RANGE_LSB_OFFSET
    return (high["value"] << 7) | low["value"]


@pytest.mark.parametrize(
    "position, step",
    [(-1.0, 0), (-0.5, RANGE_STEPS // 4), (0.0, RANGE_STEPS // 2), (1.0, RANGE_STEPS)],
)
def test_set_crossfader(mixer, connection, position, step):
    mixer.set_crossfader(position)
    assert steps_sent(connection) == step


@pytest.mark.parametrize("position", [-1.01, 1.5])
def test_crossfader_out_of_range(mixer, connection, position):
    with pytest.raises(ValueError, match="crossfader must be from -1.0 to 1.0"):
        mixer.set_crossfader(position)
    assert connection.sent == []


def test_crossfader_reading(mixer, connection):
    assert mixer.crossfader is None
    connection.state[Mixer._readings.crossfader, None] = 0.25
    assert mixer.crossfader == 0.25
