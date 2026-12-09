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

    def start(self):
        """Start recording the main mix to a file.

        Does nothing if Mixxx is already recording. Set the file's folder and
        format in Mixxx under Preferences -> Recording. Waits for Mixxx to
        confirm that it is starting.

        Raises:
            TimeoutError: Mixxx doesn't start recording within five seconds,
                for example because it can't write to the folder.
        """
        if self.is_active:
            return
        self._commands.toggle.fire()
        self._connection.wait(
            lambda: self.is_active, self._TIMEOUT, "Mixxx to start recording"
        )

    def stop(self):
        """Stop recording the main mix, and finish the file.

        Does nothing if Mixxx isn't recording. Waits for Mixxx to confirm that
        it has stopped.

        Raises:
            TimeoutError: Mixxx doesn't stop recording within five seconds.
        """
        if not self.is_active:
            return
        self._commands.toggle.fire()
        self._connection.wait(
            lambda: self.status == "off", self._TIMEOUT, "Mixxx to stop recording"
        )

    @property
    def status(self):
        """Whether Mixxx is recording the main mix.

        Returns:
            "off", "starting" (getting ready to record), or "recording". None if
            unknown.
        """
        value = self._readings.status
        if value is None or not 0 <= value < len(_STATUSES):
            return None
        return _STATUSES[value]

    @property
    def is_active(self):
        """Whether Mixxx is recording or starting to record.

        Returns:
            True if status is "starting" or "recording", False if it is "off".
            None if unknown.
        """
        status = self.status
        return None if status is None else status != "off"
