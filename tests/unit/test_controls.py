import pytest

from py_mixxx._controls import (
    CommandSet,
    ControlGroup,
    Fader,
    Hundredths,
    Reading,
    ReadingSet,
    Switch,
)
from py_mixxx._protocol import MAX_21_BITS


class Example(ControlGroup):
    _name = "[Example]"

    _commands = CommandSet(
        switch=Switch("switch", note=1),
        number=Hundredths("number", cc=2, mid=3, lsb=4),
    )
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


def cc_message(number, value):
    return "control_change", {"channel": 0, "control": number, "value": value}


def test_hundredths_sends_high_bits_first(example, connection):
    example._commands.number.set(128.55)
    units = 12855
    assert connection.sent == [
        cc_message(2, units >> 14),
        cc_message(3, (units >> 7) & 0x7F),
        cc_message(4, units & 0x7F),
    ]


@pytest.mark.parametrize("value", [0, MAX_21_BITS / 100])
def test_hundredths_reaches_both_ends(example, connection, value):
    example._commands.number.set(value)
    assert [fields["value"] for _, fields in connection.sent] == (
        [0, 0, 0] if value == 0 else [0x7F, 0x7F, 0x7F]
    )


@pytest.mark.parametrize("value", [-0.01, MAX_21_BITS / 100 + 0.01])
def test_hundredths_rejects_values_it_cannot_send(example, connection, value):
    with pytest.raises(ValueError, match="Example.number must be from 0"):
        example._commands.number.set(value)
    assert connection.sent == []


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


@pytest.mark.parametrize(
    "kind", ["track_length", "track_time", "hundredths", "ratio"]
)
@pytest.mark.parametrize(
    "numbers", [{"cc": 1, "lsb": 3}, {"cc": 1, "mid": 2}, {"mid": 2, "lsb": 3}]
)
def test_track_length_and_time_readings_need_three_ccs(kind, numbers):
    with pytest.raises(ValueError, match="needs cc, mid and lsb"):
        Reading("r", kind, **numbers)


@pytest.mark.parametrize("kind", ["integer", "fraction", "range", "fader"])
def test_only_track_length_readings_take_mid(kind):
    with pytest.raises(ValueError, match="needs cc and lsb only"):
        Reading("r", kind, cc=1, mid=2, lsb=3, minimum=0, maximum=1)


@pytest.mark.parametrize("kind", ["integer", "fraction", "fader"])
def test_only_range_readings_take_limits(kind):
    with pytest.raises(ValueError, match="only kind 'range'"):
        Reading("r", kind, cc=1, lsb=2, minimum=0, maximum=1)


def test_faders_go_from_0_to_1():
    reading = Reading("r", "fader", cc=1, lsb=2)
    command = Fader("f", cc=1)
    assert (reading.minimum, reading.maximum) == (0.0, 1.0)
    assert (command.minimum, command.maximum) == (0.0, 1.0)


@pytest.mark.parametrize("kind", ["switch", "small_integer"])
@pytest.mark.parametrize(
    "numbers", [{}, {"note": 1, "cc": 2}, {"note": 1, "lsb": 2}, {"note": 1, "mid": 2}]
)
def test_note_readings_need_a_note_only(kind, numbers):
    with pytest.raises(ValueError, match="needs note only"):
        Reading("r", kind, **numbers)


def test_small_integer_reading_uses_its_note():
    assert Reading("r", "small_integer", note=5).number == 5
