# Tests

This folder contains unit tests for py-mixxx and integration tests with Mixxx.

## Setup

Run this from the root of the repository.

```powershell
python -m pip install -e ".[test]"
```

It installs the packages needed for testing, and installs py-mixxx in editable mode, so changes to the code take effect without reinstalling.

## Unit testing

```powershell
python -m pytest
```

To run a single test, add its path and name:

```powershell
python -m pytest tests/unit/test_deck.py::test_load_returns_the_duration
```

## Integration testing

The integration tests boot Mixxx with a test profile, control it through py-mixxx, and close it when finished.

### Requirements

You'll need Mixxx and loopMIDI installed, with a port named `py-mixxx` added in loopMIDI. The tests start loopMIDI if not already running, but will not close it.

The first integration run creates a Mixxx profile in `tests/mixxx_test_profile`, which git ignores. It contains generated test tracks, with the py-mixxx mapping already enabled.

The tests look for the programs in their default locations:

- `C:\Program Files\Mixxx\mixxx.exe`
- `C:\Program Files (x86)\Tobias Erichsen\loopMIDI\loopMIDI.exe`

If Mixxx or loopMIDI are not in the default locations, you can set their .exe paths using a `.env` in the root. `.env.example` has been provided.

### Running

Close Mixxx, then run:

```powershell
python -m pytest tests/integration
```

To run a single test:

```powershell
python -m pytest tests/integration/test_deck.py::test_sync
```

To run the unit tests as well:

```powershell
python -m pytest tests
```

Mixxx boots once for the whole integration run. Please do not touch Mixxx while running.
When the test profile is being created, Mixxx opens and asks for a music folder. You
can ignore this.