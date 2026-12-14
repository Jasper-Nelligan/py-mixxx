import threading
import time

from ..._controls import Fader, Reading, Switch

# How often fade_until checks the deck's position, in seconds
_FADE_STEP = 0.02
# Track-time seconds the deck may move beyond what its speed allows before
# fade_until takes it as a jump. Covers uneven reports and speed changes.
_LEAP_SLACK = 0.5
# Seconds after fade_until begins in which a jump forward is taken as one that
# Mixxx hadn't reported yet. Its next report or two, about 70 ms apart, show it.
_STALE_WINDOW = 0.25

COMMANDS = dict(
    volume=Fader("volume", cc=8),
    mute=Switch("mute", note=24),
)

READINGS = dict(
    volume=Reading("volume", "fader", cc=0x2C, lsb=0x4C),
    level=Reading("vu_meter", "fraction", cc=0x2D, lsb=0x4D),
    is_muted=Reading("mute", "switch", note=0x29),
)


class Volume:
    """Deck methods for the deck's channel fader, mute button and level meter."""

    def set_volume(self, position):
        """Move the deck's channel fader, to fade the deck in or out.

        The position is where the fader sits on screen. The fader follows a
        curve, so halfway doesn't necessarily sound half as loud. The
        crossfader can also silence the deck, unless its orientation is
        "center". Doesn't wait for Mixxx to confirm.

        Args:
            position: From 0.0 (silent) to 1.0 (full).

        Raises:
            ValueError: position is outside 0.0 to 1.0.
        """
        self._commands.volume.set(position)

    def fade_until(self, end, seconds, wait=True):
        """Fade the deck's channel fader to end as the track plays.

        Starts from wherever the fader is now and moves it along with the
        deck's position so it reaches end as the deck reaches seconds.
        Because it follows the track rather than the clock, the fade lands on
        time at any speed, and when the speed changes partway through. Mixxx
        reports the position about 15 times a second, so the fader moves that
        often.

        If the deck jumps back, the fader holds where it is until the deck
        catches up. If it jumps forward, the fader skips ahead with it. The
        exception is a jump made just before the fade that Mixxx hadn't
        reported yet: a jump forward in the fade's first 0.25 seconds is taken
        as one, and the fade runs from the fader's current position over what
        is left, rather than leaping ahead. If the deck is already at or past
        seconds, the fader jumps straight to end.

        By default, blocks until the deck reaches seconds, so it keeps waiting
        while the deck is paused. With wait=False, the fade runs in the
        background instead, so other fades can run alongside it. Doesn't wait
        for Mixxx to confirm.

        Args:
            end: Fader position to fade to, from 0.0 (silent) to 1.0 (full).
            seconds: Position in the track, in track-time seconds, where the
                fade ends, such as a hotcue's position.
            wait: True to block until the fade is done, False to return
                straight away.

        Returns:
            None when wait is True. Otherwise the threading.Thread running
            the fade: call its join() to wait for the fade to finish.

        Raises:
            RuntimeError: The deck is empty, or its position or fader
                position isn't known yet.
            ValueError: end is outside 0.0 to 1.0, or seconds is below 0 or
                past the end of the track. Nothing is sent.
        """
        if not 0.0 <= end <= 1.0:
            raise ValueError(f"end must be from 0.0 to 1.0, got {end!r}")
        begin = self.position
        if begin is None:
            raise RuntimeError(f"deck {self._deck} has no track to fade along")
        if not 0 <= seconds <= self.length:
            raise ValueError(
                f"seconds must be from 0 to {self.length}, the length of "
                f"{self._describe()}, "
                f"got {seconds!r}"
            )
        start = self.volume
        if start is None:
            raise RuntimeError(f"deck {self._deck}'s fader position isn't known yet")

        if wait:
            self._fade_volume(begin, start, end, seconds)
            return None
        thread = threading.Thread(
            target=self._fade_volume, args=(begin, start, end, seconds), daemon=True
        )
        thread.start()
        return thread

    def _fade_volume(self, begin, start, end, seconds):
        sent = start
        # Only ever moves forward, so a jump back holds the fader
        progress = 0.0
        position = last_position = begin
        started = last_time = time.monotonic()
        while position is None or position < seconds:
            if position is not None:
                now = time.monotonic()
                if (
                    now - started <= _STALE_WINDOW
                    and position - last_position > self._most_played(now - last_time)
                ):
                    # The fade began on a position from before a jump that
                    # Mixxx hadn't reported yet: fade from here instead.
                    begin, start, progress = position, sent, 0.0
                last_position, last_time = position, now
                progress = max(progress, (position - begin) / (seconds - begin))
                volume = start + (end - start) * progress
                if volume != sent:
                    self.set_volume(volume)
                    sent = volume
            time.sleep(_FADE_STEP)
            position = self.position
        self.set_volume(end)

    def _most_played(self, elapsed):
        # The furthest the deck can play in elapsed seconds without jumping
        return elapsed * max(self.speed or 1.0, 1.0) + _LEAP_SLACK

    @property
    def volume(self):
        """Where the deck's channel fader is, as drawn on screen.

        Returns:
            A float from 0.0 (silent) to 1.0 (full). None if unknown.
        """
        return self._readings.volume

    def mute(self, enabled=True):
        """Silence the deck, or bring its sound back.

        The fader stays where it is, and the track keeps playing while muted.
        Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to mute the deck, False to unmute it.
        """
        self._commands.mute.set(enabled)

    @property
    def is_muted(self):
        """Whether the deck is muted: True or False. None if unknown."""
        return self._readings.is_muted

    @property
    def level(self):
        """How loud the deck is right now, as shown on its level meter.

        Changes many times a second while the deck plays, and is 0.0 when it
        is silent.

        Returns:
            A float from 0.0 to 1.0. None if unknown.
        """
        return self._readings.level
