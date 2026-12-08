import threading

import mido
import pytest

from py_mixxx import _connection as connection_module
from py_mixxx._commands import Deck, Mixer
from py_mixxx._connection import Connection
from py_mixxx._protocol import (
    COMMAND_CHANNEL,
    DECKS,
    FEEDBACK_CHANNEL,
    LOADING_NOTE,
    MAX_INTEGER,
    RANGE_STEPS,
    RESEND_NOTE,
    RESENT_NOTE,
    command_channel,
    feedback_channel,
)

DURATION = Deck._readings.duration
LENGTH = Deck._readings.length
POSITION = Deck._readings.position
CUE = Deck._readings.cue


class FakeMidi:
    """Stands in for the ports, with a Mixxx that answers requests for its state."""

    def __init__(self):
        self.names = ["other 0", "py-mixxx 1"]
        self.reply = RESENT_NOTE  # or None
        self.sent = []
        self.ports = []
        self.callback = None

    def open_output(self, name):
        return self._port(name)

    def open_input(self, name, callback):
        self.callback = callback
        return self._port(name)

    def send_reply(self, number):
        self.callback(
            mido.Message(
                "note_on", channel=FEEDBACK_CHANNEL, note=number, velocity=127
            )
        )

    def _port(self, name):
        port = FakePort(self, name)
        self.ports.append(port)
        return port


class FakePort:
    def __init__(self, midi, name):
        self.midi = midi
        self.name = name
        self.closed = False

    def send(self, message):
        self.midi.sent.append(message)
        if self.midi.reply is not None and message.type == "note_on" and (
            (message.channel, message.note) == (COMMAND_CHANNEL, RESEND_NOTE)
        ):
            self.midi.send_reply(self.midi.reply)

    def close(self):
        self.closed = True


@pytest.fixture
def midi(monkeypatch):
    fake = FakeMidi()
    monkeypatch.setattr(mido, "get_output_names", lambda: fake.names)
    monkeypatch.setattr(mido, "get_input_names", lambda: fake.names)
    monkeypatch.setattr(mido, "open_output", fake.open_output)
    monkeypatch.setattr(connection_module, "MidiInput", fake.open_input)
    return fake


@pytest.fixture
def connection(midi):
    return Connection()


@pytest.fixture
def deck(connection):
    return Deck(connection, 1)


@pytest.fixture
def note(midi, connection):
    def send(number, velocity, channel=feedback_channel(1)):
        midi.callback(
            mido.Message("note_on", channel=channel, note=number, velocity=velocity)
        )

    return send


@pytest.fixture
def cc(midi, connection):
    def send(number, value, channel=feedback_channel(1)):
        midi.callback(
            mido.Message("control_change", channel=channel, control=number, value=value)
        )

    return send


@pytest.fixture
def value(cc):
    """Reports a value of a deck 1 reading, as its high and low bits."""

    def send(reading, number):
        cc(reading.number, number >> 7)
        cc(reading.lsb, number & 0x7F)

    return send


# -- opening and closing ----------------------------------------------------------


@pytest.mark.parametrize("name", ["py-mixxx", "py-mixxx 12"])
def test_finds_the_port(midi, name):
    midi.names = ["other 0", name]
    Connection()
    assert [port.name for port in midi.ports] == [name, name]


def test_missing_port(midi):
    midi.names = ["my-py-mixxx 1"]
    with pytest.raises(ConnectionError, match="Is loopMIDI running"):
        Connection()


def test_silent_mixxx(midi, monkeypatch):
    def time_out(self, predicate, timeout, what):
        assert not predicate()
        raise TimeoutError

    midi.reply = None
    monkeypatch.setattr(Connection, "wait", time_out)
    with pytest.raises(ConnectionError, match="Mixxx did not answer") as caught:
        Connection()
    assert caught.value.is_warning
    assert [port.closed for port in midi.ports] == [True, True]


def test_missing_input_port_closes_the_output(midi, monkeypatch):
    monkeypatch.setattr(mido, "get_input_names", lambda: [])
    with pytest.raises(ConnectionError):
        Connection()
    assert [port.closed for port in midi.ports] == [True]


def test_waits_while_mixxx_is_loading(midi, monkeypatch):
    # Ready only after the time allowed for an answer, so the first reply must count.
    monkeypatch.setattr(connection_module, "_ANSWER_TIMEOUT", 0.1)
    midi.reply = LOADING_NOTE
    timer = threading.Timer(0.5, midi.send_reply, [RESENT_NOTE])
    timer.start()
    try:
        assert Connection()._resent
    finally:
        timer.cancel()


def test_mixxx_never_finishes_loading(midi, monkeypatch):
    monkeypatch.setattr(connection_module, "_LOADING_TIMEOUT", 0.1)
    midi.reply = LOADING_NOTE
    with pytest.raises(ConnectionError, match="did not finish loading") as caught:
        Connection()
    assert caught.value.is_warning
    assert [port.closed for port in midi.ports] == [True, True]


# -- receiving --------------------------------------------------------------------


@pytest.mark.parametrize("velocity, expected", [(127, True), (1, False)])
def test_switch(deck, note, velocity, expected):
    note(Deck._readings.is_playing.number, velocity)
    assert deck.is_playing is expected


def test_integer(deck, cc):
    cc(DURATION.number, 1)
    cc(DURATION.lsb, 2)
    assert deck.duration == 130


def test_high_bits_alone_change_nothing(deck, cc):
    cc(DURATION.number, 1)
    cc(DURATION.lsb, 2)
    cc(DURATION.number, 5)
    assert deck.duration == 130


@pytest.fixture
def length(cc):
    """Reports deck 1's track length, in tenths of a second, as three CCs."""

    def send(tenths):
        cc(LENGTH.number, tenths >> 14)
        cc(LENGTH.mid, (tenths >> 7) & 0x7F)
        cc(LENGTH.lsb, tenths & 0x7F)

    return send


def test_length(deck, length):
    length(1234567)
    assert deck.length == pytest.approx(123456.7)


def test_zero_length_means_empty(deck, length):
    length(0)
    assert deck.length is None


def test_length_needs_all_its_bits(deck, cc):
    cc(LENGTH.number, 1)
    cc(LENGTH.lsb, 2)
    assert deck.length is None


@pytest.fixture
def cue(note, cc):
    """Loads deck 1 and reports its cue as three CCs, in hundredths of a second
    plus 1.
    """

    def send(units):
        note(Deck._readings.is_loaded.number, 127)
        cc(CUE.number, units >> 14)
        cc(CUE.mid, (units >> 7) & 0x7F)
        cc(CUE.lsb, units & 0x7F)

    return send


@pytest.mark.parametrize("units, seconds", [(1, 0.0), (12346, 123.45)])
def test_cue(deck, cue, units, seconds):
    cue(units)
    assert deck.cue == pytest.approx(seconds)


def test_zero_cue_means_not_set(deck, cue):
    cue(12346)
    cue(0)
    assert deck.cue is None


def test_cue_needs_all_its_bits(deck, note, cc):
    note(Deck._readings.is_loaded.number, 127)
    cc(CUE.number, 1)
    cc(CUE.lsb, 2)
    assert deck.cue is None


def test_hundredths(deck, note, cc):
    note(Deck._readings.is_loaded.number, 127)
    bpm = Deck._readings.bpm
    units = 12855
    cc(bpm.number, units >> 14)
    cc(bpm.mid, (units >> 7) & 0x7F)
    cc(bpm.lsb, units & 0x7F)
    assert deck.bpm == pytest.approx(128.55)


def test_ratio(deck, cc):
    speed = Deck._readings.speed
    units = 108123
    cc(speed.number, units >> 14)
    cc(speed.mid, (units >> 7) & 0x7F)
    cc(speed.lsb, units & 0x7F)
    assert deck.speed == pytest.approx(1.08123)


@pytest.mark.parametrize("velocity, expected", [(1, 0), (2, 1), (5, 4), (127, 126)])
def test_small_integer(connection, note, velocity, expected):
    reading = Deck._readings.hotcue_1_type
    note(reading.number, velocity)
    assert connection.state[reading, 1] == expected


def test_hotcue_position(deck, note, cc):
    note(Deck._readings.is_loaded.number, 127)
    note(Deck._readings.hotcue_1_type.number, 2)  # type 1, a hotcue
    position = Deck._readings.hotcue_1_position
    units = 12346
    cc(position.number, units >> 14)
    cc(position.mid, (units >> 7) & 0x7F)
    cc(position.lsb, units & 0x7F)
    assert deck.hotcue_position(1) == pytest.approx(123.45)


def test_position_and_remaining(deck, value, length):
    length(1005)
    value(POSITION, MAX_INTEGER)
    assert deck.position == pytest.approx(100.5)
    assert deck.remaining == pytest.approx(0)


def test_zero_duration_means_empty(deck, value):
    value(DURATION, 0)
    assert deck.duration is None


def test_decks_are_separate(connection, note):
    note(Deck._readings.is_playing.number, 127, channel=feedback_channel(3))
    playing = [Deck(connection, number).is_playing for number in DECKS]
    assert playing == [None, None, True, None]


def test_deck_commands_do_not_match_readings(connection, note, cc):
    before = dict(connection.state)
    note(Deck._readings.is_playing.number, 127, channel=command_channel(1))
    cc(DURATION.number, 1, channel=command_channel(1))
    cc(DURATION.lsb, 1, channel=command_channel(1))
    assert connection.state == before



@pytest.mark.parametrize(
    "step, expected",
    [(0, -1.0), (RANGE_STEPS // 4, -0.5), (RANGE_STEPS // 2, 0.0), (RANGE_STEPS, 1.0)],
)
def test_range(connection, cc, step, expected):
    crossfader = Mixer._readings.crossfader
    cc(crossfader.number, step >> 7, channel=FEEDBACK_CHANNEL)
    cc(crossfader.lsb, step & 0x7F, channel=FEEDBACK_CHANNEL)
    assert Mixer(connection).crossfader == expected


def test_main_volume_of_one_is_exact(connection, cc):
    main_volume = Mixer._readings.main_volume
    step = RANGE_STEPS // 5
    cc(main_volume.number, step >> 7, channel=FEEDBACK_CHANNEL)
    cc(main_volume.lsb, step & 0x7F, channel=FEEDBACK_CHANNEL)
    assert Mixer(connection).main_volume == 1.0


def test_range_above_the_last_step_is_the_maximum(connection, cc):
    crossfader = Mixer._readings.crossfader
    cc(crossfader.number, 0x7F, channel=FEEDBACK_CHANNEL)
    cc(crossfader.lsb, 0x7F, channel=FEEDBACK_CHANNEL)
    assert Mixer(connection).crossfader == 1.0


@pytest.mark.parametrize(
    "step, expected", [(0, 0.0), (RANGE_STEPS // 2, 0.5), (RANGE_STEPS, 1.0)]
)
def test_fader(deck, value, step, expected):
    value(Deck._readings.volume, step)
    assert deck.volume == expected


def test_gain_of_one_is_exact(deck, value):
    value(Deck._readings.gain, RANGE_STEPS // 4)
    assert deck.gain == 1.0


def test_pitch_adjust_of_zero_is_exact(deck, value):
    value(Deck._readings.pitch_adjust, RANGE_STEPS // 2)
    assert deck.pitch_adjust == 0.0


def test_orientation(deck, value):
    value(Deck._readings.orientation, 2)
    assert deck.orientation == "right"

# -- waiting ----------------------------------------------------------------------


def test_wait_times_out(connection):
    with pytest.raises(TimeoutError, match="waiting for the moon"):
        connection.wait(lambda: False, 0.05, "the moon")
