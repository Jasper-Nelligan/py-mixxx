import pytest

from py_mixxx._commands.deck import Deck, effects, eq, loading, volume
from py_mixxx._controls import Hundredths, Range
from py_mixxx._protocol import RANGE_LSB_OFFSET, RANGE_STEPS

START = 100.0
GAP = loading._DOUBLE_TAP_GAP
COMMANDS = {
    getattr(Deck._commands, name).number: name
    for name in ("play", "load", "eject", "sync_lock")
}
# CC commands are left out, as their numbers can match notes.
NOTE_COMMANDS = {
    c.number: c for c in Deck._commands if not isinstance(c, (Range, Hundredths))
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
    monkeypatch.setattr(loading, "time", clock)
    return FakeMixxx(clock)


@pytest.fixture
def deck(mixxx):
    return Deck(mixxx, 1)


# -- loading ----------------------------------------------------------------------


def test_load_selected_returns_the_duration(deck):
    assert deck._load_selected() == 100


def test_load_loads_through_the_loader_and_returns_the_duration(mixxx):
    class FakeLoader:
        def load_file_name(self, deck, file_name):
            self.loaded = file_name
            deck._load_selected()

    loader = FakeLoader()
    deck = Deck(mixxx, 1, track_loader=loader)
    assert deck.load("song.mp3") == 100
    assert loader.loaded == "song.mp3"


def test_empty_deck_is_not_ejected(mixxx, deck):
    deck._load_selected()
    assert mixxx.commands == ["load"]


def test_playing_deck_is_stopped_and_ejected_first(mixxx, deck):
    mixxx.report(loaded=True, playing=True)
    deck._load_selected()
    assert mixxx.commands == ["pause", "eject", "load"]


def test_commands_are_never_a_double_tap(mixxx, deck):
    mixxx.report(loaded=True)
    for _ in range(3):
        deck._load_selected()
    for command in ("eject", "load"):
        # A previous script may have used the deck just before the start.
        times = [START, *mixxx.times(command)]
        gaps = [later - earlier for earlier, later in zip(times, times[1:])]
        assert len(gaps) == 3
        assert min(gaps) >= GAP - 0.001


def test_load_selected_gives_none_if_nothing_loads(mixxx, deck):
    mixxx.ignored.add("load")
    assert deck._load_selected(timeout=0.1) is None


@pytest.mark.parametrize(
    "ignored, what", [("pause", "deck 1 to stop"), ("eject", "deck 1 to be empty")]
)
def test_deck_that_cannot_be_emptied(mixxx, deck, ignored, what):
    mixxx.report(loaded=True, playing=True)
    mixxx.ignored.add(ignored)
    with pytest.raises(TimeoutError, match=what):
        deck._load_selected()
    assert "load" not in mixxx.commands


# -- waiting ----------------------------------------------------------------------


def test_waits_return_when_reached(mixxx, deck):
    mixxx.report(loaded=True, position=0.75)
    deck.wait_until(75, timeout=1)
    deck.wait_until_time_left(25, timeout=1)


def test_waits_time_out_when_not_reached(mixxx, deck):
    mixxx.report(loaded=True, position=0.75)
    with pytest.raises(TimeoutError, match="to reach 76 s"):
        deck.wait_until(76, timeout=1)
    with pytest.raises(TimeoutError, match="to have 24 s left"):
        deck.wait_until_time_left(24, timeout=1)


def test_waits_time_out_while_empty(deck):
    with pytest.raises(TimeoutError):
        deck.wait_until(0, timeout=1)
    with pytest.raises(TimeoutError):
        deck.wait_until_time_left(1000, timeout=1)


# -- crossfader side --------------------------------------------------------------


class Recorder:
    def __init__(self):
        self.sent = []
        self.state = {}

    def send(self, kind, **fields):
        self.sent.append((kind, fields))

    def sync(self):
        pass

    def wait(self, predicate, timeout, what):
        if not predicate():
            raise TimeoutError(f"timed out waiting for {what}")


@pytest.mark.parametrize(
    "side, value", [("left", 0), ("center", 1), ("centre", 1), ("right", 2)]
)
def test_set_orientation(side, value):
    connection = Recorder()
    Deck(connection, 3).set_orientation(side)
    (kind, fields), = connection.sent
    command = NOTE_COMMANDS[fields["note"]]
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


# -- quantize ---------------------------------------------------------------------


@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_quantize(args, velocity):
    connection = Recorder()
    Deck(connection, 2).quantize(*args)
    (kind, fields), = connection.sent
    command = NOTE_COMMANDS[fields["note"]]
    assert kind == "note_on"
    assert fields["channel"] == 2
    assert fields["velocity"] == velocity
    assert (command.key, command.kind) == ("quantize", "switch")


@pytest.mark.parametrize("value", [None, True, False])
def test_is_quantized(value):
    connection = Recorder()
    if value is not None:
        connection.state[Deck._readings.is_quantized, 1] = value
    assert Deck(connection, 1).is_quantized is value


# -- key lock ---------------------------------------------------------------------


@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_key_lock(args, velocity):
    connection = Recorder()
    Deck(connection, 2).key_lock(*args)
    (kind, fields), = connection.sent
    command = NOTE_COMMANDS[fields["note"]]
    assert kind == "note_on"
    assert fields["channel"] == 2
    assert fields["velocity"] == velocity
    assert (command.key, command.kind) == ("keylock", "switch")


@pytest.mark.parametrize("value", [None, True, False])
def test_is_key_locked(value):
    connection = Recorder()
    if value is not None:
        connection.state[Deck._readings.is_key_locked, 1] = value
    assert Deck(connection, 1).is_key_locked is value


# -- sync -------------------------------------------------------------------------


def sent_command(connection):
    (kind, fields), = connection.sent
    assert kind == "note_on"
    assert fields["channel"] == 2
    command = NOTE_COMMANDS[fields["note"]]
    return command, fields["velocity"]


def test_beat_sync():
    connection = Recorder()
    Deck(connection, 2).beat_sync()
    command, velocity = sent_command(connection)
    assert (command.key, command.kind, velocity) == ("beatsync", "trigger", 127)


@pytest.mark.parametrize(
    "method, key", [("sync_leader", "sync_leader"), ("sync_lock", "sync_enabled")]
)
@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_sync_switches(method, key, args, velocity):
    connection = Recorder()
    getattr(Deck(connection, 2), method)(*args)
    command, sent_velocity = sent_command(connection)
    assert (command.key, command.kind, sent_velocity) == (key, "switch", velocity)


@pytest.mark.parametrize("prop", ["is_sync_leader", "is_sync_locked"])
@pytest.mark.parametrize("value", [None, True, False])
def test_sync_states(prop, value):
    connection = Recorder()
    if value is not None:
        connection.state[getattr(Deck._readings, prop), 1] = value
    assert getattr(Deck(connection, 1), prop) is value


# -- tempo ------------------------------------------------------------------------


def sent_ccs(connection):
    assert all(kind == "control_change" for kind, _ in connection.sent)
    assert all(fields["channel"] == 2 for _, fields in connection.sent)
    return [(fields["control"], fields["value"]) for _, fields in connection.sent]


def hundredths_ccs(command, units):
    return [
        (command.number, units >> 14),
        (command.mid, (units >> 7) & 0x7F),
        (command.lsb, units & 0x7F),
    ]


def deck_with_bpm(connection, file_bpm=120.0):
    connection.state[Deck._readings.is_loaded, 2] = True
    connection.state[Deck._readings.file_bpm, 2] = file_bpm
    return Deck(connection, 2)


@pytest.mark.parametrize(
    "position, step", [(-1.0, 0), (0, RANGE_STEPS // 2), (1.0, RANGE_STEPS)]
)
def test_set_tempo_slider(position, step):
    connection = Recorder()
    Deck(connection, 2).set_tempo_slider(position)
    number = Deck._commands.tempo_slider.number
    assert sent_ccs(connection) == [
        (number, step >> 7),
        (number + RANGE_LSB_OFFSET, step & 0x7F),
    ]


@pytest.mark.parametrize("position", [-1.01, 1.01])
def test_set_tempo_slider_rejects_positions_past_the_ends(position):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from -1.0 to 1.0"):
        Deck(connection, 2).set_tempo_slider(position)
    assert connection.sent == []


@pytest.mark.parametrize("fraction, units", [(0.01, 1), (0.08, 8), (4.0, 400)])
def test_set_tempo_range(fraction, units):
    connection = Recorder()
    Deck(connection, 2).set_tempo_range(fraction)
    assert sent_ccs(connection) == hundredths_ccs(Deck._commands.tempo_range, units)


@pytest.mark.parametrize("fraction", [0, 0.009, 4.01])
def test_set_tempo_range_rejects_fractions_mixxx_does_not_allow(fraction):
    connection = Recorder()
    with pytest.raises(ValueError, match="fraction must be from 0.01 to 4.0"):
        Deck(connection, 2).set_tempo_range(fraction)
    assert connection.sent == []


@pytest.mark.parametrize("bpm, units", [(128.55, 12855), (300, 30000)])
def test_set_bpm(bpm, units):
    connection = Recorder()
    deck_with_bpm(connection).set_bpm(bpm)
    assert sent_ccs(connection) == hundredths_ccs(Deck._commands.bpm, units)


@pytest.mark.parametrize("bpm", [0, -120])
def test_set_bpm_rejects_bpms_of_0_and_below(bpm):
    connection = Recorder()
    with pytest.raises(ValueError, match="bpm must be above 0"):
        deck_with_bpm(connection).set_bpm(bpm)
    assert connection.sent == []


@pytest.mark.parametrize("loaded, file_bpm", [(False, 120.0), (True, 0.0)])
def test_set_bpm_needs_a_track_with_a_bpm(loaded, file_bpm):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 2] = loaded
    connection.state[Deck._readings.file_bpm, 2] = file_bpm
    with pytest.raises(RuntimeError, match="no track with a BPM"):
        Deck(connection, 2).set_bpm(120)
    assert connection.sent == []


@pytest.mark.parametrize(
    "bpm, current, units",
    [
        (132, None, 10),  # 10% exactly, despite float error
        (132, 0.08, 10),
        (108, 0.08, 10),  # slower needs the same
        (121.2, None, 1),  # 1% exactly
        (121.3, 0.01, 2),
        (120, None, 1),  # Mixxx's smallest range
        (600, 0.08, 400),
    ],
)
def test_widen_tempo_range(bpm, current, units):
    connection = Recorder()
    deck = deck_with_bpm(connection)
    connection.state[Deck._readings.tempo_range, 2] = current
    assert deck.widen_tempo_range(bpm) == units / 100
    assert sent_ccs(connection) == hundredths_ccs(Deck._commands.tempo_range, units)


@pytest.mark.parametrize("bpm, current", [(132, 0.1), (126, 0.08), (120, 0.01)])
def test_widen_tempo_range_keeps_a_range_that_reaches(bpm, current):
    connection = Recorder()
    deck = deck_with_bpm(connection)
    connection.state[Deck._readings.tempo_range, 2] = current
    deck.widen_tempo_range(bpm)
    assert connection.sent == []


@pytest.mark.parametrize(
    "bpm, current, units",
    [
        (126, 0.08, 10),  # needs 0.05, but the minimum is larger
        (126, None, 10),
        (144, 0.08, 20),  # needs more than the minimum
    ],
)
def test_widen_tempo_range_with_a_minimum(bpm, current, units):
    connection = Recorder()
    deck = deck_with_bpm(connection)
    connection.state[Deck._readings.tempo_range, 2] = current
    assert deck.widen_tempo_range(bpm, minimum=0.1) == units / 100
    assert sent_ccs(connection) == hundredths_ccs(Deck._commands.tempo_range, units)


def test_widen_tempo_range_keeps_a_range_past_the_minimum():
    connection = Recorder()
    deck = deck_with_bpm(connection)
    connection.state[Deck._readings.tempo_range, 2] = 0.1
    assert deck.widen_tempo_range(126, minimum=0.1) == 0.1
    assert connection.sent == []


@pytest.mark.parametrize(
    "bpm, minimum, message",
    [
        (0, 0.01, "bpm must be above 0"),
        (601, 0.01, "past the most"),
        (120, 0.009, "minimum must be from 0.01 to 4.0"),
        (120, 4.01, "minimum must be from 0.01 to 4.0"),
    ],
)
def test_widen_tempo_range_rejects_bad_arguments(bpm, minimum, message):
    connection = Recorder()
    with pytest.raises(ValueError, match=message):
        deck_with_bpm(connection).widen_tempo_range(bpm, minimum=minimum)
    assert connection.sent == []


def test_widen_tempo_range_needs_a_track_with_a_bpm():
    connection = Recorder()
    with pytest.raises(RuntimeError, match="no track with a BPM"):
        Deck(connection, 2).widen_tempo_range(120)
    assert connection.sent == []


@pytest.mark.parametrize("prop", ["bpm", "file_bpm"])
@pytest.mark.parametrize(
    "loaded, bpm, expected",
    [
        (None, 128.0, None),
        (False, 128.0, None),
        (True, None, None),
        (True, 0.0, None),
        (True, 127.55, 127.55),
    ],
)
def test_bpms(prop, loaded, bpm, expected):
    connection = Recorder()
    if loaded is not None:
        connection.state[Deck._readings.is_loaded, 1] = loaded
    if bpm is not None:
        connection.state[getattr(Deck._readings, prop), 1] = bpm
    assert getattr(Deck(connection, 1), prop) == expected


@pytest.mark.parametrize(
    "loaded, file_bpm, expected",
    [(False, 120.0, None), (True, 0.0, None), (True, 120.0, 0.5)],
)
def test_beat_length(loaded, file_bpm, expected):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = loaded
    connection.state[Deck._readings.file_bpm, 1] = file_bpm
    assert Deck(connection, 1).beat_length == expected


@pytest.mark.parametrize(
    "prop, value",
    [
        ("tempo_slider", -1.0),
        ("tempo_slider", 0.0),
        ("tempo_range", 0.08),
        ("speed", 1.25),
    ],
)
def test_tempo_readings(prop, value):
    connection = Recorder()
    assert getattr(Deck(connection, 1), prop) is None
    connection.state[getattr(Deck._readings, prop), 1] = value
    assert getattr(Deck(connection, 1), prop) == value


# -- pitch adjust -----------------------------------------------------------------


@pytest.mark.parametrize(
    "semitones, step", [(-3.0, 0), (0.0, RANGE_STEPS // 2), (3.0, RANGE_STEPS)]
)
def test_set_pitch_adjust(semitones, step):
    connection = Recorder()
    Deck(connection, 2).set_pitch_adjust(semitones)
    number = Deck._commands.pitch_adjust.number
    assert sent_ccs(connection) == [
        (number, step >> 7),
        (number + RANGE_LSB_OFFSET, step & 0x7F),
    ]


@pytest.mark.parametrize("semitones", [-3.1, 3.1])
def test_set_pitch_adjust_rejects_values_past_the_ends(semitones):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from -3.0 to 3.0"):
        Deck(connection, 2).set_pitch_adjust(semitones)
    assert connection.sent == []


def test_pitch_adjust_reading():
    connection = Recorder()
    assert Deck(connection, 1).pitch_adjust is None
    connection.state[Deck._readings.pitch_adjust, 1] = -1.5
    assert Deck(connection, 1).pitch_adjust == -1.5


# -- volume -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "position, step", [(0.0, 0), (0.5, RANGE_STEPS // 2), (1.0, RANGE_STEPS)]
)
def test_set_volume(position, step):
    connection = Recorder()
    Deck(connection, 2).set_volume(position)
    number = Deck._commands.volume.number
    assert sent_ccs(connection) == [
        (number, step >> 7),
        (number + RANGE_LSB_OFFSET, step & 0x7F),
    ]


@pytest.mark.parametrize("position", [-0.1, 1.1])
def test_set_volume_rejects_positions_past_the_ends(position):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from 0.0 to 1.0"):
        Deck(connection, 2).set_volume(position)
    assert connection.sent == []


def sent_volumes(connection):
    number = Deck._commands.volume.number
    ccs = sent_ccs(connection)
    assert all(c == number for c, _ in ccs[::2])
    return [
        ((high << 7) | low) / RANGE_STEPS for (_, high), (_, low) in zip(ccs[::2], ccs[1::2])
    ]


class PlayingClock(FakeClock):
    """A clock whose sleeps move deck 2 through a 100 s track."""

    def __init__(self, connection, position, speed=1.0, volume=0.0):
        super().__init__()
        self.state = connection.state
        self.speed = speed
        self.state[Deck._readings.length, 2] = 100.0
        self.state[Deck._readings.position, 2] = position / 100.0
        self.state[Deck._readings.volume, 2] = volume

    def sleep(self, seconds):
        super().sleep(seconds)
        self.state[Deck._readings.position, 2] += seconds * self.speed / 100.0


def test_fade_until_follows_the_position(monkeypatch):
    connection = Recorder()
    clock = PlayingClock(connection, position=10.0, speed=2.0, volume=0.8)
    monkeypatch.setattr(volume, "time", clock)
    Deck(connection, 2).fade_until(0.0, 14.0)
    sent = sent_volumes(connection)
    # Starts from the fader's current position without jumping to it
    assert 0.7 < sent[0] < 0.8 and sent[-1] == 0.0
    assert sent == sorted(sent, reverse=True)
    # 4 s of track at double speed
    assert clock.now - START == pytest.approx(2.0, abs=0.05)


def test_fade_until_holds_when_the_deck_jumps_back(monkeypatch):
    connection = Recorder()
    clock = PlayingClock(connection, position=10.0)
    jumped = False

    def sleep(seconds):
        nonlocal jumped
        PlayingClock.sleep(clock, seconds)
        if not jumped and clock.now - START >= 1.0:
            jumped = True
            clock.state[Deck._readings.position, 2] = 0.10

    clock.sleep = sleep
    monkeypatch.setattr(volume, "time", clock)
    Deck(connection, 2).fade_until(1.0, 12.0)
    sent = sent_volumes(connection)
    assert sent == sorted(sent)
    assert sent[-1] == 1.0


def test_fade_until_carries_on_from_a_jump_forward(monkeypatch):
    # The deck reads its old position when the fade begins, then Mixxx
    # reports the jump to 40 s
    connection = Recorder()
    clock = PlayingClock(connection, position=0.0)
    jumped = False

    def sleep(seconds):
        nonlocal jumped
        PlayingClock.sleep(clock, seconds)
        if not jumped:
            jumped = True
            clock.state[Deck._readings.position, 2] = 0.40

    clock.sleep = sleep
    monkeypatch.setattr(volume, "time", clock)
    Deck(connection, 2).fade_until(1.0, 44.0)
    sent = sent_volumes(connection)
    # Without the jump taken into account, the fader would leap to 0.9
    assert sent[0] < 0.05
    assert sent == sorted(sent) and sent[-1] == 1.0
    assert clock.now - START == pytest.approx(4.0, abs=0.05)


def test_fade_until_skips_ahead_on_a_later_jump_forward(monkeypatch):
    connection = Recorder()
    clock = PlayingClock(connection, position=0.0)
    jumped = False

    def sleep(seconds):
        nonlocal jumped
        PlayingClock.sleep(clock, seconds)
        if not jumped and clock.now - START >= 1.0:
            jumped = True
            clock.state[Deck._readings.position, 2] = 0.05

    clock.sleep = sleep
    monkeypatch.setattr(volume, "time", clock)
    Deck(connection, 2).fade_until(1.0, 10.0)
    sent = sent_volumes(connection)
    # From about 0.1 at 1 s, the fader skips to 0.5 with the deck at 5 s
    assert any(a < 0.15 and b >= 0.5 for a, b in zip(sent, sent[1:]))
    assert sent == sorted(sent) and sent[-1] == 1.0
    assert clock.now - START == pytest.approx(6.0, abs=0.05)


def test_fade_until_a_position_already_passed_jumps_to_the_end(monkeypatch):
    connection = Recorder()
    monkeypatch.setattr(volume, "time", PlayingClock(connection, position=20.0))
    Deck(connection, 2).fade_until(1.0, 10.0)
    assert sent_volumes(connection) == [1.0]


def test_fade_until_with_an_unknown_fader_position():
    connection = Recorder()
    PlayingClock(connection, position=10.0)
    del connection.state[Deck._readings.volume, 2]
    with pytest.raises(RuntimeError, match="fader position isn't known"):
        Deck(connection, 2).fade_until(1.0, 20.0)
    assert connection.sent == []


@pytest.mark.parametrize(
    "args, message",
    [
        ((1.1, 20.0), "end must be from 0.0 to 1.0"),
        ((1.0, -1.0), "seconds must be from 0 to 100.0"),
        ((1.0, 101.0), "seconds must be from 0 to 100.0"),
    ],
)
def test_fade_until_rejects_bad_arguments(args, message):
    connection = Recorder()
    PlayingClock(connection, position=10.0)
    with pytest.raises(ValueError, match=message):
        Deck(connection, 2).fade_until(*args)
    assert connection.sent == []


def test_fade_until_can_run_in_the_background(monkeypatch):
    connection = Recorder()
    monkeypatch.setattr(volume, "time", PlayingClock(connection, position=0.0))
    thread = Deck(connection, 2).fade_until(1.0, 2.0, wait=False)
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert sent_volumes(connection)[-1] == 1.0


def test_fade_until_on_an_empty_deck():
    connection = Recorder()
    with pytest.raises(RuntimeError, match="no track"):
        Deck(connection, 2).fade_until(1.0, 10.0)
    assert connection.sent == []


@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_mute(args, velocity):
    connection = Recorder()
    Deck(connection, 2).mute(*args)
    (kind, fields), = connection.sent
    command = NOTE_COMMANDS[fields["note"]]
    assert kind == "note_on"
    assert fields["channel"] == 2
    assert fields["velocity"] == velocity
    assert (command.key, command.kind) == ("mute", "switch")


@pytest.mark.parametrize("value", [None, True, False])
def test_is_muted(value):
    connection = Recorder()
    if value is not None:
        connection.state[Deck._readings.is_muted, 1] = value
    assert Deck(connection, 1).is_muted is value


@pytest.mark.parametrize("prop, value", [("volume", 0.5), ("level", 0.25)])
def test_volume_readings(prop, value):
    connection = Recorder()
    assert getattr(Deck(connection, 1), prop) is None
    connection.state[getattr(Deck._readings, prop), 1] = value
    assert getattr(Deck(connection, 1), prop) == value


# -- gain -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "gain, step", [(0.0, 0), (1.0, RANGE_STEPS // 4), (4.0, RANGE_STEPS)]
)
def test_set_gain(gain, step):
    connection = Recorder()
    Deck(connection, 2).set_gain(gain)
    number = Deck._commands.gain.number
    assert sent_ccs(connection) == [
        (number, step >> 7),
        (number + RANGE_LSB_OFFSET, step & 0x7F),
    ]


@pytest.mark.parametrize("gain", [-0.1, 4.1])
def test_set_gain_rejects_values_past_the_ends(gain):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from 0.0 to 4.0"):
        Deck(connection, 2).set_gain(gain)
    assert connection.sent == []


@pytest.mark.parametrize("prop, value", [("gain", 1.5), ("is_clipping", True)])
def test_gain_readings(prop, value):
    connection = Recorder()
    assert getattr(Deck(connection, 1), prop) is None
    connection.state[getattr(Deck._readings, prop), 1] = value
    assert getattr(Deck(connection, 1), prop) == value


# -- eq and filter ----------------------------------------------------------------


def range_ccs(name, step):
    number = getattr(Deck._commands, name).number
    return [(number, step >> 7), (number + RANGE_LSB_OFFSET, step & 0x7F)]


@pytest.mark.parametrize(
    "value, step", [(0.0, 0), (1.0, RANGE_STEPS // 4), (4.0, RANGE_STEPS)]
)
@pytest.mark.parametrize("band", ["low", "mid", "high"])
def test_set_eq(band, value, step):
    connection = Recorder()
    Deck(connection, 2).set_eq(**{band: value})
    assert sent_ccs(connection) == range_ccs(f"eq_{band}", step)


def test_set_eq_sends_only_the_bands_given():
    connection = Recorder()
    Deck(connection, 2).set_eq(low=0.0, high=2.0)
    assert sent_ccs(connection) == (
        range_ccs("eq_low", 0) + range_ccs("eq_high", RANGE_STEPS // 2)
    )


@pytest.mark.parametrize("value", [-0.1, 4.1])
def test_set_eq_sends_nothing_if_any_value_is_past_the_ends(value):
    connection = Recorder()
    with pytest.raises(ValueError, match="high must be from 0.0 to 4.0"):
        Deck(connection, 2).set_eq(low=1.0, high=value)
    assert connection.sent == []


def test_set_eq_needs_a_band():
    with pytest.raises(TypeError, match="at least one"):
        Deck(Recorder(), 2).set_eq()


@pytest.mark.parametrize(
    "position, step", [(0.0, 0), (0.5, RANGE_STEPS // 2), (1.0, RANGE_STEPS)]
)
def test_set_filter(position, step):
    connection = Recorder()
    Deck(connection, 2).set_filter(position)
    assert sent_ccs(connection) == range_ccs("filter", step)


@pytest.mark.parametrize("position", [-0.1, 1.1])
def test_set_filter_rejects_positions_past_the_ends(position):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from 0.0 to 1.0"):
        Deck(connection, 2).set_filter(position)
    assert connection.sent == []


def sent_ranges(connection, name):
    # The values sent to one range command, in order
    number = getattr(Deck._commands, name).number
    ccs = sent_ccs(connection)
    return [
        (high << 7 | low) / RANGE_STEPS * getattr(Deck._commands, name).maximum
        for (c, high), (_, low) in zip(ccs[::2], ccs[1::2])
        if c == number
    ]


def eq_clock(monkeypatch, connection, position, speed=1.0, **knobs):
    clock = PlayingClock(connection, position=position, speed=speed)
    for name, value in knobs.items():
        connection.state[getattr(Deck._readings, name), 2] = value
    monkeypatch.setattr(eq, "time", clock)
    return clock


def test_fade_filter_until_follows_the_position(monkeypatch):
    connection = Recorder()
    clock = eq_clock(monkeypatch, connection, position=10.0, speed=2.0, filter=0.5)
    Deck(connection, 2).fade_filter_until(0.1, 14.0)
    sent = sent_ranges(connection, "filter")
    assert 0.4 < sent[0] < 0.5 and sent[-1] == pytest.approx(0.1, abs=1e-3)
    assert sent == sorted(sent, reverse=True)
    # 4 s of track at double speed
    assert clock.now - START == pytest.approx(2.0, abs=0.05)


def test_fade_eq_until_moves_only_the_bands_given_together(monkeypatch):
    connection = Recorder()
    eq_clock(monkeypatch, connection, position=0.0, eq_low=1.0, eq_high=2.0)
    Deck(connection, 2).fade_eq_until(4.0, low=0.0, high=4.0)
    lows = sent_ranges(connection, "eq_low")
    highs = sent_ranges(connection, "eq_high")
    assert sent_ranges(connection, "eq_mid") == []
    assert lows == sorted(lows, reverse=True) and lows[-1] == 0.0
    assert highs == sorted(highs) and highs[-1] == 4.0
    assert len(lows) == len(highs)


def test_fade_eq_until_holds_when_the_deck_jumps_back(monkeypatch):
    connection = Recorder()
    clock = eq_clock(monkeypatch, connection, position=10.0, filter=0.5)
    jumped = False

    def sleep(seconds):
        nonlocal jumped
        PlayingClock.sleep(clock, seconds)
        if not jumped and clock.now - START >= 1.0:
            jumped = True
            clock.state[Deck._readings.position, 2] = 0.10

    clock.sleep = sleep
    Deck(connection, 2).fade_filter_until(1.0, 12.0)
    sent = sent_ranges(connection, "filter")
    assert sent == sorted(sent) and sent[-1] == 1.0


def test_fade_eq_until_a_position_already_passed_jumps_to_the_end(monkeypatch):
    connection = Recorder()
    eq_clock(monkeypatch, connection, position=20.0, eq_mid=1.0)
    Deck(connection, 2).fade_eq_until(10.0, mid=3.0)
    assert sent_ranges(connection, "eq_mid") == [3.0]


@pytest.mark.parametrize(
    "call, message",
    [
        (lambda d: d.fade_filter_until(1.1, 20.0), "end must be from 0.0 to 1.0"),
        (lambda d: d.fade_filter_until(1.0, 101.0), "seconds must be from 0 to"),
        (lambda d: d.fade_eq_until(20.0, low=4.1), "low must be from 0.0 to 4.0"),
        (lambda d: d.fade_eq_until(-1.0, low=1.0), "seconds must be from 0 to"),
    ],
)
def test_eq_fades_reject_bad_arguments(monkeypatch, call, message):
    connection = Recorder()
    eq_clock(monkeypatch, connection, position=10.0, filter=0.5, eq_low=1.0)
    with pytest.raises(ValueError, match=message):
        call(Deck(connection, 2))
    assert connection.sent == []


def test_fade_eq_until_needs_a_band():
    with pytest.raises(TypeError, match="at least one"):
        Deck(Recorder(), 2).fade_eq_until(10.0)


def test_eq_fades_with_an_unknown_knob_position(monkeypatch):
    connection = Recorder()
    eq_clock(monkeypatch, connection, position=10.0)
    with pytest.raises(RuntimeError, match="filter knob position isn't known"):
        Deck(connection, 2).fade_filter_until(1.0, 20.0)
    with pytest.raises(RuntimeError, match="low EQ knob position isn't known"):
        Deck(connection, 2).fade_eq_until(20.0, low=1.0)
    assert connection.sent == []


def test_eq_fades_on_an_empty_deck():
    connection = Recorder()
    with pytest.raises(RuntimeError, match="no track"):
        Deck(connection, 2).fade_filter_until(1.0, 10.0)
    assert connection.sent == []


def test_fade_filter_until_can_run_in_the_background(monkeypatch):
    connection = Recorder()
    eq_clock(monkeypatch, connection, position=0.0, filter=0.5)
    thread = Deck(connection, 2).fade_filter_until(0.0, 2.0, wait=False)
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert sent_ranges(connection, "filter")[-1] == 0.0


def sent_switch(connection):
    (kind, fields), = connection.sent
    assert kind == "note_on"
    assert fields["channel"] == 2
    command = NOTE_COMMANDS[fields["note"]]
    return command.group, command.key, fields["velocity"]


EQ_GROUP = "[EqualizerRack1_[Channel{deck}]_Effect1]"
FILTER_GROUP = "[QuickEffectRack1_[Channel{deck}]]"


@pytest.mark.parametrize("band, k", [("low", 1), ("mid", 2), ("high", 3)])
@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_kill_eq(band, k, args, velocity):
    connection = Recorder()
    Deck(connection, 2).kill_eq(band, *args)
    assert sent_switch(connection) == (EQ_GROUP, f"button_parameter{k}", velocity)


@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_enable_filter(args, velocity):
    connection = Recorder()
    Deck(connection, 2).enable_filter(*args)
    assert sent_switch(connection) == (FILTER_GROUP, "enabled", velocity)


def test_bands_must_be_low_mid_or_high():
    connection = Recorder()
    deck = Deck(connection, 2)
    with pytest.raises(ValueError, match="band must be"):
        deck.kill_eq("bass")
    with pytest.raises(ValueError, match="band must be"):
        deck.is_eq_killed("bass")
    assert connection.sent == []


@pytest.mark.parametrize("band", ["low", "mid", "high"])
def test_is_eq_killed(band):
    connection = Recorder()
    assert Deck(connection, 1).is_eq_killed(band) is None
    connection.state[getattr(Deck._readings, f"is_{band}_killed"), 1] = True
    assert Deck(connection, 1).is_eq_killed(band) is True


@pytest.mark.parametrize(
    "prop, value",
    [
        ("eq_low", 0.5),
        ("eq_mid", 1.0),
        ("eq_high", 4.0),
        ("filter", 0.25),
        ("is_filter_enabled", False),
    ],
)
def test_eq_readings(prop, value):
    connection = Recorder()
    assert getattr(Deck(connection, 1), prop) is None
    connection.state[getattr(Deck._readings, prop), 1] = value
    assert getattr(Deck(connection, 1), prop) == value


# -- effects ----------------------------------------------------------------------

EFFECT_NAMES = ("whitenoise", "echo", "pitchshift")
UNIT_GROUP = "[EffectRack1_EffectUnit{deck}]"
SLOT_GROUP = "[EffectRack1_EffectUnit{deck}_Effect1]"


@pytest.mark.parametrize("name, number", [("echo", 2), ("Pitch Shift", 3)])
def test_load_effect(name, number):
    connection = Recorder()
    assert Deck(connection, 2, EFFECT_NAMES).load_effect(name) is True
    *ccs, switch = connection.sent
    command = Deck._commands.loaded_effect
    assert command.group == SLOT_GROUP
    assert [(f["channel"], f["control"], f["value"]) for _, f in ccs] == [
        (2, cc, value) for cc, value in hundredths_ccs(command, number * 100)
    ]
    connection.sent = [switch]
    assert sent_switch(connection) == (SLOT_GROUP, "enabled", 127)


def test_load_effect_ignores_unknown_names():
    connection = Recorder()
    assert Deck(connection, 2, EFFECT_NAMES).load_effect("reverb") is False
    assert connection.sent == []


def test_effect_names():
    assert Deck(Recorder(), 1, list(EFFECT_NAMES)).effect_names == EFFECT_NAMES
    assert Deck(Recorder(), 1).effect_names == ()


@pytest.mark.parametrize(
    "number, name", [(None, None), (0, None), (2, "echo"), (4, None)]
)
def test_effect(number, name):
    connection = Recorder()
    connection.state[Deck._readings.loaded_effect, 1] = number
    assert Deck(connection, 1, EFFECT_NAMES).effect == name


@pytest.mark.parametrize("args, velocity", [((), 127), ((True,), 127), ((False,), 1)])
def test_enable_effect(args, velocity):
    connection = Recorder()
    Deck(connection, 2).enable_effect(*args)
    assert sent_switch(connection) == (
        UNIT_GROUP,
        "group_[Channel{deck}]_enable",
        velocity,
    )


@pytest.mark.parametrize(
    "method, name",
    [("set_effect_knob", "effect_knob"), ("set_effect_mix", "effect_mix")],
)
@pytest.mark.parametrize(
    "value, step", [(0.0, 0), (0.5, RANGE_STEPS // 2), (1.0, RANGE_STEPS)]
)
def test_effect_knobs(method, name, value, step):
    connection = Recorder()
    getattr(Deck(connection, 2), method)(value)
    assert getattr(Deck._commands, name).group == UNIT_GROUP
    assert sent_ccs(connection) == range_ccs(name, step)


@pytest.mark.parametrize("method", ["set_effect_knob", "set_effect_mix"])
@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_effect_knobs_reject_values_past_the_ends(method, value):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from 0.0 to 1.0"):
        getattr(Deck(connection, 2), method)(value)
    assert connection.sent == []


@pytest.mark.parametrize(
    "prop, value",
    [("is_effect_enabled", True), ("effect_knob", 0.25), ("effect_mix", 1.0)],
)
def test_effect_readings(prop, value):
    connection = Recorder()
    assert getattr(Deck(connection, 1), prop) is None
    connection.state[getattr(Deck._readings, prop), 1] = value
    assert getattr(Deck(connection, 1), prop) == value


def effect_clock(monkeypatch, connection, position, **knobs):
    clock = PlayingClock(connection, position=position)
    for name, value in knobs.items():
        connection.state[getattr(Deck._readings, name), 2] = value
    monkeypatch.setattr(effects, "time", clock)
    return clock


def test_fade_effect_until_moves_only_the_knobs_given(monkeypatch):
    connection = Recorder()
    clock = effect_clock(monkeypatch, connection, position=0.0, effect_knob=0.0)
    Deck(connection, 2).fade_effect_until(4.0, knob=1.0)
    sent = sent_ranges(connection, "effect_knob")
    assert sent_ranges(connection, "effect_mix") == []
    assert sent == sorted(sent) and sent[-1] == 1.0
    assert clock.now - START == pytest.approx(4.0, abs=0.05)


def test_fade_effect_until_moves_both_knobs_together(monkeypatch):
    connection = Recorder()
    effect_clock(monkeypatch, connection, position=0.0, effect_knob=1.0, effect_mix=0.0)
    Deck(connection, 2).fade_effect_until(2.0, knob=0.0, mix=1.0)
    knobs = sent_ranges(connection, "effect_knob")
    mixes = sent_ranges(connection, "effect_mix")
    assert knobs == sorted(knobs, reverse=True) and knobs[-1] == 0.0
    assert mixes == sorted(mixes) and mixes[-1] == 1.0
    assert len(knobs) == len(mixes)


@pytest.mark.parametrize(
    "args, kwargs, error, message",
    [
        ((20.0,), {}, TypeError, "knob, mix or both"),
        ((20.0,), {"mix": 1.1}, ValueError, "mix must be from 0.0 to 1.0"),
        ((101.0,), {"knob": 1.0}, ValueError, "seconds must be from 0 to"),
        ((20.0,), {"knob": 1.0}, RuntimeError, "effect knob position isn't known"),
    ],
)
def test_fade_effect_until_rejects_bad_arguments(
    monkeypatch, args, kwargs, error, message
):
    connection = Recorder()
    effect_clock(monkeypatch, connection, position=10.0, effect_mix=0.5)
    with pytest.raises(error, match=message):
        Deck(connection, 2).fade_effect_until(*args, **kwargs)
    assert connection.sent == []


def test_fade_effect_until_can_run_in_the_background(monkeypatch):
    connection = Recorder()
    effect_clock(monkeypatch, connection, position=0.0, effect_mix=0.0)
    thread = Deck(connection, 2).fade_effect_until(2.0, mix=1.0, wait=False)
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert sent_ranges(connection, "effect_mix")[-1] == 1.0


# -- key --------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["sync_key", "reset_key"])
def test_key_buttons(method):
    connection = Recorder()
    getattr(Deck(connection, 2), method)()
    command, velocity = sent_command(connection)
    assert (command.key, command.kind, velocity) == (method, "trigger", 127)


@pytest.mark.parametrize("prop", ["key", "file_key"])
@pytest.mark.parametrize("number", [None, 0, 1, 12, 13, 24])
def test_key_readings(prop, number):
    connection = Recorder()
    if number is not None:
        connection.state[getattr(Deck._readings, prop), 1] = number
    assert getattr(Deck(connection, 1), prop) == number


# -- seeking ----------------------------------------------------------------------


def test_seek_sends_the_fraction_of_the_track():
    connection = Recorder()
    connection.state[Deck._readings.length, 2] = 200.0
    connection.state[Deck._readings.position, 2] = 0.25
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
    connection.state[Deck._readings.position, 1] = seconds / 200.0
    Deck(connection, 1).seek(seconds)
    assert len(connection.sent) == 2


@pytest.mark.parametrize(
    "position, bpm, confirmed",
    [
        (50.2, None, True),
        (50.4, None, False),
        (50.7, 120.0, True),
        (50.8, 120.0, False),
        (10.0, None, False),
    ],
)
def test_seek_waits_until_mixxx_reports_the_jump(position, bpm, confirmed):
    connection = Recorder()
    connection.state[Deck._readings.length, 1] = 200.0
    connection.state[Deck._readings.position, 1] = position / 200.0
    if bpm is not None:
        connection.state[Deck._readings.is_loaded, 1] = True
        connection.state[Deck._readings.file_bpm, 1] = bpm
    deck = Deck(connection, 1)
    if confirmed:
        deck.seek(50)
    else:
        with pytest.raises(TimeoutError, match="jump to 50 s"):
            deck.seek(50)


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


# -- cue --------------------------------------------------------------------------


def loaded_recorder():
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    return connection


def test_set_cue():
    connection = loaded_recorder()
    Deck(connection, 1).set_cue()
    note = Deck._commands.cue_set.number
    assert connection.sent == [
        ("note_on", {"channel": 1, "note": note, "velocity": 127})
    ]


@pytest.mark.parametrize("loaded", [None, False])
def test_set_cue_needs_a_track(loaded):
    connection = Recorder()
    if loaded is not None:
        connection.state[Deck._readings.is_loaded, 1] = loaded
    with pytest.raises(RuntimeError, match="no track"):
        Deck(connection, 1).set_cue()
    assert connection.sent == []


@pytest.mark.parametrize(
    "play, command",
    [(True, "cue_gotoandplay"), (False, "cue_gotoandstop")],
)
def test_jump_to_cue(play, command):
    connection = Recorder()
    Deck(connection, 1).jump_to_cue(play)
    note = getattr(Deck._commands, command).number
    assert connection.sent == [
        ("note_on", {"channel": 1, "note": note, "velocity": 127})
    ]


@pytest.mark.parametrize(
    "loaded, cue, expected",
    [(True, 12.5, 12.5), (True, None, None), (False, 12.5, None)],
)
def test_cue(loaded, cue, expected):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = loaded
    connection.state[Deck._readings.cue, 1] = cue
    assert Deck(connection, 1).cue == expected


# -- hotcues and loops -----------------------------------------------------------


def slot_recorder(slot, slot_type, status=1, playing=False, loaded=True, at=12.5):
    """A deck 1 with a slot at 12.5 s, reading the deck at `at` seconds."""
    connection = Recorder()
    readings = Deck._readings
    connection.state[readings.length, 1] = 100.0
    connection.state[readings.position, 1] = at / 100.0
    connection.state[readings.is_loaded, 1] = loaded
    connection.state[readings.is_playing, 1] = playing
    connection.state[getattr(readings, f"hotcue_{slot}_type"), 1] = slot_type
    connection.state[getattr(readings, f"hotcue_{slot}_status"), 1] = status
    connection.state[getattr(readings, f"hotcue_{slot}_position"), 1] = 12.5
    return connection


def fired(connection):
    """The names of the deck 1 commands sent, in order."""
    names = {
        c.number: name
        for name, c in Deck._commands._by_name.items()
        if not isinstance(c, (Range, Hundredths))
    }
    assert all(fields["channel"] == 1 for _, fields in connection.sent)
    return [names[fields["note"]] for _, fields in connection.sent]


@pytest.mark.parametrize(
    "method, command",
    [("jump_to_hotcue", "goto"), ("play_from_hotcue", "gotoandplay")],
)
def test_go_to_hotcue(method, command):
    connection = slot_recorder(3, 1)
    assert getattr(Deck(connection, 1), method)(3) is True
    assert fired(connection) == [f"hotcue_3_{command}"]


@pytest.mark.parametrize(
    "method, command",
    [("jump_to_hotcue", "goto"), ("play_from_hotcue", "gotoandplay")],
)
def test_go_to_hotcue_waits_until_mixxx_reports_the_jump(method, command):
    connection = slot_recorder(3, 1, at=0.0)
    with pytest.raises(TimeoutError, match="jump to 12.5 s"):
        getattr(Deck(connection, 1), method)(3)
    assert fired(connection) == [f"hotcue_3_{command}"]


@pytest.mark.parametrize("method", ["jump_to_hotcue", "play_from_hotcue"])
@pytest.mark.parametrize("slot_type", [0, 4, 5, None])
def test_go_to_hotcue_needs_a_hotcue(method, slot_type):
    connection = slot_recorder(3, slot_type)
    with pytest.warns(UserWarning, match="deck 1 has no hotcue 3"):
        assert getattr(Deck(connection, 1), method)(3) is False
    assert connection.sent == []


def test_go_to_hotcue_needs_a_track():
    connection = slot_recorder(3, 1, loaded=False)
    with pytest.warns(UserWarning, match="no hotcue 3"):
        assert Deck(connection, 1).jump_to_hotcue(3) is False
    assert connection.sent == []


@pytest.mark.parametrize(
    "method",
    [
        "jump_to_hotcue",
        "play_from_hotcue",
        "hotcue_position",
        "jump_to_loop",
        "activate_loop",
        "loop_position",
    ],
)
@pytest.mark.parametrize("number", [0, 9, "1", 1.0, True])
def test_slot_numbers(method, number):
    connection = Recorder()
    with pytest.raises(ValueError, match="must be from 1 to 8"):
        getattr(Deck(connection, 1), method)(number)
    assert connection.sent == []


@pytest.mark.parametrize(
    "slot_type, loaded, position",
    [
        (1, True, 12.5),
        (4, True, None),
        (None, True, None),
        (1, False, None),
    ],
)
def test_hotcue_position(slot_type, loaded, position):
    deck = Deck(slot_recorder(8, slot_type, loaded=loaded), 1)
    if position is None:
        with pytest.raises(RuntimeError, match="no hotcue 8"):
            deck.hotcue_position(8)
    else:
        assert deck.hotcue_position(8) == position


@pytest.mark.parametrize(
    "slot_type, loaded, position",
    [
        (4, True, 12.5),
        (1, True, None),
        (None, True, None),
        (4, False, None),
    ],
)
def test_loop_position(slot_type, loaded, position):
    deck = Deck(slot_recorder(9, slot_type, loaded=loaded), 1)
    if position is None:
        with pytest.raises(RuntimeError, match="no saved loop 1"):
            deck.loop_position(1)
    else:
        assert deck.loop_position(1) == position


def test_jump_to_loop_while_playing():
    connection = slot_recorder(16, 4, playing=True)
    assert Deck(connection, 1).jump_to_loop(8) is True
    assert fired(connection) == ["hotcue_16_gotoandloop"]


@pytest.mark.parametrize("playing", [True, False])
def test_jump_to_loop_waits_until_mixxx_reports_the_jump(playing):
    connection = slot_recorder(9, 4, playing=playing, at=0.0)
    with pytest.raises(TimeoutError, match="jump to 12.5 s"):
        Deck(connection, 1).jump_to_loop(1)


@pytest.mark.parametrize(
    "status, commands",
    [(1, ["hotcue_9_goto", "hotcue_9_cueloop"]), (2, ["hotcue_9_goto"])],
)
def test_jump_to_loop_while_paused(status, commands):
    connection = slot_recorder(9, 4, status=status)
    assert Deck(connection, 1).jump_to_loop(1) is True
    assert fired(connection) == commands


@pytest.mark.parametrize("slot_type", [0, 1, 5, None])
def test_jump_to_loop_needs_a_loop(slot_type):
    connection = slot_recorder(9, slot_type)
    assert Deck(connection, 1).jump_to_loop(1) is False
    assert connection.sent == []


@pytest.mark.parametrize("playing", [True, False])
@pytest.mark.parametrize(
    "status, commands", [(1, ["hotcue_16_cueloop"]), (2, [])]
)
def test_activate_loop(playing, status, commands):
    connection = slot_recorder(16, 4, status=status, playing=playing, at=0.0)
    assert Deck(connection, 1).activate_loop(8) is True
    assert fired(connection) == commands


@pytest.mark.parametrize("slot_type", [0, 1, 5, None])
def test_activate_loop_needs_a_loop(slot_type):
    connection = slot_recorder(9, slot_type)
    assert Deck(connection, 1).activate_loop(1) is False
    assert connection.sent == []


@pytest.mark.parametrize(
    "loaded, looping, expected, commands",
    [
        (True, False, True, ["reloop_toggle"]),
        (True, True, True, []),
        (True, None, False, []),
        (False, False, False, []),
    ],
)
def test_activate_current_loop(loaded, looping, expected, commands):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = loaded
    connection.state[Deck._readings.is_looping, 1] = looping
    assert Deck(connection, 1).activate_loop() is expected
    assert fired(connection) == commands


def test_activate_loop_needs_a_track():
    connection = slot_recorder(9, 4, loaded=False)
    assert Deck(connection, 1).activate_loop(1) is False
    assert connection.sent == []


@pytest.mark.parametrize(
    "looping, expected", [(True, True), (False, False), (None, False)]
)
def test_deactivate_loop(looping, expected):
    connection = Recorder()
    connection.state[Deck._readings.is_looping, 1] = looping
    deck = Deck(connection, 1)
    assert deck.is_looping is looping
    assert deck.deactivate_loop() is None
    assert fired(connection) == (["reloop_toggle"] if expected else [])


@pytest.mark.parametrize(
    "beats, key",
    [
        (1 / 32, "beatloop_0.03125_activate"),
        (0.5, "beatloop_0.5_activate"),
        (1, "beatloop_1_activate"),
        (4, "beatloop_4_activate"),
        (512, "beatloop_512_activate"),
    ],
)
def test_create_loop(beats, key):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    assert Deck(connection, 1).create_loop(beats) is True
    (name,) = fired(connection)
    command = getattr(Deck._commands, name)
    assert (command.key, command.kind) == (key, "beatloop")


@pytest.mark.parametrize("beats", [0, 3, 0.3, 1024, True, "4", None])
def test_create_loop_lengths(beats):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    with pytest.raises(ValueError, match="beats must be"):
        Deck(connection, 1).create_loop(beats)
    assert connection.sent == []


@pytest.mark.parametrize("loaded", [False, None])
def test_create_loop_needs_a_track(loaded):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = loaded
    assert Deck(connection, 1).create_loop(4) is False
    assert connection.sent == []


@pytest.mark.parametrize(
    "beats, key",
    [
        (1 / 32, "beatlooproll_0.03125_activate"),
        (0.5, "beatlooproll_0.5_activate"),
        (1, "beatlooproll_1_activate"),
        (512, "beatlooproll_512_activate"),
    ],
)
def test_start_roll(beats, key):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    assert Deck(connection, 1).start_roll(beats) is True
    (name,) = fired(connection)
    command = getattr(Deck._commands, name)
    assert (command.key, command.kind) == (key, "roll")
    assert connection.sent[0][1]["velocity"] == 127


@pytest.mark.parametrize("beats", [0, 3, 0.3, 1024, True, "4", None])
def test_start_roll_lengths(beats):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    with pytest.raises(ValueError, match="beats must be"):
        Deck(connection, 1).start_roll(beats)
    assert connection.sent == []


@pytest.mark.parametrize("loaded", [False, None])
def test_start_roll_needs_a_track(loaded):
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = loaded
    deck = Deck(connection, 1)
    assert deck.start_roll(4) is False
    assert deck.end_roll() is False
    assert connection.sent == []


def test_start_roll_twice():
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    deck = Deck(connection, 1)
    assert deck.start_roll(4) is True
    assert deck.start_roll(4) is False
    assert fired(connection) == ["beatlooproll_4"]


def test_end_roll_lets_go_oldest_first():
    connection = Recorder()
    connection.state[Deck._readings.is_loaded, 1] = True
    deck = Deck(connection, 1)
    for beats in (4, 2, 0.5):
        deck.start_roll(beats)
    connection.sent.clear()
    assert deck.end_roll() is True
    assert fired(connection) == ["beatlooproll_4", "beatlooproll_2", "beatlooproll_0_5"]
    assert {fields["velocity"] for _, fields in connection.sent} == {1}
    connection.sent.clear()
    assert deck.end_roll() is False
    assert connection.sent == []


# -- beats ------------------------------------------------------------------------


@pytest.mark.parametrize("value", [None, True, False])
def test_is_on_beat(value):
    connection = Recorder()
    if value is not None:
        connection.state[Deck._readings.is_on_beat, 1] = value
    assert Deck(connection, 1)._is_on_beat is value


def loaded_deck(connection, number, distance):
    connection.state[Deck._readings.is_loaded, number] = True
    connection.state[Deck._readings.beat_distance, number] = distance
    return Deck(connection, number)


@pytest.mark.parametrize(
    "loaded, distance, expected",
    [
        (None, 0.5, None),
        (False, 0.5, None),
        (True, None, None),
        (True, 0.25, 0.25),
    ],
)
def test_beat_distance(loaded, distance, expected):
    connection = Recorder()
    if loaded is not None:
        connection.state[Deck._readings.is_loaded, 1] = loaded
    if distance is not None:
        connection.state[Deck._readings.beat_distance, 1] = distance
    assert Deck(connection, 1).beat_distance == expected


@pytest.mark.parametrize(
    "mine, theirs, offset",
    [
        (0.98, 0.02, -0.04),
        (0.02, 0.98, 0.04),
        (0.3, 0.1, 0.2),
        (0.1, 0.3, -0.2),
        (0.5, 0.5, 0.0),
        (0.75, 0.25, -0.5),
    ],
)
def test_beat_offset_wraps(mine, theirs, offset):
    connection = Recorder()
    deck, other = loaded_deck(connection, 1, mine), loaded_deck(connection, 2, theirs)
    assert deck.beat_offset(other) == pytest.approx(offset)


def test_beat_offset_needs_both_distances():
    connection = Recorder()
    deck = loaded_deck(connection, 1, 0.5)
    assert deck.beat_offset(Deck(connection, 2)) is None
    assert Deck(connection, 2).beat_offset(deck) is None


class ScriptedBeats:
    """Reports the next beat_active value each time the waiter checks."""

    def __init__(self, values):
        self.values = list(values)
        self.state = {}

    def wait(self, predicate, timeout, what):
        while self.values:
            self.state[Deck._readings.is_on_beat, 1] = self.values.pop(0)
            if predicate():
                return
        raise TimeoutError(f"timed out waiting for {what}")


@pytest.mark.parametrize(
    "values",
    [
        [False, True],
        [None, True],
        [True, True, False, True],  # a beat already under way
    ],
)
def test_wait_beats_returns_at_the_next_beat(values):
    connection = ScriptedBeats(values)
    Deck(connection, 1).wait_beats(timeout=1)
    assert connection.values == []


@pytest.mark.parametrize("values", [[True, True], [False, False]])
def test_wait_beats_times_out_without_a_new_beat(values):
    with pytest.raises(TimeoutError, match="deck 1 to reach a beat"):
        Deck(ScriptedBeats(values), 1).wait_beats(timeout=1)


@pytest.mark.parametrize(
    "values",
    [
        [False, True, False, True, True, False, True],
        [True, False, True, False, True, False, True],  # a beat already under way
    ],
)
def test_wait_beats_returns_at_the_nth_beat(values):
    connection = ScriptedBeats(values)
    Deck(connection, 1).wait_beats(3, timeout=1)
    assert connection.values == []


def test_wait_beats_times_out_before_enough_beats():
    with pytest.raises(TimeoutError, match="deck 1 to reach 3 beats"):
        Deck(ScriptedBeats([False, True, False, True]), 1).wait_beats(3, timeout=1)


@pytest.mark.parametrize("beats", [0, -1, 1.5, True])
def test_wait_beats_rejects_bad_counts(beats):
    with pytest.raises(ValueError, match="beats must be a whole number"):
        Deck(ScriptedBeats([]), 1).wait_beats(beats)


def loop_recorder(start, end, looping=True, file_bpm=120.0):
    connection = Recorder()
    readings = Deck._readings
    connection.state.update(
        {
            (readings.is_loaded, 1): True,
            (readings.is_looping, 1): looping,
            (readings.loop_start, 1): start,
            (readings.loop_end, 1): end,
            (readings.file_bpm, 1): file_bpm,
        }
    )
    return connection


@pytest.mark.parametrize(
    "end, number, beats", [(12.0, 1, 4), (12.0, 3, 12), (10.49, 2, 2)]
)
def test_wait_for_loop_times(end, number, beats, monkeypatch):
    waited = []
    monkeypatch.setattr(
        Deck, "wait_beats", lambda self, beats, timeout: waited.append(beats)
    )
    Deck(loop_recorder(10.0, end), 1).wait_for_loop_times(number)
    assert waited == [beats]


@pytest.mark.parametrize(
    "connection, message",
    [
        (loop_recorder(10.0, 12.0, looping=False), "no loop on"),
        (loop_recorder(None, 12.0), "unknown loop length"),
        (loop_recorder(10.0, 12.0, file_bpm=None), "unknown loop length"),
        (loop_recorder(10.0, 10.25), "shorter than one beat"),
    ],
)
def test_wait_for_loop_times_needs_a_loop(connection, message):
    with pytest.raises(RuntimeError, match=message):
        Deck(connection, 1).wait_for_loop_times(1)


@pytest.mark.parametrize(
    "position, at_start, at_end",
    [
        (9.9, False, False),
        (9.98, True, False),
        (10.05, True, False),
        (11.0, False, False),
        (11.95, False, True),
        (12.02, False, True),
        (12.1, False, False),
    ],
)
def test_loop_edges(position, at_start, at_end):
    deck = Deck(loop_recorder(10.0, 12.0), 1)
    deck._connection.state.update(
        {(Deck._readings.length, 1): 100.0, (Deck._readings.position, 1): position / 100}
    )
    assert deck.is_at_start_of_loop is at_start
    assert deck.is_at_end_of_loop is at_end


@pytest.mark.parametrize(
    "looping, start, end, expected",
    [(False, 10.0, 12.0, False), (None, 10.0, 12.0, None), (True, None, None, None)],
)
def test_loop_edges_without_a_loop(looping, start, end, expected):
    deck = Deck(loop_recorder(start, end, looping=looping), 1)
    deck._connection.state.update(
        {(Deck._readings.length, 1): 100.0, (Deck._readings.position, 1): 0.1}
    )
    assert deck.is_at_start_of_loop is expected
    assert deck.is_at_end_of_loop is expected


@pytest.mark.parametrize("edge, position", [("start", 10.0), ("end", 12.0)])
def test_wait_until_loop_edge(edge, position):
    deck = Deck(loop_recorder(10.0, 12.0), 1)
    deck._connection.state.update(
        {(Deck._readings.length, 1): 100.0, (Deck._readings.position, 1): position / 100}
    )
    getattr(deck, f"wait_until_{edge}_of_loop")(timeout=0)


@pytest.mark.parametrize("edge", ["start", "end"])
def test_wait_until_loop_edge_times_out(edge):
    deck = Deck(loop_recorder(10.0, 12.0), 1)
    deck._connection.state.update(
        {(Deck._readings.length, 1): 100.0, (Deck._readings.position, 1): 0.11}
    )
    with pytest.raises(TimeoutError, match=f"the {edge} of the loop"):
        getattr(deck, f"wait_until_{edge}_of_loop")(timeout=0)


@pytest.mark.parametrize("edge", ["start", "end"])
def test_wait_until_loop_edge_needs_a_loop(edge):
    deck = Deck(loop_recorder(10.0, 12.0, looping=False), 1)
    with pytest.raises(RuntimeError, match="no loop on"):
        getattr(deck, f"wait_until_{edge}_of_loop")()


@pytest.mark.parametrize("number", [0, -1, 1.5, True, None])
def test_wait_for_loop_times_numbers(number):
    with pytest.raises(ValueError, match="number must be"):
        Deck(Recorder(), 1).wait_for_loop_times(number)
