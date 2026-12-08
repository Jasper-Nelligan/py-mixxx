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


# -- main volume ------------------------------------------------------------------


@pytest.mark.parametrize(
    "volume, step", [(0.0, 0), (1.0, RANGE_STEPS // 5), (5.0, RANGE_STEPS)]
)
def test_set_main_volume(mixer, connection, volume, step):
    mixer.set_main_volume(volume)
    assert steps_sent(connection) == step
    assert connection.sent[0][1]["control"] == Mixer._commands.main_volume.number


@pytest.mark.parametrize("volume", [-0.1, 5.1])
def test_main_volume_out_of_range(mixer, connection, volume):
    with pytest.raises(ValueError, match="main_volume must be from 0.0 to 5.0"):
        mixer.set_main_volume(volume)
    assert connection.sent == []


def test_main_volume_sets_the_master_gain():
    assert Mixer._commands.main_volume.key == "gain"
    assert Mixer._commands.main_volume.group is None  # the Mixer's [Master]


def test_main_meters_are_read_from_main():
    assert Mixer._readings.main_level.group == "[Main]"
    assert Mixer._readings.is_main_clipping.group == "[Main]"


@pytest.mark.parametrize(
    "prop, value",
    [("main_volume", 1.5), ("main_level", 0.25), ("is_main_clipping", True)],
)
def test_main_volume_readings(mixer, connection, prop, value):
    assert getattr(mixer, prop) is None
    connection.state[getattr(Mixer._readings, prop), None] = value
    assert getattr(mixer, prop) == value
