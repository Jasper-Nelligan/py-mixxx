from ..._controls import Reading, Trigger
from .hotcues import (
    SLOTS_PER_KIND,
    STATUS_ACTIVE,
    TYPE_LOOP,
    _Slots,
    check_number,
    slot_readings,
)

# Saved loop N is in Mixxx's hotcue slot N + 8.
_LOOP_SLOTS = range(SLOTS_PER_KIND + 1, 2 * SLOTS_PER_KIND + 1)

COMMANDS = dict(reloop_toggle=Trigger("reloop_toggle", note=19))
for _slot in _LOOP_SLOTS:
    for _action, _first_note in (
        ("goto", 0x30),
        ("gotoandloop", 0x38),
        ("cueloop", 0x40),
    ):
        _key = f"hotcue_{_slot}_{_action}"
        COMMANDS[_key] = Trigger(_key, note=_first_note + _slot - _LOOP_SLOTS[0])

READINGS = dict(
    is_looping=Reading("loop_enabled", "switch", note=0x25),
    **slot_readings(_LOOP_SLOTS),
)


def _slot(number):
    check_number(number, "loop")
    return number + SLOTS_PER_KIND


class Loops(_Slots):
    """Deck methods for the saved loops in Mixxx's hotcue slots 9-16.

    Saved loops must be set in Mixxx beforehand. py-mixxx never sets, edits or
    deletes them, and can't change their length or position. Loop number N is
    Mixxx's hotcue slot N + 8.
    """

    def jump_to_loop(self, number):
        """Go to a saved loop and turn it on.

        Doesn't change whether the deck is playing. A paused deck stays paused
        at the start of the loop, with the loop on and ready to play. Doesn't
        wait for Mixxx to confirm.

        Args:
            number: The loop, from 1 to 8.

        Returns:
            True if the commands were sent. False if the slot doesn't hold a
            saved loop, the deck is empty, or the slot's type is unknown.

        Raises:
            ValueError: number isn't an int from 1 to 8.
        """
        slot = _slot(number)
        if not self._slot_has(slot, TYPE_LOOP):
            return False
        if self.is_playing:
            self._fire(slot, "gotoandloop")
            return True
        # Read before goto, which doesn't change it. cueloop toggles, so it
        # would turn off a loop that is already on.
        active = self._slot_reading(slot, "status") == STATUS_ACTIVE
        self._fire(slot, "goto")
        if not active:
            self._fire(slot, "cueloop")
        return True

    def exit_loop(self):
        """Turn off the loop that is on, letting playback continue past it.

        Doesn't wait for Mixxx to confirm.

        Returns:
            True if the command was sent. False if no loop is on, or it is
            unknown.
        """
        if not self.is_looping:
            return False
        self._commands.reloop_toggle.fire()
        return True

    @property
    def is_looping(self):
        """Whether a loop is on: True or False. None if unknown."""
        return self._readings.is_looping

    def has_loop(self, number):
        """Whether a saved loop is set in this slot of the deck's track.

        Args:
            number: The loop, from 1 to 8.

        Returns:
            True or False. None if the deck is empty or the slot's type is
            unknown.

        Raises:
            ValueError: number isn't an int from 1 to 8.
        """
        return self._slot_has(_slot(number), TYPE_LOOP)

    def loop_position(self, number):
        """Seconds from the start of the track to the start of a saved loop.

        These are track-time seconds, like position, to a hundredth of a
        second.

        Args:
            number: The loop, from 1 to 8.

        Returns:
            The loop's start as a float, or None if the slot doesn't hold a
            saved loop, the deck is empty, or it is unknown.

        Raises:
            ValueError: number isn't an int from 1 to 8.
        """
        return self._slot_position(_slot(number), TYPE_LOOP)
