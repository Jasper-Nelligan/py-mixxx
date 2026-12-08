"""MIDI settings shared by Python and the Mixxx mapping.

The controls themselves are declared in _commands/.
"""

DECKS = (1, 2, 3, 4)

# Each direction has a block of MIDI channels: the first is for controls that
# don't belong to a deck, and deck N uses the Nth one after it. The blocks differ
# because a loopback port echoes everything back to its own listeners.
COMMAND_CHANNEL = 0   # Python -> Mixxx
FEEDBACK_CHANNEL = 8  # Mixxx -> Python


def command_channel(deck):
    return COMMAND_CHANNEL + (deck or 0)


def feedback_channel(deck):
    return FEEDBACK_CHANNEL + (deck or 0)


# Python asks for all the state with RESEND_NOTE on COMMAND_CHANNEL. Once it has all
# been sent, the mapping replies with RESENT_NOTE on FEEDBACK_CHANNEL. If Mixxx's window
# is still loading, it replies with LOADING_NOTE at once, and the rest when it is ready.
RESEND_NOTE = 0
RESENT_NOTE = 0
LOADING_NOTE = 127

MAX_INTEGER = 16383  # highest value of an "integer" reading, which has 14 bits

# A Range is sent as two CCs, each carrying 7 bits of a step number.
RANGE_LSB_OFFSET = 64  # the low-bits CC is this far above the high-bits CC
# 16380 divides evenly by 2, 3, 4, 5 and 10, so values such as the middle of a
# range arrive exactly.
RANGE_STEPS = 16380

# The largest number sent as three CCs of 7 bits each.
MAX_21_BITS = 2097151
