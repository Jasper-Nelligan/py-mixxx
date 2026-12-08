from ..._controls import Range, Reading

COMMANDS = dict(
    main_volume=Range("gain", 0.0, 5.0, cc=1),
)

READINGS = dict(
    main_volume=Reading("gain", "range", cc=0x02, lsb=0x42, minimum=0.0, maximum=5.0),
    main_level=Reading("vu_meter", "fraction", cc=0x03, lsb=0x43, group="[Main]"),
    is_main_clipping=Reading("peak_indicator", "switch", note=0x22, group="[Main]"),
)


class MainVolume:
    """Mixer methods for the main volume knob, level meter and clipping warning."""

    def set_main_volume(self, volume):
        self._commands.main_volume.set(volume)

    @property
    def main_volume(self):
        return self._readings.main_volume

    @property
    def main_level(self):
        return self._readings.main_level

    @property
    def is_main_clipping(self):
        return self._readings.is_main_clipping
