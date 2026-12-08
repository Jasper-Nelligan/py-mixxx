from ..._controls import Hundredths, Range, Reading, Switch
from ..._effects import effect_key

# Deck N uses effect unit N, and only its first effect slot.
_UNIT = "[EffectRack1_EffectUnit{deck}]"
_SLOT = "[EffectRack1_EffectUnit{deck}_Effect1]"
# Sends the deck through the unit
_ROUTE = "group_[Channel{deck}]_enable"

COMMANDS = dict(
    loaded_effect=Hundredths("loaded_effect", cc=16, mid=17, lsb=18, group=_SLOT),
    effect_slot_enabled=Switch("enabled", note=29, group=_SLOT),
    effect_enabled=Switch(_ROUTE, note=30, group=_UNIT),
    effect_knob=Range("super1", 0.0, 1.0, cc=14, group=_UNIT),
    effect_mix=Range("mix", 0.0, 1.0, cc=15, group=_UNIT),
)

READINGS = dict(
    # The effect's number in Mixxx's effect list, or 0 for none
    loaded_effect=Reading("loaded_effect", "small_integer", note=0x2F, group=_SLOT),
    is_effect_enabled=Reading(_ROUTE, "switch", note=0x50, group=_UNIT),
    effect_knob=Reading(
        "super1", "range", cc=0x0D, lsb=0x53, minimum=0.0, maximum=1.0, group=_UNIT
    ),
    effect_mix=Reading(
        "mix", "range", cc=0x0E, lsb=0x55, minimum=0.0, maximum=1.0, group=_UNIT
    ),
)


class Effects:
    """Deck methods for the deck's effect unit: deck N uses Mixxx's unit N.

    Effects are named as in effect_names, which py-mixxx reads from Mixxx's
    list in Preferences > Effects when PyMixxx() starts.
    """

    @property
    def effect_names(self):
        """The effects load_effect() can load, in Mixxx's order.

        A built-in effect is named after its Mixxx ID, such as "echo",
        "reverb" or "moogladder4filter".

        Returns:
            A tuple of names. Empty if Mixxx's effect list couldn't be read.
        """
        return self._effect_names

    def load_effect(self, name):
        """Load an effect into the deck's effect unit and switch it on.

        Mixxx gives the effect the settings saved with "Save snapshot" in its
        menu, if any, rather than its factory settings. The deck is heard
        through the effect only after enable_effect(). Doesn't wait for Mixxx
        to confirm.

        Args:
            name: An effect in effect_names, such as "echo". Case, spaces,
                hyphens and underscores are ignored, so "Pitch Shift" works.

        Returns:
            True if the effect was sent. False if it isn't in effect_names, in
            which case nothing is sent.
        """
        key = effect_key(name)
        for index, known in enumerate(self._effect_names):
            if effect_key(known) == key:
                self._commands.loaded_effect.set(index + 1)
                self._commands.effect_slot_enabled.set(True)
                return True
        return False

    @property
    def effect(self):
        """The effect loaded in the deck's effect unit.

        Returns:
            Its name from effect_names, or None if no effect is loaded, it is
            unknown, or it isn't in effect_names.
        """
        number = self._readings.loaded_effect
        if number is None or not 1 <= number <= len(self._effect_names):
            return None
        return self._effect_names[number - 1]

    def enable_effect(self, enabled=True):
        """Send the deck through its effect unit, or stop sending it.

        Doesn't wait for Mixxx to confirm.

        Args:
            enabled: True to hear the deck through the effect, False to hear
                it without.
        """
        self._commands.effect_enabled.set(enabled)

    @property
    def is_effect_enabled(self):
        """Whether the deck goes through its effect unit: True or False.

        None if unknown.
        """
        return self._readings.is_effect_enabled

    def set_effect_knob(self, position):
        """Turn the effect unit's main knob (Mixxx's super knob).

        What it changes depends on the effect. Doesn't wait for Mixxx to
        confirm.

        Args:
            position: From 0.0 to 1.0.

        Raises:
            ValueError: position is outside 0.0 to 1.0.
        """
        self._commands.effect_knob.set(position)

    @property
    def effect_knob(self):
        """Where the effect unit's main knob is set.

        Returns:
            A float from 0.0 to 1.0. None if unknown.
        """
        return self._readings.effect_knob

    def set_effect_mix(self, mix):
        """Set how much of the effect is heard.

        Doesn't wait for Mixxx to confirm.

        Args:
            mix: From 0.0 (only the original sound) to 1.0.

        Raises:
            ValueError: mix is outside 0.0 to 1.0.
        """
        self._commands.effect_mix.set(mix)

    @property
    def effect_mix(self):
        """Where the effect unit's mix knob is set.

        Returns:
            A float from 0.0 (only the original sound) to 1.0. None if
            unknown.
        """
        return self._readings.effect_mix
