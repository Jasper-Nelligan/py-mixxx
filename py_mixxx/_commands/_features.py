"""Put a ControlGroup together from feature files.

Each feature file declares COMMANDS and READINGS dicts beside a mixin class
with the methods that use them.
"""


def combine(group, features, attribute):
    """Merge one attribute ("COMMANDS" or "READINGS") of the features, in order."""
    combined = {}
    for feature in features:
        for name, control in getattr(feature, attribute).items():
            if name in combined:
                raise ValueError(f"{group} {attribute} has {name!r} more than once")
            combined[name] = control
    return combined
