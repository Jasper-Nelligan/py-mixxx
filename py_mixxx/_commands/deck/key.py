from ..._controls import Reading, Trigger

COMMANDS = dict(
    sync_key=Trigger("sync_key", note=102),
    reset_key=Trigger("reset_key", note=103),
)

READINGS = dict(
    # Mixxx's key numbers: 0 unknown, 1-12 C to B major, 13-24 C to B minor
    key=Reading("key", "small_integer", note=0x58),
    file_key=Reading("file_key", "small_integer", note=0x59),
)


class Key:
    """Deck methods for the deck's musical key, and matching it to other decks."""

    def sync_key(self):
        """Change this deck's key to match another deck's.

        Both tracks need a key, from Mixxx's analysis or the file's tags, or
        Mixxx ignores it. Mixxx may pick a compatible key rather than the
        same one. Large shifts can sound unnatural. Use reset_key to undo it.
        Doesn't wait for Mixxx to confirm.
        """
        self._commands.sync_key.fire()

    def reset_key(self):
        """Return the deck to its track's original key.

        Doesn't wait for Mixxx to confirm.
        """
        self._commands.reset_key.fire()

    @property
    def key(self):
        """The key the deck plays in now, after any change to its pitch.

        Mixxx's own key number, so you can turn it into whichever notation you
        like (note names, Lancelot, Open Key and so on).

        Returns:
            An int: 0 if the track has no key, 1 to 12 for C, C#/Db, D, D#/Eb,
            E, F, F#/Gb, G, G#/Ab, A, A#/Bb and B major, or 13 to 24 for the
            same notes in minor (13 is C minor, 22 is A minor, 24 is B minor).
            None if unknown.
        """
        return self._readings.key

    @property
    def file_key(self):
        """The track's original key, from Mixxx's analysis or the file's tags.

        Returns:
            An int numbered as for key: 0 if the track has no key, 1 to 12 for
            C to B major, 13 to 24 for C to B minor. None if unknown.
        """
        return self._readings.file_key
