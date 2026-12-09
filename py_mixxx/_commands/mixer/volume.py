from ..._controls import Range, Reading

COMMANDS = dict(
    volume=Range("gain", 0.0, 5.0, cc=1),
)

READINGS = dict(
    volume=Reading("gain", "range", cc=0x02, lsb=0x42, minimum=0.0, maximum=5.0),
    level=Reading("vu_meter", "fraction", cc=0x03, lsb=0x43, group="[Main]"),
    is_clipping=Reading("peak_indicator", "switch", note=0x22, group="[Main]"),
)


class Volume:
    """Mixer methods for the main volume knob, level meter and clipping warning."""

    def set_volume(self, volume):
        """Turn the main volume knob, to set the loudness of the whole mix.

        Applies after the decks are mixed together. To match the loudness of
        different tracks, use Deck.set_gain() instead. Turning this down
        doesn't fix distortion that already happens on a deck. Doesn't wait
        for Mixxx to confirm.

        Args:
            volume: From 0.0 (silent) to 5.0, where 1.0 leaves the mix
                unchanged. This is a different scale from Deck.set_volume().

        Raises:
            ValueError: volume is outside 0.0 to 5.0.
        """
        self._commands.volume.set(volume)

    @property
    def volume(self):
        """Where the main volume knob is set.

        Returns:
            A float from 0.0 to 5.0, where 1.0 leaves the mix unchanged. None
            if unknown.
        """
        return self._readings.volume

    @property
    def level(self):
        """How loud the whole mix is right now, as shown on the main level meter.

        Returns:
            A float from 0.0 (silent) to 1.0 (full scale). None if unknown.
        """
        return self._readings.level

    @property
    def is_clipping(self):
        """Whether the whole mix is clipping right now.

        Turns on and off with the music, so a single read can miss it. Lower
        the main volume, or the gain of the loudest deck, if it keeps turning
        on.

        Returns:
            True while the mix is clipping, False otherwise. None if unknown.
        """
        return self._readings.is_clipping
