import time

from ..._controls import Fader, Reading, Switch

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

    def fade(self, start, end, duration):
        """Fade the deck's channel fader smoothly from start to end.

        Jumps the fader to start, then moves it in small even steps so it
        reaches end after duration seconds. A shorter duration fades faster.
        Blocks until the fade is done. Doesn't wait for Mixxx to confirm.

        Args:
            start: Fader position to fade from, from 0.0 (silent) to 1.0 (full).
            end: Fader position to fade to, from 0.0 to 1.0.
            duration: How long the fade takes, in seconds. 0 jumps straight
                to end.

        Raises:
            ValueError: start or end is outside 0.0 to 1.0, or duration is
                negative. Nothing is sent.
        """
        if not 0.0 <= start <= 1.0:
            raise ValueError(f"start must be from 0.0 to 1.0, got {start!r}")
        if not 0.0 <= end <= 1.0:
            raise ValueError(f"end must be from 0.0 to 1.0, got {end!r}")
        if duration < 0:
            raise ValueError(f"duration must be 0 or more, got {duration!r}")

        # How often fade moves the fader, in seconds
        steps = max(1, round(duration / 0.02))
        began = time.monotonic()
        self.set_volume(start)

        # Each step sleeps until its own time, measured from
        # when the fade began
        for step in range(1, steps + 1):
            time.sleep(max(0.0, began + duration * step / steps - time.monotonic()))
            self.set_volume(start + (end - start) * step / steps)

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
