from ..._controls import Range, Reading, Switch

_EQ = "[EqualizerRack1_[Channel{deck}]_Effect1]"
_FILTER = "[QuickEffectRack1_[Channel{deck}]]"

# In Mixxx's order: band K is parameterK
_BANDS = ("low", "mid", "high")
_EQ_MIN, _EQ_MAX = 0.0, 4.0

COMMANDS = dict(
    eq_low=Range("parameter1", _EQ_MIN, _EQ_MAX, cc=10, group=_EQ),
    eq_mid=Range("parameter2", _EQ_MIN, _EQ_MAX, cc=11, group=_EQ),
    eq_high=Range("parameter3", _EQ_MIN, _EQ_MAX, cc=12, group=_EQ),
    filter=Range("super1", 0.0, 1.0, cc=13, group=_FILTER),
    kill_low=Switch("button_parameter1", note=25, group=_EQ),
    kill_mid=Switch("button_parameter2", note=26, group=_EQ),
    kill_high=Switch("button_parameter3", note=27, group=_EQ),
    filter_enabled=Switch("enabled", note=28, group=_FILTER),
)


def _eq_reading(key, cc, lsb):
    return Reading(
        key, "range", cc=cc, lsb=lsb, minimum=_EQ_MIN, maximum=_EQ_MAX, group=_EQ
    )


READINGS = dict(
    eq_low=_eq_reading("parameter1", 0x2F, 0x4F),
    eq_mid=_eq_reading("parameter2", 0x30, 0x50),
    eq_high=_eq_reading("parameter3", 0x0F, 0x51),
    filter=Reading(
        "super1", "range", cc=0x10, lsb=0x52, minimum=0.0, maximum=1.0, group=_FILTER
    ),
    is_low_killed=Reading("button_parameter1", "switch", note=0x2B, group=_EQ),
    is_mid_killed=Reading("button_parameter2", "switch", note=0x2C, group=_EQ),
    is_high_killed=Reading("button_parameter3", "switch", note=0x2D, group=_EQ),
    is_filter_enabled=Reading("enabled", "switch", note=0x2E, group=_FILTER),
)


def _check_band(band):
    if band not in _BANDS:
        raise ValueError(f"band must be 'low', 'mid' or 'high', got {band!r}")


class Eq:
    """Deck methods for the deck's EQ knobs, EQ kill switches and filter.

    These assume Mixxx's usual three-band EQ and its default Filter quick
    effect. If another EQ or quick effect is picked in Mixxx's preferences,
    they may behave differently.
    """

    def set_eq(self, *, low=None, mid=None, high=None):
        """Turn the deck's EQ knobs, to cut or boost the lows, mids or highs.

        Only the bands given are changed. Each is checked before any is sent,
        so a bad value changes nothing. Doesn't wait for Mixxx to confirm.

        Args:
            low: From 0.0 to 4.0, where 1.0 leaves the lows unchanged.
            mid: The same for the mids.
            high: The same for the highs.

        Raises:
            TypeError: No band was given.
            ValueError: A value is outside 0.0 to 4.0.
        """
        values = {
            band: value
            for band, value in zip(_BANDS, (low, mid, high))
            if value is not None
        }
        if not values:
            raise TypeError("set_eq needs at least one of low, mid and high")
        for band, value in values.items():
            if not _EQ_MIN <= value <= _EQ_MAX:
                raise ValueError(
                    f"{band} must be from {_EQ_MIN} to {_EQ_MAX}, got {value!r}"
                )
        for band, value in values.items():
            getattr(self._commands, f"eq_{band}").set(value)

    @property
    def eq_low(self):
        """Where the deck's low EQ knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the lows unchanged.
            None if unknown.
        """
        return self._readings.eq_low

    @property
    def eq_mid(self):
        """Where the deck's mid EQ knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the mids unchanged.
            None if unknown.
        """
        return self._readings.eq_mid

    @property
    def eq_high(self):
        """Where the deck's high EQ knob is set.

        Returns:
            A float from 0.0 to 4.0, where 1.0 leaves the highs unchanged.
            None if unknown.
        """
        return self._readings.eq_high

    def kill_eq(self, band, enabled=True):
        """Cut one EQ band completely, or bring it back.

        The band's knob stays where it is. Doesn't wait for Mixxx to confirm.

        Args:
            band: "low", "mid" or "high".
            enabled: True to cut the band, False to bring it back.

        Raises:
            ValueError: band isn't one of those.
        """
        _check_band(band)
        getattr(self._commands, f"kill_{band}").set(enabled)

    def is_eq_killed(self, band):
        """Whether one EQ band is cut by its kill switch.

        Args:
            band: "low", "mid" or "high".

        Returns:
            True if the band is cut, False if not. None if unknown.

        Raises:
            ValueError: band isn't one of those.
        """
        _check_band(band)
        return getattr(self._readings, f"is_{band}_killed")

    def set_filter(self, position):
        """Turn the deck's filter knob.

        Does nothing while the filter is switched off. Doesn't wait for Mixxx
        to confirm.

        Args:
            position: From 0.0 to 1.0. 0.5 leaves the sound unchanged, lower
                removes the highs and higher removes the bass.

        Raises:
            ValueError: position is outside 0.0 to 1.0.
        """
        self._commands.filter.set(position)

    @property
    def filter(self):
        """Where the deck's filter knob is set.

        Returns:
            A float from 0.0 to 1.0, where 0.5 leaves the sound unchanged.
            None if unknown.
        """
        return self._readings.filter

    def enable_filter(self, enabled=True):
        """Switch the deck's filter on or off, without moving its knob.

        The filter is normally on. While it is off, the filter knob does
        nothing. Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to switch the filter on, False to switch it off.
        """
        self._commands.filter_enabled.set(enabled)

    @property
    def is_filter_enabled(self):
        """Whether the deck's filter is on: True or False. None if unknown."""
        return self._readings.is_filter_enabled
