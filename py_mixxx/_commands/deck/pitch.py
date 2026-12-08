from ..._controls import Range, Reading

_MIN_PITCH, _MAX_PITCH = -3.0, 3.0

COMMANDS = dict(
    pitch_adjust=Range("pitch_adjust", _MIN_PITCH, _MAX_PITCH, cc=19),
)

READINGS = dict(
    # pitch_adjust can go past -3..3; the mapping clamps it to the knob's ends.
    pitch_adjust=Reading(
        "pitch_adjust",
        "range",
        cc=0x0C,
        lsb=0x68,
        minimum=_MIN_PITCH,
        maximum=_MAX_PITCH,
    ),
)


class Pitch:
    """Deck methods for the deck's pitch knob, which changes key but not speed."""

    def set_pitch_adjust(self, semitones):
        """Raise or lower the deck's pitch without changing its speed.

        Adds to any pitch change from the Tempo slider while key lock is off.
        Large changes can sound unnatural. The deck's key properties give the
        resulting key. Doesn't wait for Mixxx to confirm.

        Args:
            semitones: From -3.0 to 3.0, where 0 leaves the pitch unchanged.

        Raises:
            ValueError: semitones is outside -3.0 to 3.0.
        """
        self._commands.pitch_adjust.set(semitones)

    @property
    def pitch_adjust(self):
        """How far the deck's pitch knob shifts its pitch, in semitones.

        If Mixxx shifts the pitch past -3.0 or 3.0, this reads -3.0 or 3.0.

        Returns:
            A float from -3.0 to 3.0, where 0 leaves the pitch unchanged. None
            if unknown.
        """
        return self._readings.pitch_adjust
