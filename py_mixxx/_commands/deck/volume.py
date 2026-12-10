import time

from ..._controls import Fader, Reading, Switch

# How often fade_until checks the deck's position, in seconds
_FADE_STEP = 0.02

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

    def fade_until(self, start, end, seconds):
        """Fade the deck's channel fader from start to end as the track plays.

        Jumps the fader to start, then moves it along with the deck's
        position so it reaches end as the deck reaches seconds. Because it
        follows the track rather than the clock, the fade lands on time at
        any speed, and when the speed changes partway through. Mixxx reports
        the position about 15 times a second, so the fader moves that often.

        If the deck jumps back, the fader holds where it is until the deck
        catches up. If the deck is already at or past seconds, the fader
        jumps straight to end.

        Blocks until the deck reaches seconds, so it keeps waiting while the
        deck is paused. Doesn't wait for Mixxx to confirm.

        Args:
            start: Fader position to fade from, from 0.0 (silent) to 1.0 (full).
            end: Fader position to fade to, from 0.0 to 1.0.
            seconds: Position in the track, in track-time seconds, where the
                fade ends, such as a hotcue's position.

        Raises:
            RuntimeError: The deck is empty, or its position isn't known yet.
            ValueError: start or end is outside 0.0 to 1.0, or seconds is
                below 0 or past the end of the track. Nothing is sent.
        """
        if not 0.0 <= start <= 1.0:
            raise ValueError(f"start must be from 0.0 to 1.0, got {start!r}")
        if not 0.0 <= end <= 1.0:
            raise ValueError(f"end must be from 0.0 to 1.0, got {end!r}")
        begin = self.position
        if begin is None:
            raise RuntimeError(f"deck {self._deck} has no track to fade along")
        if not 0 <= seconds <= self.length:
            raise ValueError(
                f"seconds must be from 0 to {self.length}, the track's length, "
                f"got {seconds!r}"
            )

        self.set_volume(start)
        sent = start
        # Only ever moves forward, so a jump back holds the fader
        progress = 0.0
        position = begin
        while position is None or position < seconds:
            if position is not None:
                progress = max(progress, (position - begin) / (seconds - begin))
                volume = start + (end - start) * progress
                if volume != sent:
                    self.set_volume(volume)
                    sent = volume
            time.sleep(_FADE_STEP)
            position = self.position
        self.set_volume(end)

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
