import pytest

from py_mixxx._controls import CommandSet, ControlGroup, Reading, ReadingSet, Switch


class Example(ControlGroup):
    _name = "[Example]"

    _commands = CommandSet(switch=Switch("switch", note=1))
    _readings = ReadingSet(reading=Reading("reading", "switch", note=6))


class PerDeck(ControlGroup):
    _name = "[Channel{deck}]"

    _commands = CommandSet(switch=Switch("switch", note=1))


class FakeConnection:
    def __init__(self):
        self.sent = []

    def send(self, kind, **fields):
        self.sent.append((kind, fields))


@pytest.fixture
def connection():
    return FakeConnection()


@pytest.fixture
def example(connection):
    return Example(connection)


def note_message(number, velocity, channel=0):
    return "note_on", {"channel": channel, "note": number, "velocity": velocity}


def test_switch(example, connection):
    example._commands.switch.on()
    example._commands.switch.off()
    example._commands.switch.set(True)
    example._commands.switch.set(False)
    assert connection.sent == [note_message(1, v) for v in (127, 1, 127, 1)]


def test_each_deck_has_its_own_channel(connection):
    PerDeck(connection, 3)._commands.switch.on()
    assert connection.sent == [note_message(1, 127, channel=3)]


def test_controls_cannot_be_assigned_to(example):
    with pytest.raises(AttributeError, match="Example.reading cannot be assigned to"):
        example._readings.reading = True


@pytest.mark.parametrize(
    "limits",
    [{}, {"minimum": 0}, {"maximum": 1}, {"minimum": 1, "maximum": 1}],
)
def test_range_reading_needs_minimum_below_maximum(limits):
    with pytest.raises(ValueError, match="needs minimum < maximum"):
        Reading("r", "range", cc=1, lsb=2, **limits)


@pytest.mark.parametrize("kind", ["track_length", "track_time", "hundredths"])
@pytest.mark.parametrize(
    "numbers", [{"cc": 1, "lsb": 3}, {"cc": 1, "mid": 2}, {"mid": 2, "lsb": 3}]
)
def test_track_length_and_time_readings_need_three_ccs(kind, numbers):
    with pytest.raises(ValueError, match="needs cc, mid and lsb"):
        Reading("r", kind, **numbers)


@pytest.mark.parametrize("kind", ["integer", "fraction", "range"])
def test_only_track_length_readings_take_mid(kind):
    with pytest.raises(ValueError, match="needs cc and lsb only"):
        Reading("r", kind, cc=1, mid=2, lsb=3, minimum=0, maximum=1)


@pytest.mark.parametrize("kind", ["integer", "fraction"])
def test_only_range_readings_take_limits(kind):
    with pytest.raises(ValueError, match="only kind 'range'"):
        Reading("r", kind, cc=1, lsb=2, minimum=0, maximum=1)


@pytest.mark.parametrize("kind", ["switch", "small_integer"])
@pytest.mark.parametrize(
    "numbers", [{}, {"note": 1, "cc": 2}, {"note": 1, "lsb": 2}, {"note": 1, "mid": 2}]
)
def test_note_readings_need_a_note_only(kind, numbers):
    with pytest.raises(ValueError, match="needs note only"):
        Reading("r", kind, **numbers)


def test_small_integer_reading_uses_its_note():
    assert Reading("r", "small_integer", note=5).number == 5
