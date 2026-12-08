"""Read the effect list from Mixxx's effects.xml.

Mixxx loads an effect by its number in the list in Preferences > Effects, which
effects.xml keeps as <VisibleEffects>. Mixxx reads the file when it starts and
writes it when it quits, so py-mixxx only reads it.
"""

import warnings
import xml.etree.ElementTree as ElementTree

from ._console import yellowText

_BUILT_IN_PREFIX = "org.mixxx.effects."


def effect_key(name):
    """The name as the effect list keeps it: "Pitch Shift" -> "pitchshift"."""
    return "".join(c for c in name.lower() if c not in " -_")


def read_effect_names(directory):
    """The names of the effects in Mixxx's effect list, in its order.

    A built-in effect is named after its ID without "org.mixxx.effects.", such as
    "echo". Any other effect keeps its whole ID. If the list can't be read, warns
    and returns an empty tuple.
    """
    path = directory / "effects.xml"
    try:
        root = ElementTree.parse(path).getroot()
    except (OSError, ElementTree.ParseError) as error:
        return _no_effects(f"Could not read {path}: {error}")
    visible = root.find("VisibleEffects")
    if visible is None:
        return _no_effects(f"{path} has no effect list")
    names = []
    for effect_id in visible.iterfind("Effect/Id"):
        text = (effect_id.text or "").strip().lower()
        if text:
            names.append(text.removeprefix(_BUILT_IN_PREFIX))
    return tuple(names)


def _no_effects(reason):
    warnings.warn(
        yellowText(
            f"{reason}\nload_effect() won't load anything. Mixxx writes this file "
            "when it quits, so close Mixxx once, then open it and run your script "
            "again."
        ),
        stacklevel=4,  # the line that calls PyMixxx()
    )
    return ()
