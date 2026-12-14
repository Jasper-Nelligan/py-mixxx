from ..._controls import Reading

COMMANDS = {}

READINGS = dict(
    # beat_active is 1 going forward and 2 in reverse; both arrive as on.
    is_on_beat=Reading("beat_active", "switch", note=0x24),
    beat_distance=Reading("beat_distance", "fraction", cc=0x13, lsb=0x33),
)


class Beats:
    """Deck methods for where the deck is relative to its beats."""

    @property
    def _is_on_beat(self):
        """Whether the deck is at a beat, playing forward or in reverse.

        Turns on at each beat and stays on for the first 20% of the gap to the
        next one. It can turn off early if the playback direction changes, and
        short loops shorten it. Needs a track with a beatgrid. Arrives over
        MIDI, so it lags the audio a little. Private because a single reading
        is too brief to use on its own; wait_beats is built on it.

        Returns:
            True or False. None if unknown.
        """
        return self._readings.is_on_beat

    @property
    def beat_distance(self):
        """How far the deck is from its previous beat towards its next one.

        Climbs during forward playback and wraps back to 0.0 at each beat.
        Needs a track with a beatgrid. Arrives over MIDI, so it lags the audio
        a little.

        Returns:
            A float from 0.0 (at the previous beat) to 1.0 (at the next beat),
            or None if unknown or the deck is empty.
        """
        if not self.is_loaded:
            return None
        return self._readings.beat_distance

    def beat_offset(self, other):
        """How far this deck's beats are from another deck's, in beats.

        Allows for beat_distance wrapping around, so distances of 0.98 and 0.02
        are 0.04 of a beat apart, not 0.96.

        Args:
            other: The Deck to compare with.

        Returns:
            A float from -0.5 up to, but not including, 0.5. Positive when this
            deck is further through its beat than the other one. None if
            either deck's beat_distance is None.
        """
        mine, theirs = self.beat_distance, other.beat_distance
        if mine is None or theirs is None:
            return None
        return (mine - theirs + 0.5) % 1.0 - 0.5

    def wait_beats(self, beats=1, timeout=None):
        """Block until the deck has played this many more beats.

        Counts beats as the deck reaches them, so it returns on a beat: with
        beats=1 it returns at the next beat, with beats=4 at the fourth. A
        beat already under way when this is called doesn't count. Timing over
        MIDI has some delay and jitter, so this returns a little after the
        beat is heard.

        Args:
            beats: How many beats to wait for, a whole number of at least 1.
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused, empty or has no beatgrid.

        Raises:
            ValueError: beats isn't a whole number of at least 1.
            TimeoutError: The timeout runs out.
        """
        if isinstance(beats, bool) or not isinstance(beats, int) or beats < 1:
            raise ValueError(f"beats must be a whole number of at least 1, got {beats!r}")
        seen_off = False
        reached = 0

        def done():
            nonlocal seen_off, reached
            if not self._is_on_beat:
                seen_off = True
            elif seen_off:
                seen_off = False
                reached += 1
            return reached >= beats

        what = "a beat" if beats == 1 else f"{beats} beats"
        self._connection.wait(done, timeout, f"{self._describe()} to reach {what}")
