# API reference

## `PyMixxx`

### Constructor

`PyMixxx(settings_path=None)`

Connects to a running Mixxx and returns an object you use to control its decks. Use it in a `with` statement so the connection is closed when your script finishes.

**Parameters**

- `settings_path` (optional): your Mixxx settings directory. Defaults to `%LOCALAPPDATA%\Mixxx`. Backslash paths need an `r` prefix (`r"C:\path\to\Mixxx"`); forward slashes also work (`"C:/path/to/Mixxx"`).

**What it does**

1. Installs or updates the py-mixxx controller mapping if needed (see below).
2. Connects to Mixxx. If Mixxx is still loading, it waits up to five minutes.
3. Reads your track library.

Mixxx must be running, with the mapping enabled, before you create the object.

**Exits after installing or updating the mapping**

- First run: the mapping is installed and the script exits with instructions for [enabling the mapping](../README.md#4-enable-the-mapping).

**Example**

```python
from py_mixxx import PyMixxx

with PyMixxx() as mx:
    mx.load_track(1, r"C:\Music\song.mp3")
    mx.deck(1).play()

# With a custom settings directory:
with PyMixxx(r"D:\Mixxx") as mx:
    ...
```

**Error Cases**

The constructor exits if:

- the settings directory doesn't exist or has no `mixxx.cfg`
- the track library can't be read
- the mapping can't be written
- the MIDI port is missing or can't be opened
- Mixxx doesn't answer, or takes more than five minutes to finish loading

### `deck(number)`

Returns the [`Deck`](#deck) numbered 1 to 4.

**Error Cases**

- Raises `ValueError` if the number isn't 1 to 4

### `load_track(deck, path)`

Loads the library track at `path` onto the deck with that number.

It reads your track library again each time, so changes from a Mixxx library scan are picked up without restarting your script.

For a `path` with backslashes, add `r` before the opening quote: `r"C:\Music\song.mp3"`. Forward slashes also work: `"C:/Music/song.mp3"`.

**Error Cases**

- Exits the script with an error message if the file isn't in your library
- Raises `ValueError` if the deck number isn't 1 to 4
- Exits the script with an error message if the track library can't be read or the track can't be loaded
- Exits the script with an error message if the deck can't be stopped or emptied
- Exits the script with an error message if Mixxx doesn't confirm that the library is sorted by title

## `Deck`

Get a deck with `mx.deck(number)`.

### Playback

| Method | Description |
|---|---|
| `play()` | Starts playing. |
| `pause()` | Pauses. |
| `sync(enabled=True)` | Turns tempo sync on or off. |

Playback methods don't wait for Mixxx to confirm the change.

### Loading

| Method | Description |
|---|---|
| `load(timeout=10.0)` | Stops and empties the deck, loads the track selected in Mixxx, and returns its length in seconds. |
| `load_selected(timeout=10.0)` | Like `load()`, but returns `None` if nothing loads. |

**Error Cases**

- `load()` raises `TimeoutError` if nothing loads
- `load()` and `load_selected()` raise `TimeoutError` if the deck can't be stopped or emptied

### State

These are read-only properties. Each is `None` if unknown.

| Property | Description |
|---|---|
| `is_playing` | `True` or `False` |
| `is_loaded` | `True` or `False` |
| `is_synced` | `True` or `False`: whether tempo sync is on |
| `duration` | Length of the track in whole seconds. Also `None` if the deck is empty. |
| `position` | Seconds from the start of the track |
| `remaining` | Seconds until the end of the track |

### Waiting

| Method | Blocks until |
|---|---|
| `wait_position(seconds, timeout=None)` | The deck reaches `seconds` from the start |
| `wait_remaining(seconds, timeout=None)` | The deck has `seconds` or less left |

With no `timeout`, these wait for as long as it takes, including while the deck is paused or empty. A `timeout` is in seconds.

**Error Cases**

- Both methods raise `TimeoutError` if the `timeout` runs out

## Exceptions

When `PyMixxx` or `load_track` fails, it exits your script with an error message. The exceptions below are built into Python and need no import.

| Exception | Raised when |
|---|---|
| `ValueError` | The deck number isn't 1 to 4 |
| `TimeoutError` | A `Deck` method can't stop or empty the deck, nothing loads, or a wait times out |
