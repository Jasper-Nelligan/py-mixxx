from ..._controls import BeatLoop, LoopRoll, Reading, Trigger
from .hotcues import (
    SLOTS_PER_KIND,
    STATUS_ACTIVE,
    TYPE_LOOP,
    _Slots,
    check_number,
    slot_readings,
)

# Saved loop N is in Mixxx's hotcue slot N + 8.
_LOOP_SLOTS = range(SLOTS_PER_KIND + 1, 2 * SLOTS_PER_KIND + 1)

COMMANDS = dict(reloop_toggle=Trigger("reloop_toggle", note=19))
for _slot in _LOOP_SLOTS:
    for _action, _first_note in (
        ("goto", 0x30),
        ("gotoandloop", 0x38),
        ("cueloop", 0x40),
    ):
        _key = f"hotcue_{_slot}_{_action}"
        COMMANDS[_key] = Trigger(_key, note=_first_note + _slot - _LOOP_SLOTS[0])

# Mixxx's beatloop_X_activate sizes, in beats: 1/32 up to 512.
BEAT_LOOP_SIZES = tuple(2.0**n for n in range(-5, 10))
# Track-time seconds inside a loop that count as being at one of its ends. Wider
# than the gap between position reports, so none of the passes is missed.
_EDGE_WINDOW = 0.1
# Allows for positions arriving rounded, just outside the loop
_EDGE_SLACK = 0.03
_BEAT_LOOP_NAMES = {}
_ROLL_NAMES = {}
for _i, _size in enumerate(BEAT_LOOP_SIZES):
    # Command names are attribute names, so they can't hold a dot.
    _suffix = f"{_size:g}".replace(".", "_")
    _BEAT_LOOP_NAMES[_size] = f"beatloop_{_suffix}"
    COMMANDS[f"beatloop_{_suffix}"] = BeatLoop(
        f"beatloop_{_size:g}_activate", note=0x48 + _i
    )
    _ROLL_NAMES[_size] = f"beatlooproll_{_suffix}"
    COMMANDS[f"beatlooproll_{_suffix}"] = LoopRoll(
        f"beatlooproll_{_size:g}_activate", note=0x57 + _i
    )

READINGS = dict(
    is_looping=Reading("loop_enabled", "switch", note=0x25),
    loop_start=Reading(
        "loop_start_position", "track_time", cc=0x01, mid=0x02, lsb=0x03
    ),
    loop_end=Reading("loop_end_position", "track_time", cc=0x04, mid=0x05, lsb=0x06),
    **slot_readings(_LOOP_SLOTS),
)


def _slot(number):
    check_number(number, "loop")
    return number + SLOTS_PER_KIND


def _check_beats(beats):
    # bool is an int, but True as a length is surely a mistake.
    if (
        not isinstance(beats, (int, float))
        or isinstance(beats, bool)
        or beats not in _BEAT_LOOP_NAMES
    ):
        raise ValueError(
            "beats must be 1/32, 1/16, 1/8, 1/4, 1/2 or a power of 2 "
            f"up to 512, got {beats!r}"
        )


class Loops(_Slots):
    """Deck methods for loops: beat loops, loop rolls and saved loops.

    A beat loop is set at the deck's current position with create_loop. A loop
    roll is held with start_roll and let go with end_roll. A saved loop is
    jumped to with jump_to_loop, or turned on where it is with activate_loop.
    activate_loop with no number turns on the deck's current loop instead.

    Saved loops are in Mixxx's hotcue slots 9-16 and must be set in Mixxx
    beforehand. py-mixxx never sets, edits or deletes them, and can't change
    their length or position. Loop number N is Mixxx's hotcue slot N + 8.
    """

    def create_loop(self, beats):
        """Set a loop of some beats from the nearest beat, and turn it on.

        Any loop that is on is turned off first, so a saved loop is never
        changed. The new loop turns on whether or not the deck is playing.
        Its size and position can't be changed afterwards; call exit_loop to
        stop it. Needs a track with a beatgrid, or Mixxx ignores it. Loops
        shorter than one beat snap to the nearest fraction of a beat.

        There may be a delay before the loop is created, so it may not start
        where you expect. If this happens, save the loop in Mixxx beforehand
        and turn it on with activate_loop instead.

        Leaves quantize on for the deck, which also snaps cues to beats; turn
        it off with quantize(False). Doesn't wait for Mixxx to confirm.

        Args:
            beats: The loop's length in beats: 1/32, 1/16, 1/8, 1/4, 1/2, 1,
                2, 4, 8, 16, 32, 64, 128, 256 or 512.

        Returns:
            True if the command was sent. False if the deck is empty or it is
            unknown whether it is loaded.

        Raises:
            ValueError: beats isn't one of the lengths above.
        """
        _check_beats(beats)
        if not self.is_loaded:
            return False
        getattr(self._commands, _BEAT_LOOP_NAMES[beats]).fire()
        return True

    def start_roll(self, beats):
        """Hold a loop roll of some beats, from the nearest beat.

        The deck loops those beats until end_roll is called. Then playback
        jumps to where the track would have been without the roll. While a
        roll is held, call start_roll again with another length to change the
        loop's length; for a build-up, use shorter and shorter lengths, timed
        by your script. Rolls are the only way to change a loop's length while
        it is on.

        Any loop that is on before the first roll is turned off, so a saved
        loop is never changed, and it doesn't come back when the roll ends.
        Needs a track with a beatgrid, or Mixxx ignores it.

        A roll turns Mixxx's slip mode on, and off again when it ends, even if
        it was on before. Leaves quantize on for the deck, which also snaps
        cues to beats; turn it off with quantize(False). Doesn't wait for
        Mixxx to confirm.

        Held rolls are let go when your script leaves its `with PyMixxx()`
        block, even if it exits with an error.

        Args:
            beats: The roll's length in beats: 1/32, 1/16, 1/8, 1/4, 1/2, 1,
                2, 4, 8, 16, 32, 64, 128, 256 or 512.

        Returns:
            True if the command was sent. False if this length is already
            held, the deck is empty, or it is unknown whether it is loaded.

        Raises:
            ValueError: beats isn't one of the lengths above.
        """
        _check_beats(beats)
        if beats in self._held_rolls or not self.is_loaded:
            return False
        getattr(self._commands, _ROLL_NAMES[beats]).on()
        self._held_rolls.append(beats)
        return True

    def end_roll(self):
        """Let go of every loop roll held with start_roll.

        Playback jumps to where the track would have been without the roll,
        and slip mode turns off. A loop that was on before the roll stays off.
        Doesn't wait for Mixxx to confirm.

        Returns:
            True if the commands were sent. False if no roll is held.
        """
        if not self._held_rolls:
            return False
        # Letting go of a length that isn't the newest changes nothing, so the
        # loop keeps its length until the last one is let go.
        for beats in self._held_rolls:
            getattr(self._commands, _ROLL_NAMES[beats]).off()
        self._held_rolls.clear()
        return True

    def jump_to_loop(self, number):
        """Go to a saved loop and turn it on.

        Doesn't change whether the deck is playing. A paused deck stays paused
        at the start of the loop, with the loop on and ready to play.
        With quantize on and the deck playing, Mixxx keeps the position within
        the beat, so the jump may not land exactly on the loop's start. Waits
        until Mixxx reports the deck near the loop's start, so position reads
        the new place straight after.

        Args:
            number: The loop, from 1 to 8.

        Returns:
            True if the jump was made. False if the slot doesn't hold a
            saved loop, the deck is empty, or the slot's type is unknown.

        Raises:
            ValueError: number isn't an int from 1 to 8.
            TimeoutError: Mixxx doesn't report the jump within 2 seconds.
        """
        slot = _slot(number)
        if not self._slot_has(slot, TYPE_LOOP):
            return False
        target = self._slot_reading(slot, "position")
        if self.is_playing:
            self._fire(slot, "gotoandloop")
        else:
            # Read before goto, which doesn't change it. cueloop toggles, so it
            # would turn off a loop that is already on.
            active = self._slot_reading(slot, "status") == STATUS_ACTIVE
            self._fire(slot, "goto")
            if not active:
                self._fire(slot, "cueloop")
        if target is not None:
            self._wait_for_jump(target)
        return True

    def activate_loop(self, number=None):
        """Turn a loop on without moving the play position.

        With a number, turns on that saved loop, which takes the place of any
        loop that is on. Without one, turns on the deck's current loop: the
        last loop set on the deck, which Mixxx remembers with the track and
        restores when it is loaded, but doesn't turn on. create_loop and
        start_roll replace the current loop. If the track has no current
        loop, Mixxx ignores the command.

        If the loop is ahead, the deck plays on as usual and starts looping
        when it reaches the loop. If the deck is already inside the loop, it
        loops from there. If the deck is already past the loop's end, Mixxx
        jumps back to the loop's start. Doesn't change whether the deck is
        playing, and doesn't wait for Mixxx to confirm.

        Args:
            number: The saved loop, from 1 to 8, or None for the current loop.

        Returns:
            True if the command was sent or the loop was on already. False if
            the deck is empty, or whether it is loaded is unknown. With a
            number, also False if the slot doesn't hold a saved loop or its
            type is unknown. Without one, also False if whether a loop is on
            is unknown.

        Raises:
            ValueError: number isn't None or an int from 1 to 8.
        """
        if number is None:
            return self._activate_current_loop()
        slot = _slot(number)
        if not self._slot_has(slot, TYPE_LOOP):
            return False
        # cueloop toggles, so it would turn off a loop that is already on.
        if self._slot_reading(slot, "status") != STATUS_ACTIVE:
            self._fire(slot, "cueloop")
        return True

    def _activate_current_loop(self):
        looping = self.is_looping
        if not self.is_loaded or looping is None:
            return False
        # reloop_toggle would turn off a loop that is already on.
        if not looping:
            self._commands.reloop_toggle.fire()
        return True

    def exit_loop(self):
        """Turn off the loop that is on, letting playback continue past it.

        Doesn't wait for Mixxx to confirm.

        Returns:
            True if the command was sent. False if no loop is on, or it is
            unknown.
        """
        if not self.is_looping:
            return False
        self._commands.reloop_toggle.fire()
        return True

    def wait_for_loop_times(self, number, timeout=None):
        """Block until the deck has played the loop's length this many times.

        Reads the length of the loop that is on from Mixxx, rounded to whole
        beats, then waits for number times that many beats, as wait_beats
        does. It works for any loop, saved loops and loop rolls included.

        Counting starts when this is called, not at the loop's start: called
        halfway through the loop, it returns halfway through a later pass, and
        called before the deck reaches the loop, it counts the beats on the way
        there. It returns a little after the last beat, so if called at the
        loop's start, calling exit_loop next lets the loop play once more.

        The length is read once, so changing the loop while waiting doesn't
        change how long this waits.

        Args:
            number: How many loop lengths to wait for, a whole number of at
                least 1.
            timeout: Seconds to wait for the beats. With None, waits for as long
                as it takes, including while the deck is paused.

        Raises:
            ValueError: number isn't a whole number of at least 1.
            RuntimeError: No loop is on, its length or the track's BPM is
                unknown, or the loop is shorter than one beat.
            TimeoutError: The timeout runs out, or Mixxx doesn't answer.
        """
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise ValueError(
                f"number must be a whole number of at least 1, got {number!r}"
            )
        # A loop that was only just set may not have been reported yet.
        self._connection.sync()
        if not self.is_looping:
            raise RuntimeError(f"{self._describe()} has no loop on")
        start, end = self._readings.loop_start, self._readings.loop_end
        beat_length = self.beat_length
        if start is None or end is None or beat_length is None:
            raise RuntimeError(f"{self._describe()} has an unknown loop length")
        beats = (end - start) / beat_length
        # Positions arrive rounded to 0.01 s, so a 1-beat loop can read short.
        if beats < 0.9:
            raise RuntimeError(
                f"{self._describe()} has a loop shorter than one beat"
            )
        self.wait_beats(round(beats) * number, timeout)

    @property
    def is_looping(self):
        """Whether a loop is on: True or False. None if unknown."""
        return self._readings.is_looping

    @property
    def is_at_start_of_loop(self):
        """Whether the deck is at the start of the loop that is on.

        True while the position is within the first 0.1 seconds of the loop, in
        track time. That lasts only a moment while playing, so check every few
        hundredths of a second to catch it. In a loop shorter than 0.2 seconds,
        is_at_end_of_loop can be True at the same time.

        Returns:
            True or False, and False if no loop is on. None if the deck is
            empty, or the position or the loop is unknown.
        """
        return self._is_at_loop_edge("loop_start", -_EDGE_SLACK, _EDGE_WINDOW)

    @property
    def is_at_end_of_loop(self):
        """Whether the deck is at the end of the loop that is on.

        True while the position is within the last 0.1 seconds of the loop, in
        track time. That lasts only a moment while playing, so check every few
        hundredths of a second to catch it. In a loop shorter than 0.2 seconds,
        is_at_start_of_loop can be True at the same time.

        Returns:
            True or False, and False if no loop is on. None if the deck is
            empty, or the position or the loop is unknown.
        """
        return self._is_at_loop_edge("loop_end", -_EDGE_WINDOW, _EDGE_SLACK)

    def wait_until_start_of_loop(self, timeout=None):
        """Pause the script until the deck is at the start of the loop.

        Waits for is_at_start_of_loop to be True, so returns at once if the
        deck is there already. If the loop is ahead, returns when the deck
        first reaches it.

        Args:
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused, or if the loop is turned off.

        Raises:
            RuntimeError: No loop is on.
            TimeoutError: The timeout runs out, or Mixxx doesn't answer.
        """
        self._wait_for_loop_edge("start", timeout)

    def wait_until_end_of_loop(self, timeout=None):
        """Pause the script until the deck is at the end of the loop.

        Waits for is_at_end_of_loop to be True, so returns at once if the deck
        is there already. It returns up to 0.1 seconds of track time before the
        loop jumps back, so calling exit_loop next may be too late to stop it.

        Args:
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused, or if the loop is turned off.

        Raises:
            RuntimeError: No loop is on.
            TimeoutError: The timeout runs out, or Mixxx doesn't answer.
        """
        self._wait_for_loop_edge("end", timeout)

    def _wait_for_loop_edge(self, edge, timeout):
        # A loop that was only just set may not have been reported yet.
        self._connection.sync()
        if not self.is_looping:
            raise RuntimeError(f"{self._describe()} has no loop on")
        self._connection.wait(
            lambda: getattr(self, f"is_at_{edge}_of_loop"),
            timeout,
            f"{self._describe()} to reach the {edge} of the loop",
        )

    def _is_at_loop_edge(self, edge, lowest, highest):
        looping, position = self.is_looping, self.position
        if not self.is_loaded or looping is None or position is None:
            return None
        if not looping:
            return False
        target = getattr(self._readings, edge)
        if target is None:
            return None
        return lowest <= position - target <= highest

    def loop_position(self, number):
        """Seconds from the start of the track to the start of a saved loop.

        These are track-time seconds, like position, to a hundredth of a
        second.

        Args:
            number: The loop, from 1 to 8.

        Returns:
            The loop's start as a float.

        Raises:
            ValueError: number isn't an int from 1 to 8.
            RuntimeError: The slot doesn't hold a saved loop, the deck is
                empty, or the loop's position is unknown.
        """
        position = self._slot_position(_slot(number), TYPE_LOOP)
        if position is None:
            raise RuntimeError(f"{self._describe()} has no saved loop {number}")
        return position
