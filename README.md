# py-mixxx

py-mixxx allows you to control [Mixxx](https://mixxx.org) using Python. 

## Requirements

- Windows 10/11 (other OS aren't supported yet)
- Python 3.10 or later
- Mixxx
- [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html)

## One-time Setup

### 1. Create a MIDI port using loopMIDI

loopMIDI creates the virtual MIDI port that Python and Mixxx communicate over.

1. Install [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html) and open it.
2. Type `py-mixxx` into the **New port-name** box at the bottom of the window, then click the **+** button next to it.
3. Leave loopMIDI running.

### 2. Install py-mixxx

Run:

```
python -m pip install py-mixxx
```

### 3. Add the mapping to Mixxx

Run:

```
python -c "from py_mixxx import PyMixxx; PyMixxx()"
```

This writes `py-mixxx.midi.xml` and `py-mixxx.js` into the `controllers` folder of your Mixxx settings directory, prints the next step and exits.

If your Mixxx settings directory isn't the default (`%LOCALAPPDATA%\Mixxx`), pass its path to `PyMixxx` in every script, as it isn't saved:

```python
PyMixxx(r"C:\path\to\Mixxx")
```

<!-- TODO: Replace YOUR-USERNAME with your GitHub username -->

To find the path, go to **Options → Preferences → Library → Open Mixxx Settings Folder** in Mixxx. See the [API reference](https://github.com/YOUR-USERNAME/py-mixxx/blob/main/docs/api.md#constructor) for how to type it.

### 4. Enable the mapping

1. Close Mixxx if it is open. Then, reopen it with loopMIDI running.
2. Open **Options → Preferences → Controllers** and select the `py-mixxx` device.
3. Select the py-mixxx mapping next to **Load mapping**. Make sure the **Enabled** checkbox is ticked, and click **OK**.

The mapping switches Mixxx to four decks if it is showing fewer.

## Quick start

Before running a script, check that loopMIDI and Mixxx are running.

This script loads a track onto deck 1 and starts playing it:

```python
from py_mixxx import PyMixxx

with PyMixxx() as mx:
    mx.load_track(1, r"C:\Music\song.mp3")
    mx.deck(1).play()
```

Replace the file path with a track that is in your Mixxx library. If you use a [different settings directory](#3-add-the-mapping-to-mixxx), pass its path to `PyMixxx`.

> [!IMPORTANT]
> **Don't change the selection or sort order in Mixxx while your script is running.**
>
> `load_track` shows the main **Tracks** view, sorts it alphabetically, and steps to your track using MIDI next/previous signals on a precomputed index. Other tracks may briefly appear on the deck while it locates the selected row.

## Contributing

Contributions in the form of Github issues are encouraged! Please refrain from opening a PR unless you've talked to me first. Thank you!
