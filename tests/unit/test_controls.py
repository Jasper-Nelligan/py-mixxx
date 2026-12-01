import pytest

from py_mixxx.controls import Group, Reading, Switch


class Example(Group):
    _name = "[Example]"

    switch = Switch("switch", note=1)
    reading = Reading("reading", "switch", note=6)


class PerDeck(Group):
    _name = "[Channel{deck}]"

    switch = Switch("switch", note=1)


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
    example.switch.on()
    example.switch.off()
    example.switch.set(True)
    example.switch.set(False)
    assert connection.sent == [note_message(1, v) for v in (127, 1, 127, 1)]


def test_each_deck_has_its_own_channel(connection):
    PerDeck(connection, 3).switch.on()
    assert connection.sent == [note_message(1, 127, channel=3)]


def test_controls_cannot_be_assigned_to(example):
    with pytest.raises(AttributeError, match="Example.reading cannot be assigned to"):
        example.reading = True
