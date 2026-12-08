from ..._controls import Reading, Switch

COMMANDS = dict(
    play=Switch("play", note=1),
)

READINGS = dict(
    is_playing=Reading("play", "switch", note=0x21),
)


class Transport:
    """Deck methods for playing and pausing."""

    def play(self):
        """Start playing. Doesn't wait for Mixxx to confirm."""
        self._commands.play.on()

    def pause(self):
        """Pause. Doesn't wait for Mixxx to confirm."""
        self._commands.play.off()

    @property
    def is_playing(self):
        """True or False. None if unknown."""
        return self._readings.is_playing

