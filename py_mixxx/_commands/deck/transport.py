from ..._controls import Reading, Switch

COMMANDS = dict(
    play=Switch("play", note=1),
    sync=Switch("sync_enabled", note=7),
)

READINGS = dict(
    is_playing=Reading("play", "switch", note=0x21),
    is_synced=Reading("sync_enabled", "switch", note=0x23),
)


class Transport:
    """Deck methods for playing, pausing and tempo sync."""

    def play(self):
        """Start playing. Doesn't wait for Mixxx to confirm."""
        self._commands.play.on()

    def pause(self):
        """Pause. Doesn't wait for Mixxx to confirm."""
        self._commands.play.off()

    # TODO is this beat sync? Should rename it if it is
    def sync(self, enabled=True):
        """Turn tempo sync on or off. Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to turn sync on, False to turn it off.
        """
        self._commands.sync.set(enabled)

    @property
    def is_playing(self):
        """True or False. None if unknown."""
        return self._readings.is_playing

    @property
    def is_synced(self):
        """Whether tempo sync is on: True or False. None if unknown."""
        return self._readings.is_synced
