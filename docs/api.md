# API reference

## `PyMixxx`

### Constructor

`PyMixxx(settings_path=None)`

On the first run, `PyMixxx` installs the mapping, then exits your script with instructions for [enabling the mapping](../README.md#4-enable-the-mapping).

On later runs, it reads your track library and connects to Mixxx. If Mixxx is still starting up, it waits for it to finish loading. Use it in a `with` statement so that the connection is closed.

If the mapping has changed, such as after upgrading py-mixxx, it updates the mapping and exits your script. Restart Mixxx, then run your script again.

`settings_path` is your Mixxx settings directory, and defaults to `%LOCALAPPDATA%\Mixxx`. For a path with backslashes, add `r` before the opening quote: `r"C:\path\to\Mixxx"`. Forward slashes also work: `"C:/path/to/Mixxx"`.

**Error Cases**

- Exits the script if the settings directory doesn't exist or has no `mixxx.cfg` file
- Exits the script if the track library can't be read
- Exits the script if the mapping can't be written
- Exits the script if the MIDI port is missing or can't be opened
- Exits the script if Mixxx doesn't answer, or takes more than five minutes to finish loading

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
