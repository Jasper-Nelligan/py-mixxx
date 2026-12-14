from ..._controls import Reading, Switch

COMMANDS = dict(
    quantize=Switch("quantize", note=20),
)

READINGS = dict(
    is_quantized=Reading("quantize", "switch", note=0x26),
)


class Quantize:
    """Deck methods for quantize, Mixxx's snapping to the beat."""

    def quantize(self, enabled=True):
        """Turn quantize on or off, so that loops and jumps stay on the beat.

        With quantize on, Mixxx snaps cue and loop points to the beatgrid, so
        it needs a track with a beatgrid to have any effect. Jumps during
        playback also keep the deck's position within the beat, so they may
        not land exactly on the target. create_loop and start_roll turn it on.
        Mixxx keeps the setting between sessions. Doesn't wait for Mixxx to
        confirm.

        Args:
            enabled: True to turn quantize on, False to turn it off.
        """
        self._commands.quantize.set(enabled)

    @property
    def is_quantized(self):
        """Whether quantize is on: True or False. None if unknown."""
        return self._readings.is_quantized
