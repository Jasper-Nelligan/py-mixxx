"""
Write py-mixxx.js and py-mixxx.midi.xml from the controls in _commands/, and install
them in Mixxx.
"""

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from ._commands import ALL_GROUPS
from ._console import yellowText
from ._controls import Command, Fader, FixedValue, Hundredths, Range, Reading
from ._protocol import (
    COMMAND_CHANNEL,
    DECKS,
    FEEDBACK_CHANNEL,
    LOADING_NOTE,
    RANGE_LSB_OFFSET,
    RANGE_STEPS,
    RESEND_NOTE,
    RESENT_NOTE,
    command_channel,
    feedback_channel,
)

JS_TEMPLATE = Path(__file__).resolve().parent / "mapping_template.js"

NOTE_ON = 0x90
CONTROL_CHANGE = 0xB0

_FIRST_TIME_MESSAGE = """\
py-mixxx added its controller mapping to {controllers}

To finish setting up:
  1. Close Mixxx if it is open.
  2. With loopMIDI running, open Mixxx.
  3. Open Options -> Preferences -> Controllers and select the py-mixxx device.
  4. Select the py-mixxx mapping next to "Load mapping". Make sure the Enabled
     checkbox is ticked, and click OK.

Then run your script again."""

XML_TEMPLATE = """\
<?xml version="1.0" encoding="utf-8"?>
<!-- GENERATED FILE: change _commands/ or _generate_mapping.py in py-mixxx instead. -->
<MixxxControllerPreset mixxxVersion="2.4" schemaVersion="1">
  <info>
    <name>py-mixxx</name>
    <author>me</author>
    <description>Lets an external Python script drive Mixxx over a virtual MIDI port.</description>
  </info>
  <controller id="py-mixxx">
    <scriptfiles>
      <file filename="py-mixxx.js" functionprefix="PyMixxx"/>
    </scriptfiles>
    <controls>
      <!-- Commands from Python. Everything is routed to JS handlers so the
           logic lives in py-mixxx.js. -->
__CONTROLS__
    </controls>
  </controller>
</MixxxControllerPreset>
"""


def _claim(used, channel, number, name, highest=127):
    if not 0 <= number <= highest:
        raise ValueError(f"{name}: MIDI number {number} is outside 0..{highest}")
    key = (channel, number)
    if key in used:
        raise ValueError(f"{name}: MIDI number {number} is also used by {used[key]}")
    used[key] = name


def _instances(control_type):
    for group in ALL_GROUPS:
        for control in group._controls(control_type):
            for deck, group_name in group._instances():
                if control.group is not None:
                    group_name = control.group.format(deck=deck)
                # A key such as "group_[Channel{deck}]_enable" names the deck too
                key = control.key.replace("{deck}", str(deck))
                yield control, deck, group_name, key


def command_tables():
    """Notes, ranges and numbers, keyed by (channel, number).

    For ranges the number is the high-bits CC; for numbers, the low-bits CC.
    """
    used_notes, used_ccs, notes, ranges, numbers = {}, {}, {}, {}, {}
    _claim(used_notes, COMMAND_CHANNEL, RESEND_NOTE, "RESEND_NOTE")
    for command, deck, group, key in _instances(Command):
        channel, number = command_channel(deck), command.number
        control = {"group": group, "key": key}
        if isinstance(command, Range):
            # The low-bits CCs take the numbers above these.
            _claim(
                used_ccs, channel, number, command.label, highest=RANGE_LSB_OFFSET - 1
            )
            _claim(used_ccs, channel, number + RANGE_LSB_OFFSET, command.label)
            control.update(minimum=command.minimum, maximum=command.maximum)
            if isinstance(command, Fader):
                control["fader"] = True
            ranges[channel, number] = control
        elif isinstance(command, Hundredths):
            for cc in (number, command.mid, command.lsb):
                _claim(used_ccs, channel, cc, command.label)
            control.update(cc=number, mid=command.mid)
            numbers[channel, command.lsb] = control
        else:
            _claim(used_notes, channel, number, command.label)
            control["kind"] = command.kind
            if isinstance(command, FixedValue):
                control["value"] = command.value
            notes[channel, number] = control
    return tuple(dict(sorted(table.items())) for table in (notes, ranges, numbers))


def feedback_table():
    notes, ccs, rows = {}, {}, []
    _claim(notes, FEEDBACK_CHANNEL, RESENT_NOTE, "RESENT_NOTE")
    _claim(notes, FEEDBACK_CHANNEL, LOADING_NOTE, "LOADING_NOTE")
    for reading, deck, group, key in _instances(Reading):
        channel = feedback_channel(deck)
        row = {
            "group": group,
            "key": key,
            "kind": reading.kind,
            "channel": channel,
            "number": reading.number,
        }
        if reading.kind in ("switch", "small_integer"):
            _claim(notes, channel, reading.number, reading.label)
        else:
            row["lsb"] = reading.lsb
            if reading.kind in ("range", "fader"):
                row.update(minimum=reading.minimum, maximum=reading.maximum)
            if reading.mid is not None:
                row["mid"] = reading.mid
                _claim(ccs, channel, reading.mid, reading.label)
            _claim(ccs, channel, reading.number, reading.label)
            _claim(ccs, channel, reading.lsb, reading.label)
        rows.append(row)
    # stable: keeps declared order in a deck
    return sorted(rows, key=lambda row: row["channel"])


def _js_block(opening, lines, closing):
    if not lines:
        return opening + closing
    return opening + "\n    " + ",\n    ".join(lines) + "\n" + closing


def _js_object(table):
    lines = [
        f'"{channel}:{number}": {json.dumps(control)}'
        for (channel, number), control in table.items()
    ]
    return _js_block("{", lines, "}")


def build_js():
    notes, ranges, numbers = command_tables()
    feedback = [json.dumps(row) for row in feedback_table()]
    text = JS_TEMPLATE.read_text(encoding="utf-8")
    for placeholder, value in (
        ("__COMMANDS__", _js_object(notes)),
        ("__RANGES__", _js_object(ranges)),
        ("__NUMBERS__", _js_object(numbers)),
        ("__FEEDBACK__", _js_block("[", feedback, "]")),
        ("__LSB_OFFSET__", str(RANGE_LSB_OFFSET)),
        ("__STEPS__", str(RANGE_STEPS)),
        ("__DECK_COUNT__", str(max(DECKS))),
        ("__FEEDBACK_CHANNEL__", str(FEEDBACK_CHANNEL)),
        ("__RESENT_NOTE__", str(RESENT_NOTE)),
        ("__LOADING_NOTE__", str(LOADING_NOTE)),
        ("__NOTE_ON__", f"0x{NOTE_ON:02X}"),
        ("__CONTROL_CHANGE__", f"0x{CONTROL_CHANGE:02X}"),
    ):
        text = text.replace(placeholder, value)
    return text


def _xml_control(handler, message_type, channel, number, control, note=""):
    return (
        f"      <control><group>[Master]</group><key>PyMixxx.{handler}</key>"
        f"<status>0x{message_type | channel:02X}</status>"
        f"<midino>0x{number:02X}</midino>"
        "<options><script-binding/></options></control>"
        f"  <!-- {escape(control['group'])} {escape(control['key'])}{note} -->"
    )


def build_xml():
    notes, ranges, numbers = command_tables()
    resend = {"group": "py-mixxx", "key": "resend all state"}
    controls = [_xml_control("resend", NOTE_ON, COMMAND_CHANNEL, RESEND_NOTE, resend)]
    controls += [
        _xml_control("note", NOTE_ON, channel, number, control)
        for (channel, number), control in notes.items()
    ]
    for (channel, number), control in ranges.items():
        low = number + RANGE_LSB_OFFSET
        controls += [
            _xml_control("cc", CONTROL_CHANGE, channel, number, control, ", high bits"),
            _xml_control("cc", CONTROL_CHANGE, channel, low, control, ", low bits"),
        ]
    for (channel, lsb), control in numbers.items():
        controls += [
            _xml_control("cc", CONTROL_CHANGE, channel, number, control, note)
            for number, note in (
                (control["cc"], ", high bits"),
                (control["mid"], ", middle bits"),
                (lsb, ", low bits"),
            )
        ]
    return XML_TEMPLATE.replace("__CONTROLS__", "\n".join(controls))


def generate(folder):
    # Build both before writing, so an error leaves the old pair in place.
    files = {"py-mixxx.js": build_js(), "py-mixxx.midi.xml": build_xml()}
    folder.mkdir(exist_ok=True)
    changed = []
    for name, text in files.items():
        path, data = folder / name, text.encode("utf-8")
        if not path.is_file() or path.read_bytes() != data:
            path.write_bytes(data)
            changed.append(name)
    return changed


def install(directory):
    """Write the controller mapping into the Mixxx settings directory.

    Exits the script if the mapping changed: the first time with instructions for
    enabling it, and after an update with a request to restart Mixxx.
    """
    controllers = directory / "controllers"
    first_time = not (controllers / "py-mixxx.midi.xml").is_file()
    changed = generate(controllers)

    if first_time:
        sys.exit(yellowText(_FIRST_TIME_MESSAGE.format(controllers=controllers)))

    if changed:
        sys.exit(
            yellowText(
                f"py-mixxx: Updated {', '.join(changed)} in {controllers}\n"
                "Restart Mixxx to load the changes, then run your script again."
            )
        )
