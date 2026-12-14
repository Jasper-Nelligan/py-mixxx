import math

from ..._controls import Hundredths, Range, Reading

# Mixxx's limits for rateRange
_MIN_TEMPO_RANGE = 0.01
_MAX_TEMPO_RANGE = 4.0

COMMANDS = dict(
    tempo_slider=Range("rate", -1.0, 1.0, cc=1),
    tempo_range=Hundredths("rateRange", cc=2, mid=3, lsb=4),
    bpm=Hundredths("bpm", cc=5, mid=6, lsb=7),
)

READINGS = dict(
    bpm=Reading("bpm", "hundredths", cc=0x14, mid=0x34, lsb=0x54),
    # rate can go past -1..1 (after setting bpm, or with sync); the mapping
    # clamps it to the slider's ends.
    tempo_slider=Reading(
        "rate", "range", cc=0x28, lsb=0x48, minimum=-1.0, maximum=1.0
    ),
    tempo_range=Reading("rateRange", "hundredths", cc=0x29, mid=0x49, lsb=0x69),
    file_bpm=Reading("file_bpm", "hundredths", cc=0x2A, mid=0x4A, lsb=0x6A),
    speed=Reading("rate_ratio", "ratio", cc=0x2B, mid=0x4B, lsb=0x6B),
)


class Tempo:
    """Deck methods for the deck's speed: the Tempo slider and its BPM."""

    def set_tempo_slider(self, position):
        """Move the deck's Tempo slider to speed the track up or slow it down.

        0 plays at the original speed. The ends change the speed by
        tempo_range, so with a range of 0.08 a full slider is 8% faster or
        slower. Which end speeds up depends on the user's Mixxx setting, so
        read speed or bpm for the result. If set_bpm or sync put the speed past
        the slider's range, this brings it back inside. Doesn't wait for Mixxx
        to confirm.

        Args:
            position: From -1.0 to 1.0, where 0 is the original speed.

        Raises:
            ValueError: position is outside -1.0 to 1.0.
        """
        self._commands.tempo_slider.set(position)

    @property
    def tempo_slider(self):
        """Where the deck's Tempo slider is, from -1.0 to 1.0.

        set_bpm, beat_sync and sync lock move it too, so read it back rather
        than assuming where it was left. When they push the speed past the
        slider's range, this reads -1.0 or 1.0; speed gives the real speed.

        Returns:
            A float from -1.0 to 1.0, where 0 is the original speed. None if
            unknown.
        """
        return self._readings.tempo_slider

    def set_tempo_range(self, fraction):
        """Set how far the Tempo slider's ends change the speed.

        The range belongs to the deck, not the track, so it stays when another
        track loads. Changing it doesn't move the slider, so the speed changes
        unless the slider is at 0. Doesn't wait for Mixxx to confirm.

        Args:
            fraction: From 0.01 to 4.0, rounded to hundredths. 0.08 lets the
                slider change the speed by up to 8%.

        Raises:
            ValueError: fraction is outside 0.01 to 4.0.
        """
        if not _MIN_TEMPO_RANGE <= fraction <= _MAX_TEMPO_RANGE:
            raise ValueError(
                f"fraction must be from {_MIN_TEMPO_RANGE} to {_MAX_TEMPO_RANGE}, "
                f"got {fraction!r}"
            )
        self._commands.tempo_range.set(fraction)

    def widen_tempo_range(self, bpm, *, minimum=_MIN_TEMPO_RANGE):
        """Widen the Tempo slider's range, if needed, so it can reach a BPM.

        Finds the smallest range, in hundredths, that lets the slider play the
        track at bpm, and is at least minimum. Sets it only if the current
        range is smaller, so a range that already reaches bpm and minimum is
        left alone. As with set_tempo_range, the slider doesn't move, so the
        speed changes unless the slider is at 0. Use it before set_bpm to keep
        bpm inside the slider's range. Doesn't wait for Mixxx to confirm.

        Args:
            bpm: The BPM the slider should be able to reach, above 0.
            minimum: The smallest range to leave the deck with, from 0.01 to
                4.0. 0.1 keeps at least 10% of room either way even when bpm
                is close to file_bpm. Defaults to 0.01, Mixxx's smallest.

        Returns:
            The range the deck needs, from 0.01 to 4.0: the larger of minimum
            and the range that reaches bpm. The deck's range is now at least
            this.

        Raises:
            RuntimeError: The deck is empty, or its track has no BPM.
            ValueError: bpm is 0 or below, or is more than 5 times file_bpm,
                which no range can reach; or minimum is outside 0.01 to 4.0.
        """
        if not _MIN_TEMPO_RANGE <= minimum <= _MAX_TEMPO_RANGE:
            raise ValueError(
                f"minimum must be from {_MIN_TEMPO_RANGE} to {_MAX_TEMPO_RANGE}, "
                f"got {minimum!r}"
            )
        file_bpm = self.file_bpm
        if file_bpm is None:
            raise RuntimeError(f"{self._describe()} has no track with a BPM")
        if bpm <= 0:
            raise ValueError(f"bpm must be above 0, got {bpm!r}")
        # Rounded before ceil, so 132 / 120 needs 0.10 rather than 0.11
        hundredths = math.ceil(round(abs(bpm / file_bpm - 1) * 100, 6))
        needed = max(hundredths, 1) / 100
        if needed > _MAX_TEMPO_RANGE:
            raise ValueError(
                f"{bpm!r} BPM on {self._describe()} needs a tempo range of "
                f"{needed}, past the most Mixxx allows ({_MAX_TEMPO_RANGE})"
            )
        needed = max(needed, minimum)
        current = self.tempo_range
        if current is None or current < needed:
            self._commands.tempo_range.set(needed)
        return needed

    @property
    def tempo_range(self):
        """How far the Tempo slider's ends change the speed, as a fraction.

        Returns:
            A float from 0.01 to 4.0, such as 0.08 for 8%. None if unknown.
        """
        return self._readings.tempo_range

    def set_bpm(self, bpm):
        """Change the deck's speed so that it plays at a BPM.

        Mixxx moves the Tempo slider to match, and goes past the slider's
        range if it has to: tempo_slider then reads its end, and moving the
        slider afterwards brings the speed back inside the range. To stay
        within the range, check first that bpm is from
        file_bpm * (1 - tempo_range) to file_bpm * (1 + tempo_range). Exact to
        0.01 BPM. Doesn't wait for Mixxx to confirm.

        Args:
            bpm: The BPM to play at, above 0.

        Raises:
            RuntimeError: The deck is empty, or its track has no BPM.
            ValueError: bpm is 0 or below, or too large to send.
        """
        if self.file_bpm is None:
            raise RuntimeError(f"{self._describe()} has no track with a BPM")
        if bpm <= 0:
            raise ValueError(f"bpm must be above 0, got {bpm!r}")
        self._commands.bpm.set(bpm)

    @property
    def bpm(self):
        """The deck's current tempo in beats per minute.

        Follows the tempo slider and sync, so two decks that are synced read
        the same. Exact to 0.01 BPM.

        Returns:
            A float, or None if unknown, the deck is empty or the track has no
            BPM.
        """
        if not self.is_loaded:
            return None
        return self._readings.bpm or None

    @property
    def file_bpm(self):
        """The track's original BPM, before any change in speed.

        Exact to 0.01 BPM.

        Returns:
            A float, or None if unknown, the deck is empty or the track has no
            BPM.
        """
        if not self.is_loaded:
            return None
        return self._readings.file_bpm or None

    @property
    def beat_length(self):
        """How long one beat lasts, in track-time seconds.

        Worked out from file_bpm, so it is in the same seconds as position and
        doesn't change with the deck's speed. Add it to a position to find
        the position a beat later.

        Returns:
            A float, or None if unknown, the deck is empty or the track has no
            BPM.
        """
        file_bpm = self.file_bpm
        return None if file_bpm is None else 60.0 / file_bpm

    @property
    def speed(self):
        """How fast the deck plays compared with the track's original speed.

        Unlike tempo_slider, it stays accurate when set_bpm or sync push the
        speed past the slider's range. Exact to 0.00001.

        Returns:
            A float, where 1.0 is the original speed and 1.08 is 8% faster.
            None if unknown.
        """
        return self._readings.speed
