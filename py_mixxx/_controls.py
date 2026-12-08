"""Define the control types that the classes in _commands/ are built from."""

from ._protocol import (
    DECKS,
    MAX_21_BITS,
    RANGE_LSB_OFFSET,
    RANGE_STEPS,
    command_channel,
)


class ControlGroup:
    """A Mixxx control group, such as [Channel1] or [Library].

    Subclasses set _name, _commands and _readings. _generate_mapping.py adds
    those controls to the Mixxx mapping files, and _connection.py uses the
    readings to read what Mixxx sends back.
    """

    _name: str  # the Mixxx group, e.g. "[Channel{deck}]"
    _commands = ()
    _readings = ()

    def __init__(self, connection, deck=None):
        self._connection = connection
        self._deck = deck

    @classmethod
    def _instances(cls):
        """(deck, Mixxx group) for each deck this class covers,
        or (None, _name) if it isn't per-deck.
        """
        if "{deck}" not in cls._name:
            return [(None, cls._name)]
        return [(deck, cls._name.format(deck=deck)) for deck in DECKS]

    @classmethod
    def _controls(cls, control_type):
        controls = (*cls._commands, *cls._readings)
        return [c for c in controls if isinstance(c, control_type)]


class _Controls:
    """The controls of a ControlGroup subclass, by name.

    Accessed on the class, gives the controls themselves: Deck._readings.is_playing
    Accessed on an instance, gives what each one does on that instance's deck.
    """

    _type: type

    def __init__(self, **controls):
        for name, control in controls.items():
            if not isinstance(control, self._type):
                raise TypeError(f"{name} is not a {self._type.__name__}")
        self._by_name = controls

    def __set_name__(self, owner, name):
        for control_name, control in self._by_name.items():
            control.label = f"{owner.__name__}.{control_name}"

    def __iter__(self):
        return iter(self._by_name.values())

    def __getattr__(self, name):
        try:
            return self.__dict__["_by_name"][name]
        except KeyError:
            raise AttributeError(name) from None

    def __get__(self, group, owner=None):
        return self if group is None else _GroupControls(self, group)


class _GroupControls:
    def __init__(self, controls, group):
        object.__setattr__(self, "_controls", controls)
        object.__setattr__(self, "_group", group)

    def __getattr__(self, name):
        return getattr(self._controls, name)._bind(self._group)

    def __setattr__(self, name, value):
        control = getattr(self._controls, name)
        raise AttributeError(f"{control.label} cannot be assigned to")


class _Control:
    def __init__(self, key, group=None):
        self.key = key
        self.label = key
        # A Mixxx group that replaces the ControlGroup's own, such as
        # "[EqualizerRack1_[Channel{deck}]_Effect1]"
        self.group = group


class Command(_Control):
    """A control sent to Mixxx. Put it in a ControlGroup's _commands.

    Its Mixxx group is the ControlGroup's, unless it is given its own group.
    In that group and in key, {deck} stands for the deck number. It is still
    sent on the ControlGroup's MIDI channel.
    """

    def __init__(self, key, number, group=None):
        super().__init__(key, group)
        self.number = number

    def _bind(self, group):
        return self._sender(self, group)


class _Sender:
    def __init__(self, command, group):
        self._command = command
        self._connection = group._connection
        self._channel = command_channel(group._deck)
        self._number = command.number

    def _send(self, kind, **fields):
        self._connection.send(kind, channel=self._channel, **fields)

    def _send_note(self, on):
        self._send("note_on", note=self._number, velocity=127 if on else 1)


class _SwitchSender(_Sender):
    def on(self):
        self.set(True)

    def off(self):
        self.set(False)

    def set(self, on):
        self._send_note(on)


class _TriggerSender(_Sender):
    def fire(self):
        self._send_note(True)


class _RangeSender(_Sender):
    def set(self, value):
        low, high = self._command.minimum, self._command.maximum
        if not low <= value <= high:
            raise ValueError(
                f"{self._command.label} must be from {low} to {high}, got {value!r}"
            )
        step = round((value - low) / (high - low) * RANGE_STEPS)
        self._send("control_change", control=self._number, value=step >> 7)
        self._send(
            "control_change",
            control=self._number + RANGE_LSB_OFFSET,
            value=step & 0x7F,
        )


class _HundredthsSender(_Sender):
    def set(self, value):
        units = round(value * 100)
        if value < 0 or units > MAX_21_BITS:
            raise ValueError(
                f"{self._command.label} must be from 0 to {MAX_21_BITS / 100}, "
                f"got {value!r}"
            )
        # The mapping sets the value when the low bits arrive, so they go last.
        for control, bits in (
            (self._number, units >> 14),
            (self._command.mid, (units >> 7) & 0x7F),
            (self._command.lsb, units & 0x7F),
        ):
            self._send("control_change", control=control, value=bits)


class Switch(Command):
    """Set to 1 or 0; sent as a note."""

    kind = "switch"
    _sender = _SwitchSender

    def __init__(self, key, *, note, group=None):
        super().__init__(key, note, group)


class Trigger(Command):
    """Pressed and released (set to 1, then 0); sent as a note."""

    kind = "trigger"
    _sender = _TriggerSender

    def __init__(self, key, *, note):
        super().__init__(key, note)


class BeatLoop(Command):
    """Starts a beat loop; sent as a note.

    The mapping exits any loop that is on, turns quantize on, then triggers key.
    """

    kind = "beatloop"
    _sender = _TriggerSender

    def __init__(self, key, *, note):
        super().__init__(key, note)


class LoopRoll(Command):
    """Holds or releases a loop roll; sent as a note.

    On the first press while no roll is held, the mapping exits any loop that is
    on. Every press turns quantize on, then sets key to 1. A release sets it to 0.
    """

    kind = "roll"
    _sender = _SwitchSender

    def __init__(self, key, *, note):
        super().__init__(key, note)


class FixedValue(Command):
    """Always set to the same value; sent as a note."""

    kind = "fixed"
    _sender = _TriggerSender

    def __init__(self, key, value, *, note):
        super().__init__(key, note)
        self.value = value


class Range(Command):
    """Set to a number from minimum to maximum.

    Sent as CCs cc and cc + RANGE_LSB_OFFSET, so cc is 0..63.
    """

    _sender = _RangeSender

    def __init__(self, key, minimum, maximum, *, cc, group=None):
        super().__init__(key, cc, group)
        if not minimum < maximum:
            raise ValueError(f"{key}: minimum must be less than maximum")
        self.minimum = minimum
        self.maximum = maximum


class Fader(Range):
    """Set to a fader position from 0.0 to 1.0, as drawn on screen.

    Sent like a Range, but the mapping sets the control's position (its
    parameter) rather than its value, which can follow a curve.
    """

    def __init__(self, key, *, cc, group=None):
        super().__init__(key, 0.0, 1.0, cc=cc, group=group)


class Hundredths(Command):
    """Set to a number of 0 or more, exact to 0.01.

    Sent in hundredths as three CCs: cc has the high 7 bits, mid the middle,
    lsb the low.
    """

    kind = "hundredths"
    _sender = _HundredthsSender

    def __init__(self, key, *, cc, mid, lsb, group=None):
        super().__init__(key, cc, group)
        self.mid = mid
        self.lsb = lsb


class Reading(_Control):
    """A control reported by Mixxx. Put it in a ControlGroup's _readings.

    Its value is the latest one Mixxx reported, or None if there is none yet.
    Like a Command, it can be given its own Mixxx group.

    kind is one of:
      "switch"    on or off, sent as a note
      "small_integer"
                  0..126, sent as a note with velocity value + 1, so that
                  velocity 0 (often treated as note off) is never sent
      "integer"   0..16383, sent as two CCs: cc has the high 7 bits, lsb the low
      "fraction"  0.0..1.0, sent like "integer", and only when it changes
                  by at least 1/16383
      "range"     minimum..maximum, sent like "integer" as a step out of
                  RANGE_STEPS, and only when the step changes
      "fader"     a control's position from 0.0 to 1.0 as drawn on screen,
                  rather than its value. Sent like "range" from 0.0 to 1.0.
      "track_length"
                  the deck's track length in seconds, worked out by the mapping
                  from track_samples and track_samplerate. Sent in tenths of a
                  second as three CCs: cc has the high 7 bits, mid the middle,
                  lsb the low. Sent only when it changes.
      "track_time"
                  a position in the deck's track in seconds, worked out by the
                  mapping from a control in samples and track_samplerate. Sent
                  like "track_length", but in hundredths of a second plus 1, so
                  that 0 means not set. Read as None when not set.
      "hundredths"
                  a number of 0 or more, sent in hundredths like "track_length",
                  so exact to 0.01. Sent only when it changes.
      "ratio"     a number of 0 or more, sent like "hundredths" but in
                  hundred-thousandths, so exact to 0.00001, up to about 20.97.
    """

    def __init__(
        self,
        key,
        kind,
        *,
        note=None,
        cc=None,
        mid=None,
        lsb=None,
        minimum=None,
        maximum=None,
        group=None,
    ):
        super().__init__(key, group)
        if kind in ("switch", "small_integer"):
            if note is None or cc is not None or mid is not None or lsb is not None:
                raise ValueError(f"{key}: kind {kind!r} needs note only")
        elif kind in ("integer", "fraction", "range", "fader"):
            if note is not None or cc is None or mid is not None or lsb is None:
                raise ValueError(f"{key}: kind {kind!r} needs cc and lsb only")
        elif kind in ("track_length", "track_time", "hundredths", "ratio"):
            if note is not None or cc is None or mid is None or lsb is None:
                raise ValueError(f"{key}: kind {kind!r} needs cc, mid and lsb")
        else:
            raise ValueError(f"{key}: unknown kind {kind!r}")
        if kind == "range":
            if minimum is None or maximum is None or not minimum < maximum:
                raise ValueError(f"{key}: kind 'range' needs minimum < maximum")
        elif minimum is not None or maximum is not None:
            raise ValueError(f"{key}: only kind 'range' takes minimum and maximum")
        elif kind == "fader":
            minimum, maximum = 0.0, 1.0
        self.kind = kind
        self.number = cc if note is None else note
        self.mid = mid
        self.lsb = lsb
        self.minimum = minimum
        self.maximum = maximum

    def _bind(self, group):
        return group._connection.state.get((self, group._deck))


class CommandSet(_Controls):
    _type = Command


class ReadingSet(_Controls):
    _type = Reading
