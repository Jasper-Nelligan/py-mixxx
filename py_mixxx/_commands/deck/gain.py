from ..._controls import Range, Reading

COMMANDS = dict(
    gain=Range("pregain", 0.0, 4.0, cc=9),
)

READINGS = dict(
    gain=Reading("pregain", "range", cc=0x2E, lsb=0x4E, minimum=0.0, maximum=4.0),
    is_clipping=Reading("peak_indicator", "switch", note=0x2A),
)


class Gain:
    """Deck methods for the deck's gain knob and clipping warning."""

    def set_gain(self, gain):
        """Turn the deck's gain knob, to match the loudness of different tracks.

        Gain boosts or cuts the deck's sound before the EQ and channel fader.
        High values can make the deck clip and distort; is_clipping warns when
        it does. Doesn't wait for Mixxx to confirm.

        Args:
            gain: From 0.0 (silent) to 4.0, where 1.0 leaves the sound
                unchanged.

        Raises:
            ValueError: gain is outside 0.0 to 4.0.
        """
        self._commands.gain.set(gain)

    @property
    def gain(self):
        """Where the deck's gain knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the sound unchanged.
            None if unknown.
        """
        return self._readings.gain

    @property
    def is_clipping(self):
        """Whether the deck is clipping right now: True or False.

        Turns on and off with the music, so a single read can miss it. Lower
        the gain if it keeps turning on.

        Returns:
            True while the deck is clipping, False otherwise. None if unknown.
        """
        return self._readings.is_clipping
