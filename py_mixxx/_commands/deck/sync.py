from ..._controls import Reading, Switch, Trigger

COMMANDS = dict(
    sync_lock=Switch("sync_enabled", note=7),
    beatsync=Trigger("beatsync", note=21),
    sync_leader=Switch("sync_leader", note=22),
)

READINGS = dict(
    is_sync_locked=Reading("sync_enabled", "switch", note=0x23),
    # sync_leader is 1 for a leader the user chose and 2 for one Mixxx chose;
    # both arrive as on.
    is_sync_leader=Reading("sync_leader", "switch", note=0x27),
)


class Sync:
    """Deck methods for matching tempo with other decks."""

    def beat_sync(self):
        """Match this deck's tempo to another deck's, once.

        Lines up the beats too if quantize is on for this deck. Both tracks
        need a beatgrid, or Mixxx ignores it. Mixxx picks the deck to match,
        preferring the sync leader. Later tempo changes on the other deck
        aren't followed; use sync_lock for that. When the tempos are far
        apart, it can push the speed past the Tempo slider's range. Doesn't
        wait for Mixxx to confirm.
        """
        self._commands.beatsync.fire()

    def sync_leader(self, enabled=True):
        """Make this deck the sync leader that other decks follow, or stop it.

        Mixxx treats the choice as a preference and can move the leader to
        another deck. Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to make this deck the leader, False to clear it.
        """
        self._commands.sync_leader.set(enabled)

    @property
    def is_sync_leader(self):
        """Whether this deck is the sync leader: True or False. None if unknown.

        True whether the deck was chosen with sync_leader or by Mixxx.
        """
        return self._readings.is_sync_leader

    def sync_lock(self, enabled=True):
        """Turn sync lock on or off.

        While on, the deck keeps following the sync leader's tempo, and its
        beats if quantize is on, unlike beat_sync, which matches once. When
        the tempos are far apart, it can push the speed past the Tempo
        slider's range. Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to turn sync lock on, False to turn it off.
        """
        self._commands.sync_lock.set(enabled)

    @property
    def is_sync_locked(self):
        """Whether sync lock is on: True or False. None if unknown."""
        return self._readings.is_sync_locked
