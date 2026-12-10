import time

import pytest

from py_mixxx._protocol import DECKS

from ..make_test_library import TRACKS
from .helpers import DEFAULT_TEMPO_RANGE, SETTLE, file_name_of, play, wait_until

TITLE = "apple"
DURATION = TRACKS[TITLE]


@pytest.fixture
def deck(mx):
    """Deck 1, with a track loaded."""
    mx.deck(1).load(file_name_of(TITLE))
    return mx.deck(1)


def test_play_and_pause(mx, deck):
    assert deck.is_loaded is True
    assert deck.is_playing is False

    play(mx, 1)
    deck.wait_position(1, timeout=10)
    deck.pause()
    wait_until(mx, lambda: not deck.is_playing, "deck 1 to pause")
    time.sleep(0.5)  # for the last position to arrive
    position = deck.position

    time.sleep(1)

    assert deck.position == pytest.approx(position, abs=0.1)
    assert deck.time_left == pytest.approx(DURATION - position, abs=0.1)


def test_wait_position(deck):
    deck.play()
    deck.wait_position(2, timeout=10)
    assert 2 <= deck.position < 4


def test_wait_time_left(deck):
    deck.play()
    deck.wait_time_left(DURATION - 2, timeout=10)
    assert DURATION - 4 < deck.time_left <= DURATION - 2


def test_length(deck):
    assert deck.length == pytest.approx(DURATION, abs=0.1)


def test_seek(mx, deck):
    deck.seek(DURATION / 2)
    wait_until(
        mx,
        lambda: deck.position == pytest.approx(DURATION / 2, abs=0.1),
        "deck 1 to seek",
    )
    assert deck.time_left == pytest.approx(DURATION / 2, abs=0.1)


@pytest.mark.parametrize("number", DECKS)
def test_decks_are_independent(mx, number):
    mx.deck(number).load(file_name_of(TITLE))
    assert mx.deck(number).duration == DURATION
    play(mx, number)

    time.sleep(SETTLE)
    for other in set(DECKS) - {number}:
        assert mx.deck(other).is_playing is False
        assert mx.deck(other).is_loaded is False


def test_load_returns_the_duration(mx):
    assert mx.deck(2).load(file_name_of(TITLE)) == DURATION
    assert mx.deck(2).duration == DURATION


def test_sync_lock(mx, deck):
    mx.deck(2).load(file_name_of("banana"))
    other = mx.deck(2)
    assert deck.is_sync_locked is False

    deck.sync_lock()
    wait_until(mx, lambda: deck.is_sync_locked, "deck 1 to sync lock")
    time.sleep(SETTLE)
    assert other.is_sync_locked is False

    other.sync_lock()
    wait_until(mx, lambda: other.is_sync_locked, "deck 2 to sync lock")

    deck.sync_lock(False)
    wait_until(mx, lambda: not deck.is_sync_locked, "deck 1 to turn sync lock off")
    time.sleep(SETTLE)
    assert other.is_sync_locked is True


def test_bpm(mx, deck):
    # The test tracks are all 120 BPM.
    wait_until(mx, lambda: deck.bpm is not None, "deck 1 to report its BPM")
    assert deck.bpm == pytest.approx(120, abs=0.01)


def test_beat_sync_lines_up_beats(mx, deck):
    mx.deck(2).load(file_name_of("banana"))
    other = mx.deck(2)
    deck.quantize()
    wait_until(mx, lambda: deck.is_quantized, "quantize to turn on")
    play(mx, 2)
    other.wait_position(1, timeout=10)
    deck.seek(0.25)  # a quarter of a 120 BPM beat out of step with deck 2
    play(mx, 1)
    deck.wait_position(1, timeout=10)

    deck.beat_sync()
    time.sleep(SETTLE)
    assert deck.beat_offset(other) == pytest.approx(0, abs=0.05)
    assert deck.bpm == pytest.approx(other.bpm, abs=0.01)
    assert deck.is_sync_locked is False


def test_sync_leader(mx, deck):
    deck.sync_leader()
    wait_until(mx, lambda: deck.is_sync_leader, "deck 1 to become sync leader")

    # Mixxx makes the only synced deck the leader, so clearing the choice alone
    # leaves it leading. Turning sync off ends that.
    deck.sync_leader(False)
    deck.sync_lock(False)
    wait_until(mx, lambda: deck.is_sync_leader is False, "deck 1 to stop leading")


def test_file_bpm(mx, deck):
    wait_until(mx, lambda: deck.file_bpm is not None, "deck 1 to report its BPM")
    assert deck.file_bpm == pytest.approx(120, abs=0.01)


def test_tempo_slider(mx, deck):
    wait_until(mx, lambda: deck.speed == 1.0, "deck 1 to play at its own speed")
    assert deck.tempo_range == pytest.approx(DEFAULT_TEMPO_RANGE)

    deck.set_tempo_slider(1)
    wait_until(mx, lambda: deck.tempo_slider == 1.0, "the tempo slider to move")
    # Which end speeds up is a Mixxx setting, so either is fine.
    change = DEFAULT_TEMPO_RANGE
    wait_until(
        mx,
        lambda: deck.speed == pytest.approx(1 + change, abs=1e-4)
        or deck.speed == pytest.approx(1 - change, abs=1e-4),
        "the speed to change by the tempo range",
    )
    assert deck.bpm == pytest.approx(120 * deck.speed, abs=0.01)


def test_tempo_range(mx, deck):
    deck.set_tempo_range(0.5)
    wait_until(mx, lambda: deck.tempo_range == 0.5, "the tempo range to change")


def test_set_bpm_past_the_tempo_range(mx, deck):
    wait_until(mx, lambda: deck.file_bpm is not None, "deck 1 to report its BPM")
    deck.set_bpm(150)  # 25% faster, past the 8% range
    wait_until(mx, lambda: deck.bpm == 150, "deck 1 to play at 150 BPM")
    assert deck.speed == pytest.approx(1.25, abs=1e-4)
    assert deck.tempo_slider in (-1.0, 1.0)

    deck.set_tempo_slider(0)
    wait_until(mx, lambda: deck.speed == 1.0, "the speed to come back")
    assert deck.bpm == pytest.approx(120, abs=0.01)


def test_quantize(mx, deck):
    # The test profile keeps the last setting, so set it before reading it.
    deck.quantize(False)
    wait_until(mx, lambda: deck.is_quantized is False, "quantize to turn off")

    deck.quantize()
    wait_until(mx, lambda: deck.is_quantized, "quantize to turn on")

    # start_loop turns it back on.
    deck.quantize(False)
    wait_until(mx, lambda: deck.is_quantized is False, "quantize to turn off")
    assert deck.start_loop(4) is True
    wait_until(mx, lambda: deck.is_quantized, "start_loop to turn quantize on")


def test_key_lock(mx, deck):
    # The test profile keeps the last setting, so set it before reading it.
    deck.key_lock(False)
    wait_until(mx, lambda: deck.is_key_locked is False, "key lock to turn off")

    deck.key_lock()
    wait_until(mx, lambda: deck.is_key_locked, "key lock to turn on")


def test_reset_key_after_sync_key(mx, deck):
    # The test tracks are click tracks without key tags, so either deck may have
    # no key, and syncing may change nothing. Resetting must still match the file.
    mx.deck(2).load(file_name_of("banana"))
    deck.sync_key()
    deck.reset_key()
    wait_until(
        mx,
        lambda: deck._readings.key is not None
        and deck._readings.key == deck._readings.file_key,
        "deck 1 to return to the track's key",
    )


def test_pitch_adjust(mx, deck):
    try:
        deck.set_pitch_adjust(1.5)
        wait_until(mx, lambda: deck.pitch_adjust == 1.5, "the pitch to rise")
    finally:
        deck.set_pitch_adjust(0.0)
    wait_until(mx, lambda: deck.pitch_adjust == 0.0, "the pitch to reset")


def test_volume(mx, deck):
    try:
        deck.set_volume(0.5)
        wait_until(mx, lambda: deck.volume == 0.5, "the fader to move halfway")
    finally:
        deck.set_volume(1.0)
    wait_until(mx, lambda: deck.volume == 1.0, "the fader to move to the top")


def test_mute(mx, deck):
    # The test profile may keep the last setting, so set it before reading it.
    deck.mute(False)
    wait_until(mx, lambda: deck.is_muted is False, "deck 1 to unmute")
    try:
        deck.mute()
        wait_until(mx, lambda: deck.is_muted, "deck 1 to mute")
    finally:
        deck.mute(False)
    wait_until(mx, lambda: deck.is_muted is False, "deck 1 to unmute")


def test_level(mx, deck):
    play(mx, 1)
    wait_until(mx, lambda: deck.level > 0, "the level meter to move")


def test_gain(mx, deck):
    try:
        deck.set_gain(2.0)
        wait_until(mx, lambda: deck.gain == 2.0, "the gain to double")
    finally:
        deck.set_gain(1.0)
    wait_until(mx, lambda: deck.gain == 1.0, "the gain to reset")


def test_eq(mx, deck):
    try:
        deck.set_eq(low=0.0, mid=2.0, high=0.4)
        wait_until(
            mx,
            lambda: (deck.eq_low, deck.eq_mid, deck.eq_high) == (0.0, 2.0, 0.4),
            "the EQ knobs to move",
        )
    finally:
        deck.set_eq(low=1.0, mid=1.0, high=1.0)
    wait_until(
        mx,
        lambda: (deck.eq_low, deck.eq_mid, deck.eq_high) == (1.0, 1.0, 1.0),
        "the EQ knobs to reset",
    )


@pytest.mark.parametrize("band", ["low", "mid", "high"])
def test_kill_eq(mx, deck, band):
    # The test profile may keep the last setting, so set it before reading it.
    deck.kill_eq(band, False)
    wait_until(mx, lambda: deck.is_eq_killed(band) is False, f"the {band}s to return")
    try:
        deck.kill_eq(band)
        wait_until(mx, lambda: deck.is_eq_killed(band), f"the {band}s to be cut")
    finally:
        deck.kill_eq(band, False)
    wait_until(mx, lambda: deck.is_eq_killed(band) is False, f"the {band}s to return")


def test_filter(mx, deck):
    try:
        deck.set_filter(0.25)
        wait_until(mx, lambda: deck.filter == 0.25, "the filter to move")
    finally:
        deck.set_filter(0.5)
    wait_until(mx, lambda: deck.filter == 0.5, "the filter to reset")


def test_enable_filter(mx, deck):
    deck.enable_filter()
    wait_until(mx, lambda: deck.is_filter_enabled, "the filter to switch on")
    try:
        deck.enable_filter(False)
        wait_until(
            mx, lambda: deck.is_filter_enabled is False, "the filter to switch off"
        )
    finally:
        deck.enable_filter()
    wait_until(mx, lambda: deck.is_filter_enabled, "the filter to switch on")


def test_load_effect(mx, deck):
    # Two effects, so the second load is seen even if the first was already there.
    for name in ("echo", "reverb"):
        assert deck.load_effect(name)
        wait_until(mx, lambda: deck.effect == name, f"{name} to load")
    assert deck.load_effect("no such effect") is False


def test_enable_effect(mx, deck):
    # The test profile may keep the last setting, so set it before reading it.
    deck.enable_effect(False)
    wait_until(mx, lambda: deck.is_effect_enabled is False, "the effect to be off")
    try:
        deck.enable_effect()
        wait_until(mx, lambda: deck.is_effect_enabled, "the effect to be on")
    finally:
        deck.enable_effect(False)
    wait_until(mx, lambda: deck.is_effect_enabled is False, "the effect to be off")


@pytest.mark.parametrize("name", ["effect_knob", "effect_mix"])
def test_effect_knobs(mx, deck, name):
    set_knob = getattr(deck, f"set_{name}")
    set_knob(0.5)
    wait_until(mx, lambda: getattr(deck, name) == 0.5, f"the {name} to move")
    try:
        set_knob(0.25)
        wait_until(mx, lambda: getattr(deck, name) == 0.25, f"the {name} to move")
    finally:
        set_knob(0.5)
    wait_until(mx, lambda: getattr(deck, name) == 0.5, f"the {name} to reset")


def test_beats(deck):
    deck.play()
    deck.wait_beat(timeout=5)
    # The test tracks are 120 BPM, so the flash lasts about 0.1 s.
    assert deck._is_on_beat is True or deck.beat_distance < 0.2

    distances = set()
    for _ in range(10):
        time.sleep(0.05)
        distances.add(deck.beat_distance)
    assert all(0.0 <= d <= 1.0 for d in distances)
    assert len(distances) > 1
    assert deck.beat_offset(deck) == 0.0


def test_main_cue(mx, deck):
    assert deck.cue is None
    deck.seek(2)
    wait_until(mx, lambda: deck.position == pytest.approx(2, abs=0.1), "deck 1 to seek")
    # Mixxx sets the cue where its engine is, which can lag behind the reported seek.
    time.sleep(SETTLE)
    deck.set_cue()
    # Quantize may snap the cue to a beat, which are 0.5 s apart.
    wait_until(mx, lambda: deck.cue is not None, "the cue to be set")
    assert deck.cue == pytest.approx(2, abs=0.25)
    cue = deck.cue

    deck.seek(5)
    wait_until(mx, lambda: deck.position > 4, "deck 1 to seek")
    deck.jump_to_cue()
    wait_until(mx, lambda: deck.position < 4, "deck 1 to jump to the cue")
    time.sleep(SETTLE)
    assert deck.position == pytest.approx(cue, abs=0.1)
    assert deck.is_playing is False

    deck.jump_to_cue(play=True)
    wait_until(mx, lambda: deck.is_playing, "deck 1 to play from the cue")

    deck.wait_position(cue + 1, timeout=10)
    deck.jump_to_cue(play=False)
    wait_until(mx, lambda: not deck.is_playing, "deck 1 to stop at the cue")
    time.sleep(SETTLE)
    assert deck.position == pytest.approx(cue, abs=0.1)


def test_hotcue_positions(deck):
    assert deck.has_hotcue(1) is True
    assert deck.hotcue_position(1) == pytest.approx(1.0)
    assert deck.has_hotcue(3) is True
    assert deck.hotcue_position(3) == pytest.approx(9.5)


def test_empty_hotcue(mx, deck):
    assert deck.has_hotcue(2) is False
    with pytest.raises(RuntimeError, match="no hotcue 2"):
        deck.hotcue_position(2)
    assert deck.jump_to_hotcue(2) is False
    assert deck.play_from_hotcue(2) is False
    time.sleep(SETTLE)
    assert deck.position == pytest.approx(0, abs=0.1)
    assert deck.is_playing is False


def test_jump_to_hotcue(mx, deck):
    assert deck.jump_to_hotcue(3) is True
    wait_until(mx, lambda: deck.position == pytest.approx(9.5, abs=0.1), "the jump")
    time.sleep(SETTLE)
    assert deck.position == pytest.approx(9.5, abs=0.1)
    assert deck.is_playing is False


def test_play_from_hotcue(mx, deck):
    assert deck.play_from_hotcue(1) is True
    wait_until(mx, lambda: deck.is_playing, "deck 1 to play from the hotcue")
    deck.wait_position(2.0, timeout=10)
    assert deck.position < 3.0


def test_jump_to_hotcue_while_playing(mx, deck):
    play(mx, 1)
    deck.wait_position(2, timeout=10)
    assert deck.jump_to_hotcue(3) is True
    deck.wait_position(9.5, timeout=5)
    assert deck.is_playing is True


def test_beat_loop(mx, deck):
    play(mx, 1)
    deck.wait_position(1, timeout=10)
    assert deck.start_loop(1) is True
    wait_until(mx, lambda: deck.is_looping, "the loop to turn on")

    # A 1-beat loop at 120 BPM lasts 0.5 s, so the deck stays within it.
    start = deck.position
    time.sleep(2)
    assert deck.is_playing is True
    assert deck.position == pytest.approx(start, abs=0.6)

    # Starting another loop while one is on still leaves a loop on.
    assert deck.start_loop(2) is True
    time.sleep(SETTLE)
    assert deck.is_looping is True

    assert deck.exit_loop() is True
    wait_until(mx, lambda: not deck.is_looping, "the loop to turn off")


def test_beat_loop_leaves_a_saved_loop_alone(mx, deck):
    assert deck.has_loop(1) is True
    assert deck.loop_position(1) == pytest.approx(4.0)
    play(mx, 1)
    assert deck.jump_to_loop(1) is True
    wait_until(mx, lambda: deck.is_looping, "the saved loop to turn on")
    wait_until(
        mx, lambda: deck._readings.hotcue_9_status == 2, "the saved loop to be active"
    )

    # The saved loop is 4 beats, 4.0-6.0 s. A 1-beat loop that resized it would
    # keep the deck in 4.0-4.5 s; a new one keeps it near where it started.
    deck.wait_position(4.8, timeout=5)
    assert deck.start_loop(1) is True
    wait_until(
        mx, lambda: deck._readings.hotcue_9_status != 2, "the saved loop to turn off"
    )
    # The saved loop turns off a moment before the new one turns on.
    wait_until(mx, lambda: deck.is_looping, "the new loop to turn on")
    positions = set()
    for _ in range(10):
        time.sleep(0.1)
        positions.add(deck.position)
    assert min(positions) > 4.4
    assert deck.loop_position(1) == pytest.approx(4.0)


def test_loop_roll(mx, deck):
    play(mx, 1)
    deck.wait_position(1, timeout=10)
    assert deck.start_roll(1) is True
    wait_until(mx, lambda: deck.is_looping, "the roll to start")
    start = time.monotonic()
    rolled_from = deck.position

    # A 1-beat roll at 120 BPM lasts 0.5 s, so the deck stays within it.
    time.sleep(1)
    assert deck.position == pytest.approx(rolled_from, abs=0.6)
    assert deck.start_roll(0.5) is True
    time.sleep(1)

    assert deck.end_roll() is True
    wait_until(mx, lambda: not deck.is_looping, "the roll to end")
    # Playback carries on from where it would have been without the roll.
    # The position can lag behind the roll ending, so wait for the jump.
    wait_until(
        mx,
        lambda: deck.position
        == pytest.approx(rolled_from + time.monotonic() - start, abs=0.6),
        "playback to carry on from where it would have been",
    )
