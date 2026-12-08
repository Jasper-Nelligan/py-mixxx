import json
import re
import xml.etree.ElementTree as ElementTree
from unittest.mock import Mock

import pytest

from py_mixxx import _generate_mapping as generate_mapping
from py_mixxx._commands import Deck
from py_mixxx._controls import (
    BeatLoop,
    Command,
    CommandSet,
    ControlGroup,
    Fader,
    FixedValue,
    Hundredths,
    LoopRoll,
    Range,
    Reading,
    ReadingSet,
    Switch,
    Trigger,
)
from py_mixxx._protocol import feedback_channel


@pytest.fixture
def use_groups(monkeypatch):
    def use(*groups):
        monkeypatch.setattr(generate_mapping, "ALL_GROUPS", groups)

    return use


def group(name="[Example]", **controls):
    commands = {k: c for k, c in controls.items() if isinstance(c, Command)}
    readings = {k: c for k, c in controls.items() if isinstance(c, Reading)}
    return type(
        "Example",
        (ControlGroup,),
        {
            "_name": name,
            "_commands": CommandSet(**commands),
            "_readings": ReadingSet(**readings),
        },
    )


def js_table(text, name):
    match = re.search(rf"^PyMixxx\.{name} = (.*?);$", text, re.M | re.S)
    return json.loads(match[1])


# -- number checks ----------------------------------------------------------------


def test_command_collision(use_groups):
    use_groups(group(a=Switch("a", note=1), b=Trigger("b", note=1)))
    with pytest.raises(ValueError, match="also used by"):
        generate_mapping.command_tables()


@pytest.mark.parametrize("cc", [1, 65])  # a Range's high and low bits
def test_number_collides_with_a_range(use_groups, cc):
    use_groups(
        group(
            a=Range("a", 0, 1, cc=1),
            b=Hundredths("b", cc=cc, mid=100, lsb=101),
        )
    )
    with pytest.raises(ValueError, match="also used by"):
        generate_mapping.command_tables()


@pytest.mark.parametrize("numbers", [(3, 4, 5), (4, 3, 5), (4, 5, 3)])
def test_number_collides_with_another_number(use_groups, numbers):
    cc, mid, lsb = numbers
    use_groups(
        group(
            a=Hundredths("a", cc=1, mid=2, lsb=3),
            b=Hundredths("b", cc=cc, mid=mid, lsb=lsb),
        )
    )
    with pytest.raises(ValueError, match="also used by"):
        generate_mapping.command_tables()


def test_reading_collision(use_groups):
    use_groups(
        group(
            a=Reading("a", "integer", cc=1, lsb=2),
            b=Reading("b", "fraction", cc=2, lsb=3),
        )
    )
    with pytest.raises(ValueError, match="also used by"):
        generate_mapping.feedback_table()


# -- generated files --------------------------------------------------------------


def test_no_placeholders_are_left():
    text = generate_mapping.build_js() + generate_mapping.build_xml()
    assert re.findall(r"__[A-Z_]+__", text) == []


def test_js_tables(use_groups):
    use_groups(
        group(
            switch=Switch("switch", note=1),
            fixed=FixedValue("fixed", -1, note=2),
            beatloop=BeatLoop("beatloop", note=6),
            roll=LoopRoll("roll", note=7),
            range=Range("range", -1, 1, cc=3),
            number=Hundredths("number", cc=8, mid=9, lsb=10),
            reading=Reading("reading", "fraction", cc=4, lsb=5),
        )
    )
    text = generate_mapping.build_js()
    assert js_table(text, "commands") == {
        "0:1": {"group": "[Example]", "key": "switch", "kind": "switch"},
        "0:2": {"group": "[Example]", "key": "fixed", "kind": "fixed", "value": -1},
        "0:6": {"group": "[Example]", "key": "beatloop", "kind": "beatloop"},
        "0:7": {"group": "[Example]", "key": "roll", "kind": "roll"},
    }
    assert js_table(text, "ranges") == {
        "0:3": {"group": "[Example]", "key": "range", "minimum": -1, "maximum": 1}
    }
    assert js_table(text, "numbers") == {
        "0:10": {"group": "[Example]", "key": "number", "cc": 8, "mid": 9}
    }
    assert js_table(text, "feedback") == [
        {
            "group": "[Example]",
            "key": "reading",
            "kind": "fraction",
            "channel": 8,
            "number": 4,
            "lsb": 5,
        }
    ]


def test_duration_is_reported_first():
    # Loading relies on the duration arriving before the deck counts as loaded.
    rows = [
        row["key"]
        for row in generate_mapping.feedback_table()
        if row["channel"] == feedback_channel(1)
    ]
    assert rows[0] == Deck._readings.duration.key


def test_xml_binds_every_command():
    root = ElementTree.fromstring(generate_mapping.build_xml().encode("utf-8"))
    actual = [
        (
            control.findtext("key"),
            int(control.findtext("status"), 16),
            int(control.findtext("midino"), 16),
        )
        for control in root.iter("control")
    ]
    notes, ranges, numbers = generate_mapping.command_tables()
    assert numbers  # the real controls include some
    expected = [("PyMixxx.resend", 0x90, 0)]
    expected += [("PyMixxx.note", 0x90 | channel, n) for channel, n in notes]
    for channel, n in ranges:
        expected += [("PyMixxx.cc", 0xB0 | channel, cc) for cc in (n, n + 64)]
    for (channel, lsb), number in numbers.items():
        expected += [
            ("PyMixxx.cc", 0xB0 | channel, cc)
            for cc in (number["cc"], number["mid"], lsb)
        ]
    assert sorted(actual) == sorted(expected)


# -- installing -------------------------------------------------------------------


def test_first_install(tmp_path):
    with pytest.raises(SystemExit, match="added its controller mapping"):
        generate_mapping.install(tmp_path)
    names = sorted(path.name for path in (tmp_path / "controllers").iterdir())
    assert names == ["py-mixxx.js", "py-mixxx.midi.xml"]


@pytest.fixture
def installed(tmp_path):
    (tmp_path / "controllers").mkdir()
    generate_mapping.generate(tmp_path / "controllers")
    return tmp_path


@pytest.fixture
def js_path(installed):
    return installed / "controllers" / "py-mixxx.js"


def test_install_without_changes(installed):
    generate_mapping.install(installed)  # doesn't exit


def test_update(installed, js_path):
    original = js_path.read_bytes()
    js_path.write_bytes(b"old")

    with pytest.raises(SystemExit, match=r"Updated py-mixxx\.js in"):
        generate_mapping.install(installed)

    assert js_path.read_bytes() == original


def test_error_leaves_the_old_files(installed, js_path, monkeypatch):
    js_path.write_bytes(b"old")
    fail = Mock(side_effect=ValueError("bad control"))
    monkeypatch.setattr(generate_mapping, "build_xml", fail)

    with pytest.raises(ValueError, match="bad control"):
        generate_mapping.install(installed)

    assert js_path.read_bytes() == b"old"


def test_range_reading_has_its_limits(use_groups):
    use_groups(
        group(reading=Reading("reading", "range", cc=1, lsb=2, minimum=-1, maximum=1))
    )
    (row,) = generate_mapping.feedback_table()
    assert (row["kind"], row["minimum"], row["maximum"]) == ("range", -1, 1)


def test_fader_reading_has_its_limits(use_groups):
    use_groups(group(reading=Reading("reading", "fader", cc=1, lsb=2)))
    (row,) = generate_mapping.feedback_table()
    assert (row["kind"], row["minimum"], row["maximum"]) == ("fader", 0.0, 1.0)


def test_controls_can_have_their_own_group(use_groups):
    use_groups(
        group(
            "[Channel{deck}]",
            own=Switch("own", note=1, group="[Fx_[Channel{deck}]]"),
            shared=Switch("shared", note=2),
            reading=Reading("reading", "switch", note=1, group="[Fx_[Channel{deck}]]"),
        )
    )
    notes, _, _ = generate_mapping.command_tables()
    assert [notes[deck, 1]["group"] for deck in (1, 2, 3, 4)] == [
        f"[Fx_[Channel{deck}]]" for deck in (1, 2, 3, 4)
    ]
    assert notes[3, 2]["group"] == "[Channel3]"
    rows = generate_mapping.feedback_table()
    assert [row["group"] for row in rows] == [
        f"[Fx_[Channel{deck}]]" for deck in (1, 2, 3, 4)
    ]


def test_keys_can_name_the_deck(use_groups):
    use_groups(
        group(
            "[Channel{deck}]",
            command=Switch("send_[Channel{deck}]", note=1),
            reading=Reading("send_[Channel{deck}]", "switch", note=1),
        )
    )
    notes, _, _ = generate_mapping.command_tables()
    assert [notes[deck, 1]["key"] for deck in (1, 2, 3, 4)] == [
        f"send_[Channel{deck}]" for deck in (1, 2, 3, 4)
    ]
    rows = generate_mapping.feedback_table()
    assert [row["key"] for row in rows] == [
        f"send_[Channel{deck}]" for deck in (1, 2, 3, 4)
    ]


def test_only_faders_set_the_position(use_groups):
    use_groups(group(range=Range("range", -1, 1, cc=1), fader=Fader("fader", cc=2)))
    _, ranges, _ = generate_mapping.command_tables()
    assert "fader" not in ranges[0, 1]
    assert ranges[0, 2] == {
        "group": "[Example]",
        "key": "fader",
        "minimum": 0.0,
        "maximum": 1.0,
        "fader": True,
    }


@pytest.mark.parametrize(
    "kind", ["track_length", "track_time", "hundredths", "ratio"]
)
def test_three_cc_readings_have_their_middle_cc(use_groups, kind):
    use_groups(group(reading=Reading("reading", kind, cc=1, mid=2, lsb=3)))
    (row,) = generate_mapping.feedback_table()
    assert (row["kind"], row["number"], row["mid"], row["lsb"]) == (kind, 1, 2, 3)


def test_middle_cc_collision(use_groups):
    use_groups(
        group(
            a=Reading("a", "track_length", cc=1, mid=2, lsb=3),
            b=Reading("b", "integer", cc=2, lsb=4),
        )
    )
    with pytest.raises(ValueError, match="also used by"):
        generate_mapping.feedback_table()


def test_small_integer_reading_has_its_note(use_groups):
    use_groups(group(reading=Reading("reading", "small_integer", note=5)))
    (row,) = generate_mapping.feedback_table()
    assert (row["kind"], row["number"]) == ("small_integer", 5)
    assert "lsb" not in row


def test_small_integer_and_switch_collide(use_groups):
    use_groups(
        group(
            a=Reading("a", "switch", note=5),
            b=Reading("b", "small_integer", note=5),
        )
    )
    with pytest.raises(ValueError, match="also used by"):
        generate_mapping.feedback_table()


def test_real_controls_do_not_collide():
    generate_mapping.command_tables()
    generate_mapping.feedback_table()
