from ..._controls import Reading, Trigger

# Mixxx's status values, in order
_STATUSES = ("off", "starting", "recording")

COMMANDS = dict(
    toggle=Trigger("toggle_recording", note=18),
)

READINGS = dict(
    status=Reading("status", "small_integer", note=0x23),
)


class MixRecording:
    """Recording methods for recording the main mix to a file."""

    _TIMEOUT = 5.0

    def start_recording(self):
        """Start recording the main mix, unless it is already recording.

        Waits for Mixxx to report that it is starting or recording.

        Raises:
            TimeoutError: Mixxx doesn't report it within five seconds.
        """
        if self.recording_status in ("starting", "recording"):
            return
        self._commands.toggle.fire()
        self._connection.wait(
            lambda: self.recording_status in ("starting", "recording"),
            self._TIMEOUT,
            "Mixxx to start recording",
        )

    def stop_recording(self):
        """Stop recording, unless it isn't recording.

        Waits for Mixxx to report that it has stopped.

        Raises:
            TimeoutError: Mixxx doesn't report it within five seconds.
        """
        if self.recording_status not in ("starting", "recording"):
            return
        self._commands.toggle.fire()
        self._connection.wait(
            lambda: self.recording_status == "off",
            self._TIMEOUT,
            "Mixxx to stop recording",
        )

    @property
    def recording_status(self):
        """"off", "starting" or "recording". None if unknown."""
        value = self._readings.status
        if value is None or not 0 <= value < len(_STATUSES):
            return None
        return _STATUSES[value]
