import threading
import time

from ..._controls import Hundredths, Range, Reading, Switch
from ..._effects import effect_key

# Deck N uses effect unit N, and only its first effect slot.
_UNIT = "[EffectRack1_EffectUnit{deck}]"
_SLOT = "[EffectRack1_EffectUnit{deck}_Effect1]"
# Sends the deck through the unit
_ROUTE = "group_[Channel{deck}]_enable"

# How often an effect fade checks the deck's position, in seconds
_FADE_STEP = 0.02
# Track-time seconds the deck may move beyond what its speed allows before
# a fade takes it as a jump. Covers uneven reports and speed changes.
_LEAP_SLACK = 0.5
# Seconds after a fade begins in which a jump forward is taken as one that
# Mixxx hadn't reported yet. Its next report or two, about 70 ms apart, show it.
_STALE_WINDOW = 0.25

COMMANDS = dict(
    loaded_effect=Hundredths("loaded_effect", cc=16, mid=17, lsb=18, group=_SLOT),
    effect_slot_enabled=Switch("enabled", note=29, group=_SLOT),
    effect_enabled=Switch(_ROUTE, note=30, group=_UNIT),
    effect_knob=Range("super1", 0.0, 1.0, cc=14, group=_UNIT),
    effect_mix=Range("mix", 0.0, 1.0, cc=15, group=_UNIT),
)

READINGS = dict(
    # The effect's number in Mixxx's effect list, or 0 for none
    loaded_effect=Reading("loaded_effect", "small_integer", note=0x2F, group=_SLOT),
    is_effect_enabled=Reading(_ROUTE, "switch", note=0x50, group=_UNIT),
    effect_knob=Reading(
        "super1", "range", cc=0x0D, lsb=0x53, minimum=0.0, maximum=1.0, group=_UNIT
    ),
    effect_mix=Reading(
        "mix", "range", cc=0x0E, lsb=0x55, minimum=0.0, maximum=1.0, group=_UNIT
    ),
)


class Effects:
    """Deck methods for the deck's effect unit: deck N uses Mixxx's unit N.

    Effects are named as in effect_names, which py-mixxx reads from Mixxx's
    list in Preferences > Effects when PyMixxx() starts.
    """

    @property
    def effect_names(self):
        """The effects load_effect() can load, in Mixxx's order.

        A built-in effect is named after its Mixxx ID, such as "echo",
        "reverb" or "moogladder4filter".

        Returns:
            A tuple of names. Empty if Mixxx's effect list couldn't be read.
        """
        return self._effect_names

    def load_effect(self, name):
        """Load an effect into the deck's effect unit and switch it on.

        Mixxx gives the effect the settings saved with "Save snapshot" in its
        menu, if any, rather than its factory settings. The deck is heard
        through the effect only after enable_effect(). Doesn't wait for Mixxx
        to confirm.

        Args:
            name: An effect in effect_names, such as "echo". Case, spaces,
                hyphens and underscores are ignored, so "Pitch Shift" works.

        Returns:
            True if the effect was sent. False if it isn't in effect_names, in
            which case nothing is sent.
        """
        key = effect_key(name)
        for index, known in enumerate(self._effect_names):
            if effect_key(known) == key:
                self._commands.loaded_effect.set(index + 1)
                self._commands.effect_slot_enabled.set(True)
                return True
        return False

    @property
    def effect(self):
        """The effect loaded in the deck's effect unit.

        Returns:
            Its name from effect_names, or None if no effect is loaded, it is
            unknown, or it isn't in effect_names.
        """
        number = self._readings.loaded_effect
        if number is None or not 1 <= number <= len(self._effect_names):
            return None
        return self._effect_names[number - 1]

    def enable_effect(self, enabled=True):
        """Send the deck through its effect unit, or stop sending it.

        Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to hear the deck through the effect, False to hear
                it without.
        """
        self._commands.effect_enabled.set(enabled)

    @property
    def is_effect_enabled(self):
        """Whether the deck goes through its effect unit: True or False.

        None if unknown.
        """
        return self._readings.is_effect_enabled

    def set_effect_knob(self, position):
        """Turn the effect unit's main knob (Mixxx's super knob).

        What it changes depends on the effect. Doesn't wait for Mixxx to
        confirm.

        Args:
            position: From 0.0 to 1.0.

        Raises:
            ValueError: position is outside 0.0 to 1.0.
        """
        self._commands.effect_knob.set(position)

    @property
    def effect_knob(self):
        """Where the effect unit's main knob is set.

        Returns:
            A float from 0.0 to 1.0. None if unknown.
        """
        return self._readings.effect_knob

    def set_effect_mix(self, mix):
        """Set how much of the effect is heard.

        Doesn't wait for Mixxx to confirm.

        Args:
            mix: From 0.0 (only the original sound) to 1.0.

        Raises:
            ValueError: mix is outside 0.0 to 1.0.
        """
        self._commands.effect_mix.set(mix)

    @property
    def effect_mix(self):
        """Where the effect unit's mix knob is set.

        Returns:
            A float from 0.0 (only the original sound) to 1.0. None if
            unknown.
        """
        return self._readings.effect_mix

    def fade_effect_until(self, seconds, *, knob=None, mix=None, wait=True):
        """Turn the effect unit's main knob or mix knob as the track plays.

        Only the knobs given are changed. Each starts from wherever it is now
        and moves along with the deck's position, so it reaches its new
        setting as the deck reaches seconds. Because it follows the track
        rather than the clock, the fade lands on time at any speed, and when
        the speed changes partway through. Mixxx reports the position about
        15 times a second, so the knobs move that often.

        Jumps are handled like fade_until: a jump back holds the knobs until
        the deck catches up, a jump forward skips them ahead, and a jump made
        just before the fade that Mixxx hadn't reported yet is faded from. If
        the deck is already at or past seconds, the knobs jump straight to
        their new settings.

        By default, blocks until the deck reaches seconds, so it keeps waiting
        while the deck is paused. With wait=False, the fade runs in the
        background instead, so other fades can run alongside it. Doesn't wait
        for Mixxx to confirm.

        Args:
            seconds: Position in the track, in track-time seconds, where the
                fade ends, such as a hotcue's position.
            knob: Setting to turn the main knob to, from 0.0 to 1.0.
            mix: Setting to turn the mix knob to, from 0.0 (only the original
                sound) to 1.0.
            wait: True to block until the fade is done, False to return
                straight away.

        Returns:
            None when wait is True. Otherwise the threading.Thread running
            the fade: call its join() to wait for the fade to finish.

        Raises:
            TypeError: Neither knob nor mix was given.
            RuntimeError: The deck is empty, or its position or a knob's
                position isn't known yet.
            ValueError: A setting is outside 0.0 to 1.0, or seconds is below
                0 or past the end of the track. Nothing is sent.
        """
        knobs = [
            (name, label, end)
            for name, label, end in (
                ("knob", "effect knob", knob),
                ("mix", "effect mix knob", mix),
            )
            if end is not None
        ]
        if not knobs:
            raise TypeError("fade_effect_until needs knob, mix or both")
        for name, _, end in knobs:
            if not 0.0 <= end <= 1.0:
                raise ValueError(f"{name} must be from 0.0 to 1.0, got {end!r}")
        begin = self.position
        if begin is None:
            raise RuntimeError(f"deck {self._deck} has no track to fade along")
        if not 0 <= seconds <= self.length:
            raise ValueError(
                f"seconds must be from 0 to {self.length}, the length of "
                f"{self._describe()}, "
                f"got {seconds!r}"
            )
        fades = []
        for name, label, end in knobs:
            start = getattr(self, f"effect_{name}")
            if start is None:
                raise RuntimeError(f"deck {self._deck}'s {label} position isn't known yet")
            fades.append((start, end, getattr(self._commands, f"effect_{name}").set))

        if wait:
            self._fade_effect(begin, seconds, fades)
            return None
        thread = threading.Thread(
            target=self._fade_effect, args=(begin, seconds, fades), daemon=True
        )
        thread.start()
        return thread

    def _fade_effect(self, begin, seconds, knobs):
        starts = [start for start, _, _ in knobs]
        sent = list(starts)
        # Only ever moves forward, so a jump back holds the knobs
        progress = 0.0
        position = last_position = begin
        started = last_time = time.monotonic()
        while position is None or position < seconds:
            if position is not None:
                now = time.monotonic()
                most_played = (now - last_time) * max(self.speed or 1.0, 1.0)
                if (
                    now - started <= _STALE_WINDOW
                    and position - last_position > most_played + _LEAP_SLACK
                ):
                    # The fade began on a position from before a jump that
                    # Mixxx hadn't reported yet: fade from here instead.
                    begin, starts, progress = position, list(sent), 0.0
                last_position, last_time = position, now
                progress = max(progress, (position - begin) / (seconds - begin))
                for i, (_, end, set_value) in enumerate(knobs):
                    value = starts[i] + (end - starts[i]) * progress
                    if value != sent[i]:
                        set_value(value)
                        sent[i] = value
            time.sleep(_FADE_STEP)
            position = self.position
        for _, end, set_value in knobs:
            set_value(end)
