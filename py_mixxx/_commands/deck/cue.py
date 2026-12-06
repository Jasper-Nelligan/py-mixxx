from ..._controls import Reading, Trigger

COMMANDS = dict(
    cue_set=Trigger("cue_set", note=15),
    cue_goto=Trigger("cue_goto", note=16),
    cue_gotoandplay=Trigger("cue_gotoandplay", note=17),
    cue_gotoandstop=Trigger("cue_gotoandstop", note=18),
)

READINGS = dict(
    cue=Reading("cue_point", "track_time", cc=0x17, mid=0x37, lsb=0x57),
)


class Cue:
    """Deck methods for the main cue point.

    The main cue is separate from the hotcues, so it doesn't use up a hotcue
    slot. Each track has one.
    """

    def set_cue(self):
        """Set the main cue point at the current position.

        Replaces the previous main cue. With quantize on, Mixxx snaps it to the
        beatgrid. Doesn't wait for Mixxx to confirm.

        Raises:
            RuntimeError: The deck is empty.
        """
        if not self.is_loaded:
            raise RuntimeError(f"deck {self._deck} has no track to set a cue in")
        self._commands.cue_set.fire()

    def jump_to_cue(self, play=None):
        """Jump to the main cue point.

        Does nothing if no main cue is set. With quantize on and the deck
        playing, Mixxx keeps the position within the beat, so the jump may not
        land exactly on the cue. Doesn't wait for Mixxx to confirm.

        Args:
            play: None to keep the deck playing or paused as it is, True to
                play from the cue, or False to stop at it.
        """
        if play is None:
            self._commands.cue_goto.fire()
        elif play:
            self._commands.cue_gotoandplay.fire()
        else:
            self._commands.cue_gotoandstop.fire()

    @property
    def cue(self):
        """Seconds from the start of the track to the main cue point.

        These are track-time seconds, like position, to a hundredth of a
        second.

        Returns:
            The cue's position as a float, or None if no cue is set, the deck
            is empty, or it is unknown.
        """
        if not self.is_loaded:
            return None
        return self._readings.cue
