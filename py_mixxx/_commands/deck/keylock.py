from ..._controls import Reading, Switch

COMMANDS = dict(
    keylock=Switch("keylock", note=23),
)

READINGS = dict(
    is_key_locked=Reading("keylock", "switch", note=0x28),
)


class KeyLock:
    """Deck methods for key lock, which keeps a track's key when its speed changes."""

    def key_lock(self, enabled=True):
        """Turn key lock on or off, so that the key stays the same at any speed.

        With key lock off, the pitch rises and falls with the speed, as with
        a record. Large speed changes with it on can sound distorted. Doesn't
        wait for Mixxx to confirm.

        Args:
            enabled: True to turn key lock on, False to turn it off.
        """
        self._commands.keylock.set(enabled)

    @property
    def is_key_locked(self):
        """Whether key lock is on: True or False. None if unknown."""
        return self._readings.is_key_locked
