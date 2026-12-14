import threading
import time

from ..._controls import Range, Reading, Switch

_EQ = "[EqualizerRack1_[Channel{deck}]_Effect1]"
_FILTER = "[QuickEffectRack1_[Channel{deck}]]"

# In Mixxx's order: band K is parameterK
_BANDS = ("low", "mid", "high")
_EQ_MIN, _EQ_MAX = 0.0, 4.0

# How often an EQ or filter fade checks the deck's position, in seconds
_FADE_STEP = 0.02
# Track-time seconds the deck may move beyond what its speed allows before
# a fade takes it as a jump. Covers uneven reports and speed changes.
_LEAP_SLACK = 0.5
# Seconds after a fade begins in which a jump forward is taken as one that
# Mixxx hadn't reported yet. Its next report or two, about 70 ms apart, show it.
_STALE_WINDOW = 0.25

COMMANDS = dict(
    eq_low=Range("parameter1", _EQ_MIN, _EQ_MAX, cc=10, group=_EQ),
    eq_mid=Range("parameter2", _EQ_MIN, _EQ_MAX, cc=11, group=_EQ),
    eq_high=Range("parameter3", _EQ_MIN, _EQ_MAX, cc=12, group=_EQ),
    filter=Range("super1", 0.0, 1.0, cc=13, group=_FILTER),
    kill_low=Switch("button_parameter1", note=25, group=_EQ),
    kill_mid=Switch("button_parameter2", note=26, group=_EQ),
    kill_high=Switch("button_parameter3", note=27, group=_EQ),
    filter_enabled=Switch("enabled", note=28, group=_FILTER),
)


def _eq_reading(key, cc, lsb):
    return Reading(
        key, "range", cc=cc, lsb=lsb, minimum=_EQ_MIN, maximum=_EQ_MAX, group=_EQ
    )


READINGS = dict(
    eq_low=_eq_reading("parameter1", 0x2F, 0x4F),
    eq_mid=_eq_reading("parameter2", 0x30, 0x50),
    eq_high=_eq_reading("parameter3", 0x0F, 0x51),
    filter=Reading(
        "super1", "range", cc=0x10, lsb=0x52, minimum=0.0, maximum=1.0, group=_FILTER
    ),
    is_low_killed=Reading("button_parameter1", "switch", note=0x2B, group=_EQ),
    is_mid_killed=Reading("button_parameter2", "switch", note=0x2C, group=_EQ),
    is_high_killed=Reading("button_parameter3", "switch", note=0x2D, group=_EQ),
    is_filter_enabled=Reading("enabled", "switch", note=0x2E, group=_FILTER),
)


def _check_band(band):
    if band not in _BANDS:
        raise ValueError(f"band must be 'low', 'mid' or 'high', got {band!r}")


class Eq:
    """Deck methods for the deck's EQ knobs, EQ kill switches and filter.

    These assume Mixxx's usual three-band EQ and its default Filter quick
    effect. If another EQ or quick effect is picked in Mixxx's preferences,
    they may behave differently.
    """

    def set_eq(self, *, low=None, mid=None, high=None):
        """Turn the deck's EQ knobs, to cut or boost the lows, mids or highs.

        Only the bands given are changed. Each is checked before any is sent,
        so a bad value changes nothing. Doesn't wait for Mixxx to confirm.

        Args:
            low: From 0.0 to 4.0, where 1.0 leaves the lows unchanged.
            mid: The same for the mids.
            high: The same for the highs.

        Raises:
            TypeError: No band was given.
            ValueError: A value is outside 0.0 to 4.0.
        """
        values = {
            band: value
            for band, value in zip(_BANDS, (low, mid, high))
            if value is not None
        }
        if not values:
            raise TypeError("set_eq needs at least one of low, mid and high")
        for band, value in values.items():
            if not _EQ_MIN <= value <= _EQ_MAX:
                raise ValueError(
                    f"{band} must be from {_EQ_MIN} to {_EQ_MAX}, got {value!r}"
                )
        for band, value in values.items():
            getattr(self._commands, f"eq_{band}").set(value)

    def fade_eq_until(self, seconds, *, low=None, mid=None, high=None, wait=True):
        """Turn the deck's EQ knobs to new settings as the track plays.

        Only the bands given are changed. Each starts from wherever its knob
        is now and moves along with the deck's position, so it reaches its
        new setting as the deck reaches seconds. Because it follows the track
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
            low: Setting to fade the low knob to, from 0.0 to 4.0, where 1.0
                leaves the lows unchanged.
            mid: The same for the mid knob.
            high: The same for the high knob.
            wait: True to block until the fade is done, False to return
                straight away.

        Returns:
            None when wait is True. Otherwise the threading.Thread running
            the fade: call its join() to wait for the fade to finish.

        Raises:
            TypeError: No band was given.
            RuntimeError: The deck is empty, or its position or a knob's
                position isn't known yet.
            ValueError: A setting is outside 0.0 to 4.0, or seconds is below
                0 or past the end of the track. Nothing is sent.
        """
        ends = {
            band: value
            for band, value in zip(_BANDS, (low, mid, high))
            if value is not None
        }
        if not ends:
            raise TypeError("fade_eq_until needs at least one of low, mid and high")
        for band, value in ends.items():
            if not _EQ_MIN <= value <= _EQ_MAX:
                raise ValueError(
                    f"{band} must be from {_EQ_MIN} to {_EQ_MAX}, got {value!r}"
                )
        knobs = [
            (
                f"{band} EQ knob",
                getattr(self, f"eq_{band}"),
                end,
                getattr(self._commands, f"eq_{band}").set,
            )
            for band, end in ends.items()
        ]
        return self._start_eq_fade(seconds, knobs, wait)

    @property
    def eq_low(self):
        """Where the deck's low EQ knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the lows unchanged.
            None if unknown.
        """
        return self._readings.eq_low

    @property
    def eq_mid(self):
        """Where the deck's mid EQ knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the mids unchanged.
            None if unknown.
        """
        return self._readings.eq_mid

    @property
    def eq_high(self):
        """Where the deck's high EQ knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the highs unchanged.
            None if unknown.
        """
        return self._readings.eq_high

    def kill_eq(self, band, enabled=True):
        """Cut one EQ band completely, or bring it back.

        The band's knob stays where it is. Doesn't wait for Mixxx to confirm.

        Args:
            band: "low", "mid" or "high".
            enabled: True to cut the band, False to bring it back.

        Raises:
            ValueError: band isn't one of those.
        """
        _check_band(band)
        getattr(self._commands, f"kill_{band}").set(enabled)

    def is_eq_killed(self, band):
        """Whether one EQ band is cut by its kill switch.

        Args:
            band: "low", "mid" or "high".

        Returns:
            True if the band is cut, False if not. None if unknown.

        Raises:
            ValueError: band isn't one of those.
        """
        _check_band(band)
        return getattr(self._readings, f"is_{band}_killed")

    def set_filter(self, position):
        """Turn the deck's filter knob.

        Does nothing while the filter is switched off. Doesn't wait for Mixxx
        to confirm.

        Args:
            position: From 0.0 to 1.0. 0.5 leaves the sound unchanged, lower
                removes the highs and higher removes the bass.

        Raises:
            ValueError: position is outside 0.0 to 1.0.
        """
        self._commands.filter.set(position)

    def fade_filter_until(self, end, seconds, wait=True):
        """Sweep the deck's filter knob to end as the track plays.

        Starts from wherever the knob is now and moves it along with the
        deck's position, so it reaches end as the deck reaches seconds, at any
        speed. Jumps are handled like fade_until. If the deck is already at or past seconds, the
        knob jumps straight to end. Does nothing audible while the filter is
        switched off.

        By default, blocks until the deck reaches seconds, so it keeps waiting
        while the deck is paused. With wait=False, the sweep runs in the
        background instead, so other fades can run alongside it. Doesn't wait
        for Mixxx to confirm.

        Args:
            end: Knob position to sweep to, from 0.0 to 1.0. 0.5 leaves the
                sound unchanged, lower removes the highs and higher removes
                the bass.
            seconds: Position in the track, in track-time seconds, where the
                sweep ends, such as a hotcue's position.
            wait: True to block until the sweep is done, False to return
                straight away.

        Returns:
            None when wait is True. Otherwise the threading.Thread running
            the sweep: call its join() to wait for the sweep to finish.

        Raises:
            RuntimeError: The deck is empty, or its position or filter knob
                position isn't known yet.
            ValueError: end is outside 0.0 to 1.0, or seconds is below 0 or
                past the end of the track. Nothing is sent.
        """
        if not 0.0 <= end <= 1.0:
            raise ValueError(f"end must be from 0.0 to 1.0, got {end!r}")
        knobs = [("filter knob", self.filter, end, self.set_filter)]
        return self._start_eq_fade(seconds, knobs, wait)

    def _start_eq_fade(self, seconds, knobs, wait):
        # knobs: (name, start, end, set) for each knob, ends already checked
        begin = self.position
        if begin is None:
            raise RuntimeError(f"deck {self._deck} has no track to fade along")
        if not 0 <= seconds <= self.length:
            raise ValueError(
                f"seconds must be from 0 to {self.length}, the length of "
                f"{self._describe()}, "
                f"got {seconds!r}"
            )
        for name, start, _, _ in knobs:
            if start is None:
                raise RuntimeError(f"deck {self._deck}'s {name} position isn't known yet")

        knobs = [(start, end, set_value) for _, start, end, set_value in knobs]
        if wait:
            self._fade_eq(begin, seconds, knobs)
            return None
        thread = threading.Thread(
            target=self._fade_eq, args=(begin, seconds, knobs), daemon=True
        )
        thread.start()
        return thread

    def _fade_eq(self, begin, seconds, knobs):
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

    @property
    def filter(self):
        """Where the deck's filter knob is set.

        Returns:
            A float from 0.0 to 1.0, where 0.5 leaves the sound unchanged.
            None if unknown.
        """
        return self._readings.filter

    def enable_filter(self, enabled=True):
        """Switch the deck's filter on or off, without moving its knob.

        The filter is normally on. While it is off, the filter knob does
        nothing. Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to switch the filter on, False to switch it off.
        """
        self._commands.filter_enabled.set(enabled)

    @property
    def is_filter_enabled(self):
        """Whether the deck's filter is on: True or False. None if unknown."""
        return self._readings.is_filter_enabled
