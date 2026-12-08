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

_MAJOR = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
_MINOR = ("Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm")
KEY_NAMES = _MAJOR + _MINOR  # key number N is KEY_NAMES[N - 1]


def key_name(number):
    """The name of one of Mixxx's key numbers, or None for 0 (unknown) or None."""
    if number is None or not 1 <= number <= len(KEY_NAMES):
        return None
    return KEY_NAMES[number - 1]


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

        Returns:
            The key's name: "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab",
            "A", "Bb" or "B" for a major key, or the same followed by "m" for
            a minor key, such as "Am" (with "C#m" and "G#m" for those two
            minor keys). None if unknown, or if the track has no key.
        """
        return key_name(self._readings.key)

    @property
    def file_key(self):
        """The track's original key, from Mixxx's analysis or the file's tags.

        Returns:
            The key's name, written as for key. None if unknown, or if the
            track has no key.
        """
        return key_name(self._readings.file_key)
