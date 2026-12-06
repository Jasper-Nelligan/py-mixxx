import pytest

from py_mixxx._commands import deck as deck_module
from py_mixxx._commands.deck import Deck
from py_mixxx._protocol import RANGE_LSB_OFFSET, RANGE_STEPS

START = 100.0
GAP = deck_module._DOUBLE_TAP_GAP
COMMANDS = {
    getattr(Deck._commands, name).number: name
    for name in ("play", "load", "eject", "sync")
}


class FakeClock:
    def __init__(self):
        self.now = START

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeMixxx:
    """Stands in for the connection, and reacts to commands at once."""

    def __init__(self, clock):
        self.clock = clock
        self.ignored = set()
        self.sent = []  # (command, time)
        self.state = {}
        self.report(loaded=False)

    def report(self, loaded, playing=False, position=0.0):
        self.state[Deck._readings.is_loaded, 1] = loaded
        self.state[Deck._readings.is_playing, 1] = playing
        self.state[Deck._readings.duration, 1] = 100 if loaded else 0
        self.state[Deck._readings.length, 1] = 100.0 if loaded else 0.0
        self.state[Deck._readings.position, 1] = position

    def send(self, kind, channel, note, velocity):
        command = COMMANDS[note]
        if command == "play" and velocity < 64:
            command = "pause"
        self.sent.append((command, self.clock.now))
        if command in self.ignored:
            return
        if command == "load":
            self.report(loaded=True)
        elif command == "eject":
            # Ejecting an empty deck brings back the last track.
            self.report(loaded=not self.state[Deck._readings.is_loaded, 1])
        elif command in ("play", "pause"):
            self.state[Deck._readings.is_playing, 1] = command == "play"

    def wait(self, predicate, timeout, what):
        if not predicate():
            self.clock.now += timeout
            raise TimeoutError(f"timed out waiting for {what}")

    @property
    def commands(self):
        return [command for command, _ in self.sent]

    def times(self, wanted):
        return [time for command, time in self.sent if command == wanted]


@pytest.fixture
def mixxx(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(deck_module, "time", clock)
    return FakeMixxx(clock)


@pytest.fixture
def deck(mixxx):
    return Deck(mixxx, 1)


# -- loading ----------------------------------------------------------------------


@pytest.mark.parametrize("method", ["load", "load_selected"])
def test_load_returns_the_duration(deck, method):
    assert getattr(deck, method)() == 100


def test_empty_deck_is_not_ejected(mixxx, deck):
    deck.load()
    assert mixxx.commands == ["load"]


def test_playing_deck_is_stopped_and_ejected_first(mixxx, deck):
    mixxx.report(loaded=True, playing=True)
    deck.load()
    assert mixxx.commands == ["pause", "eject", "load"]


def test_commands_are_never_a_double_tap(mixxx, deck):
    mixxx.report(loaded=True)
    for _ in range(3):
        deck.load()
    for command in ("eject", "load"):
        # A previous script may have used the deck just before the start.
        times = [START, *mixxx.times(command)]
        gaps = [later - earlier for earlier, later in zip(times, times[1:])]
        assert len(gaps) == 3
        assert min(gaps) >= GAP - 0.001


def test_load_times_out(mixxx, deck):
    mixxx.ignored.add("load")
    with pytest.raises(TimeoutError, match="deck 1 to load"):
        deck.load(timeout=0.1)


def test_load_selected_gives_none_if_nothing_loads(mixxx, deck):
    mixxx.ignored.add("load")
    assert deck.load_selected(timeout=0.1) is None


@pytest.mark.parametrize(
    "ignored, what", [("pause", "deck 1 to stop"), ("eject", "deck 1 to be empty")]
)
def test_deck_that_cannot_be_emptied(mixxx, deck, ignored, what):
    mixxx.report(loaded=True, playing=True)
    mixxx.ignored.add(ignored)
    with pytest.raises(TimeoutError, match=what):
        deck.load_selected()
    assert "load" not in mixxx.commands


# -- waiting ----------------------------------------------------------------------


def test_waits_return_when_reached(mixxx, deck):
    mixxx.report(loaded=True, position=0.75)
    deck.wait_position(75, timeout=1)
    deck.wait_remaining(25, timeout=1)


def test_waits_time_out_when_not_reached(mixxx, deck):
    mixxx.report(loaded=True, position=0.75)
    with pytest.raises(TimeoutError, match="to reach 76 s"):
        deck.wait_position(76, timeout=1)
    with pytest.raises(TimeoutError, match="to have 24 s left"):
        deck.wait_remaining(24, timeout=1)


def test_waits_time_out_while_empty(deck):
    with pytest.raises(TimeoutError):
        deck.wait_position(0, timeout=1)
    with pytest.raises(TimeoutError):
        deck.wait_remaining(1000, timeout=1)


# -- crossfader side --------------------------------------------------------------


class Recorder:
    def __init__(self):
        self.sent = []
        self.state = {}

    def send(self, kind, **fields):
        self.sent.append((kind, fields))


@pytest.mark.parametrize(
    "side, value", [("left", 0), ("center", 1), ("centre", 1), ("right", 2)]
)
def test_set_orientation(side, value):
    connection = Recorder()
    Deck(connection, 3).set_orientation(side)
    (kind, fields), = connection.sent
    command = {c.number: c for c in Deck._commands}[fields["note"]]
    assert kind == "note_on"
    assert fields["channel"] == 3
    assert (command.key, command.value) == ("orientation", value)


@pytest.mark.parametrize("side", ["middle", "Left", 0, None])
def test_set_orientation_rejects_unknown_sides(side):
    connection = Recorder()
    with pytest.raises(ValueError, match="side must be"):
        Deck(connection, 1).set_orientation(side)
    assert connection.sent == []


@pytest.mark.parametrize(
    "value, side", [(None, None), (0, "left"), (1, "center"), (2, "right"), (3, None)]
)
def test_orientation(value, side):
    connection = Recorder()
    if value is not None:
        connection.state[Deck._readings.orientation, 2] = value
    assert Deck(connection, 2).orientation == side


# -- seeking ----------------------------------------------------------------------


def test_seek_sends_the_fraction_of_the_track():
    connection = Recorder()
    connection.state[Deck._readings.length, 2] = 200.0
    Deck(connection, 2).seek(50)
    number = Deck._commands.position.number
    step = RANGE_STEPS // 4
    assert connection.sent == [
        ("control_change", {"channel": 2, "control": number, "value": step >> 7}),
        (
            "control_change",
            {
                "channel": 2,
                "control": number + RANGE_LSB_OFFSET,
                "value": step & 0x7F,
            },
        ),
    ]


@pytest.mark.parametrize("seconds", [0, 200])
def test_seek_reaches_both_ends(seconds):
    connection = Recorder()
    connection.state[Deck._readings.length, 1] = 200.0
    Deck(connection, 1).seek(seconds)
    assert len(connection.sent) == 2


@pytest.mark.parametrize("seconds", [-0.1, 200.1])
def test_seek_rejects_positions_outside_the_track(seconds):
    connection = Recorder()
    connection.state[Deck._readings.length, 1] = 200.0
    with pytest.raises(ValueError, match="seconds must be from 0"):
        Deck(connection, 1).seek(seconds)
    assert connection.sent == []


@pytest.mark.parametrize("length", [None, 0.0])
def test_seek_needs_a_track(length):
    connection = Recorder()
    if length is not None:
        connection.state[Deck._readings.length, 1] = length
    with pytest.raises(RuntimeError, match="no track"):
        Deck(connection, 1).seek(0)
    assert connection.sent == []
