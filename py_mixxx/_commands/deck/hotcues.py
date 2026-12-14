import warnings

from ..._console import yellowText
from ..._controls import Reading, Trigger

# By py-mixxx convention, Mixxx's hotcue slots 1-8 hold hotcues and 9-16 hold
# saved loops. Mixxx doesn't enforce it, so each slot's type is checked first.
SLOTS_PER_KIND = 8
_HOTCUE_SLOTS = range(1, SLOTS_PER_KIND + 1)

# hotcue_X_type values
TYPE_HOTCUE = 1
TYPE_LOOP = 4

# hotcue_X_status values
STATUS_ACTIVE = 2


def slot_readings(slots):
    """The type, status and position readings of these hotcue slots."""
    readings = {}
    for slot in slots:
        i = slot - 1
        prefix = f"hotcue_{slot}"
        readings[f"{prefix}_type"] = Reading(
            f"{prefix}_type", "small_integer", note=0x30 + i
        )
        readings[f"{prefix}_status"] = Reading(
            f"{prefix}_status", "small_integer", note=0x40 + i
        )
        readings[f"{prefix}_position"] = Reading(
            f"{prefix}_position",
            "track_time",
            cc=0x18 + i,
            mid=0x38 + i,
            lsb=0x58 + i,
        )
    return readings


def check_number(number, what):
    # bool is an int, but True as a number is surely a mistake.
    if (
        not isinstance(number, int)
        or isinstance(number, bool)
        or not 1 <= number <= SLOTS_PER_KIND
    ):
        raise ValueError(
            f"{what} number must be from 1 to {SLOTS_PER_KIND}, got {number!r}"
        )


COMMANDS = {}
for _slot in _HOTCUE_SLOTS:
    for _action, _first_note in (("goto", 0x20), ("gotoandplay", 0x28)):
        _key = f"hotcue_{_slot}_{_action}"
        COMMANDS[_key] = Trigger(_key, note=_first_note + _slot - 1)

READINGS = slot_readings(_HOTCUE_SLOTS)


class _Slots:
    """Reads a hotcue slot's state. Shared by Hotcues and Loops."""

    def _slot_reading(self, slot, name):
        return getattr(self._readings, f"hotcue_{slot}_{name}")

    def _slot_has(self, slot, slot_type):
        if not self.is_loaded:
            return None
        value = self._slot_reading(slot, "type")
        return None if value is None else value == slot_type

    def _slot_position(self, slot, slot_type):
        if not self._slot_has(slot, slot_type):
            return None
        return self._slot_reading(slot, "position")

    def _fire(self, slot, action):
        getattr(self._commands, f"hotcue_{slot}_{action}").fire()


class Hotcues(_Slots):
    """Deck methods for the hotcues in Mixxx's hotcue slots 1-8.

    Hotcues must be set in Mixxx beforehand. py-mixxx never sets, edits or
    deletes them. Hotcue number N is Mixxx's hotcue slot N.
    """

    def jump_to_hotcue(self, number):
        """Jump to a hotcue, keeping the deck playing or paused as it is.

        With quantize on and the deck playing, Mixxx keeps the position within
        the beat, so the jump may not land exactly on the hotcue. Waits until
        Mixxx reports the deck near the hotcue, so position reads the new
        place straight after.

        Args:
            number: The hotcue, from 1 to 8.

        Returns:
            True if the jump was made. False if the slot doesn't hold a
            hotcue, the deck is empty, or the slot's type is unknown. A
            warning is printed too.

        Raises:
            ValueError: number isn't an int from 1 to 8.
            TimeoutError: Mixxx doesn't report the jump within 2 seconds.
        """
        return self._go_to_hotcue(number, "goto")

    def play_from_hotcue(self, number):
        """Jump to a hotcue and play from it.

        With quantize on and the deck playing, Mixxx keeps the position within
        the beat, so the jump may not land exactly on the hotcue. Waits until
        Mixxx reports the deck near the hotcue, so position reads the new
        place straight after.

        Args:
            number: The hotcue, from 1 to 8.

        Returns:
            True if the jump was made. False if the slot doesn't hold a
            hotcue, the deck is empty, or the slot's type is unknown. A
            warning is printed too.

        Raises:
            ValueError: number isn't an int from 1 to 8.
            TimeoutError: Mixxx doesn't report the jump within 2 seconds.
        """
        return self._go_to_hotcue(number, "gotoandplay")

    def hotcue_position(self, number):
        """Seconds from the start of the track to a hotcue.

        These are track-time seconds, like position, to a hundredth of a
        second.

        Args:
            number: The hotcue, from 1 to 8.

        Returns:
            The hotcue's position as a float.

        Raises:
            ValueError: number isn't an int from 1 to 8.
            RuntimeError: The slot doesn't hold a hotcue, the deck is empty,
                or the hotcue's position is unknown.
        """
        check_number(number, "hotcue")
        position = self._slot_position(number, TYPE_HOTCUE)
        if position is None:
            raise RuntimeError(f"{self._describe()} has no hotcue {number}")
        return position

    def _go_to_hotcue(self, number, action):
        check_number(number, "hotcue")
        if not self._slot_has(number, TYPE_HOTCUE):
            warnings.warn(
                yellowText(f"{self._describe()} has no hotcue {number}"),
                stacklevel=3,  # the line that calls the public method
            )
            return False
        target = self._slot_reading(number, "position")
        self._fire(number, action)
        if target is not None:
            self._wait_for_jump(target)
        return True
