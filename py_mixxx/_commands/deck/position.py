from ..._controls import Range, Reading

# A jump counts as confirmed once the deck reads within a beat plus this many
# seconds of the target. Quantize can move the landing by up to a beat, and the
# deck keeps playing between the jump and Mixxx's report.
_JUMP_SLACK = 0.25
# Seconds to wait for Mixxx to report a jump
_JUMP_TIMEOUT = 2.0

COMMANDS = dict(
    position=Range("playposition", 0.0, 1.0, cc=0),
)

READINGS = dict(
    duration=Reading("duration", "integer", cc=0x15, lsb=0x35),
    length=Reading("track_samples", "track_length", cc=0x16, mid=0x36, lsb=0x56),
    position=Reading("playposition", "fraction", cc=0x11, lsb=0x31),
)


class Position:
    """Deck methods for the track's length and the position in it."""

    def seek(self, seconds):
        """Jump to a position in the track.

        Seconds are in track time. The jump lands within about 1/16000 of
        the track's length of the target. With quantize on and the deck
        playing, Mixxx keeps the position within the beat, so the jump may not
        land exactly on the target. Waits until Mixxx reports the deck near
        the target, so position reads the new place straight after.

        Args:
            seconds: Seconds from the start of the track, from 0 to its length.

        Raises:
            RuntimeError: The deck is empty, or its length isn't known yet.
            ValueError: seconds is below 0 or past the end of the track.
            TimeoutError: Mixxx doesn't report the jump within 2 seconds.
        """
        length = self.length
        if length is None:
            raise RuntimeError(f"deck {self._deck} has no track to seek in")
        if not 0 <= seconds <= length:
            raise ValueError(
                f"seconds must be from 0 to {length}, the length of "
                f"{self._describe()}, "
                f"got {seconds!r}"
            )
        self._commands.position.set(min(seconds / length, 1.0))
        self._wait_for_jump(seconds)

    def _wait_for_jump(self, target):
        # Without this, position still reads the old place for a moment, and
        # anything measured from it, like fade_until, starts from there.
        tolerance = (self.beat_length or 0.0) + _JUMP_SLACK
        self._connection.wait(
            lambda: (p := self.position) is not None and abs(p - target) <= tolerance,
            _JUMP_TIMEOUT,
            f"{self._describe()} to jump to {target} s",
        )

    @property
    def duration(self):
        """Length of the track in whole seconds.

        None if unknown or the deck is empty.
        """
        return self._readings.duration or None

    @property
    def length(self):
        """Length of the track in seconds, to a tenth of a second.

        Worked out from the track's sample count and sample rate. Unlike
        duration, it isn't rounded to whole seconds.

        Returns:
            The length as a float, or None if unknown or the deck is empty.
        """
        return self._readings.length or None

    @property
    def position(self):
        """Seconds from the start of the track.

        These are track-time seconds, so they pass faster or slower than real
        time when the playback rate is changed. Reads 0 in the silence before
        the track starts. Mixxx updates it about 15 times a second while
        playing.

        Returns:
            The position as a float, or None if unknown or the deck is empty.
        """
        fraction, length = self._readings.position, self.length
        if fraction is None or length is None:
            return None
        return fraction * length

    @property
    def time_left(self):
        """Seconds until the end of the track.

        These are track-time seconds, so at a changed playback rate the real
        time left is different.

        Returns:
            The time left as a float, or None if unknown or the deck is empty.
        """
        position = self.position
        return None if position is None else self.length - position

    def wait_until(self, seconds, timeout=None):
        """Pause the script until the deck reaches this position.

        Args:
            seconds: The position to wait for.
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused or empty.

        Raises:
            TimeoutError: The timeout runs out.
        """
        self._connection.wait(
            lambda: (p := self.position) is not None and p >= seconds,
            timeout,
            f"{self._describe()} to reach {seconds} s",
        )

    def wait_until_time_left(self, seconds, timeout=None):
        """Pause the script until the deck has this many seconds or less left.

        Args:
            seconds: The time left to wait for.
            timeout: Seconds to wait. With None, waits for as long as it takes,
                including while the deck is paused or empty.

        Raises:
            TimeoutError: The timeout runs out.
        """
        self._connection.wait(
            lambda: (r := self.time_left) is not None and r <= seconds,
            timeout,
            f"{self._describe()} to have {seconds} s left",
        )
