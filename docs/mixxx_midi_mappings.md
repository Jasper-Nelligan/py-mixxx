# Mixxx controls available for MIDI mapping

Sources: the [Mixxx manual, 2.5 branch](https://github.com/mixxxdj/manual/blob/2.5/source/chapters/appendix/mixxx_controls.rst) and the Mixxx source code

> Note: MIDI mappings were fetched by an AI. The list may not be complete.

## Contents

- From the manual
  - `App`: 9
  - `Master`: 17
  - `Main`: 6
  - `ChannelN`: 193
  - `Sampler`: 2
  - `MicrophoneN`: 12
  - `AuxiliaryN`: 1
  - `VinylControl`: 2
  - `Recording`: 2
  - `AutoDJ`: 5
  - `Library`: 31
  - `Shoutcast`: 2
  - `Playlist`: 8
  - `Controls`: 3
  - `EffectRack1_EffectUnitN`: 15
  - `EffectRack1_EffectUnitN_EffectM`: 11
  - `Skin`: 12
  - `Mixer Profile`: 6
- From Mixxx source code
- Value tables
- Mixxx MIDI output

## From the manual

### `App`

| Key | Description | Range |
|---|---|---|
| `audio_latency_usage` | Reflects fraction of latency, given by the audio buffer size, spend for audio processing inside Mixxx. At value near 25 % there is a high risk of buffer underflows. | 0 .. 25 % |
| `audio_latency_overload` | Indicates a buffer under or over-flow. Resets after 500 ms. | binary |
| `audio_latency_overload_count` | Counts buffer over and under-flows, maximum one per 500 ms. The count is displayed in Preferences -> Sound Hardware. | 0 .. n |
| `num_decks` | The number of decks currently enabled. | integer |
| `num_samplers` | The number of samplers currently enabled. | integer |
| `num_preview_decks` | The number of preview decks currently enabled. | integer |
| `num_microphones` | The number of microphone inputs that can be configured. | integer |
| `num_auxiliaries` | The number of auxiliary inputs that can be configured. | integer |
| `samplerate` | The current output sample rate (default: 44100 Hz). | absolute value (in Hz) |

### `Master`

Knob-like controls also accept the suffixes `_up`, `_down`, `_up_small`, `_down_small`, `_set_one`, `_set_minus_one`, `_set_zero`, `_set_default`, `_toggle` and `_minus_toggle`, for example `volume_set_zero`.

| Key                     | Description                                                                        | Range                |
| ----------------------- | ---------------------------------------------------------------------------------- | -------------------- |
| `balance`               | Adjusts the left/right channel balance on the Main output.                         | -1.0..1.0            |
| `booth_enabled`         | Indicates whether a Booth output is configured in the Sound Hardware Preferences.  | binary               |
| `booth_gain`            | Adjusts the gain of the Booth output.                                              | 0.0...1.0...5.0      |
| `crossfader`            | Adjusts the crossfader between players/decks (-1.0 is all the way left).           | -1.0..1.0            |
| `crossfader_down`       | Moves the crossfader left by 1/10th.                                               | binary               |
| `crossfader_down_small` | Moves the crossfader left by 1/100th.                                              | binary               |
| `crossfader_up`         | Moves the crossfader right by 1/10th.                                              | binary               |
| `crossfader_up_small`   | Moves the crossfader right by 1/100th.                                             | binary               |
| `duckStrength`          | Microphone ducking strength                                                        | 0.0..1.0             |
| `enabled`               | Indicator that the main mix is processed.                                          | binary               |
| `gain`                  | Adjusts the gain for the main output as well as recording and broadcasting signal. | 0.0..1.0..5.0        |
| `headEnabled`           | Indicator that the headphone mix is processed.                                     | binary               |
| `headGain`              | Adjusts the headphone output gain.                                                 | 0.0..1.0..5.0        |
| `headMix`               | Adjusts the cue/main mix in the headphone output.                                  | default              |
| `headSplit`             | Splits headphone stereo cueing into right (main mono) and left (PFL mono).         | binary               |
| `latency`               | Latency setting (sound buffer size) in milliseconds (default 64).                  | >=0 (absolute value) |
| `talkoverDucking`       | Toggle microphone ducking mode (OFF, AUTO, MANUAL)                                 | FIXME                |

### `Main`

| Key                    | Description                                                                                                     | Range   |
| ---------------------- | --------------------------------------------------------------------------------------------------------------- | ------- |
| `peak_indicator`       | Indicates when the signal is clipping (too loud for the hardware and is being distorted) (composite).           | binary  |
| `peak_indicator_left`  | Indicates when the signal is clipping (too loud for the hardware and is being distorted) for the left channel.  | binary  |
| `peak_indicator_right` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) for the right channel. | binary  |
| `vu_meter`             | Outputs the current instantaneous main volume (composite).                                                      | default |
| `vu_meter_left`        | Outputs the current instantaneous main volume for the left channel.                                             | default |
| `vu_meter_right`       | Outputs the current instantaneous main volume for the right channel.                                            | default |

### `ChannelN`

`N` is the deck number, from 1. These also work for `[SamplerN]` and `[PreviewDeckN]`.


#### Transport and cueing

| Key | Description | Range |
|---|---|---|
| `back` | Fast rewind (REW) | binary |
| `cue_cdj` | Represents a Cue button that is always in CDJ mode. | binary |
| `cue_clear` | Deletes the already set cue point and sets `[ChannelN],cue_point` to -1. | binary |
| `cue_goto` | If the cue point is set, recalls the cue point. | binary |
| `cue_default` | In CDJ mode, when playing, returns to the cue point and pauses. If stopped, sets a cue point at the current location. If stopped and at a cue point, plays from that point until released (set to 0.) | binary |
| `cue_gotoandplay` | If the cue point is set, seeks the player to it and starts playback. | binary |
| `cue_gotoandstop` | If the cue point is set, seeks the player to it and stops. | binary |
| `cue_indicator` | Indicates the blinking pattern of the CUE button (i.e. 1.0 if the button is illuminated, 0.0 otherwise), depending on the chosen `cue mode`. | binary |
| `cue_mode` | Represents the currently chosen cue mode. | see [value tables](#value-tables) |
| `cue_play` | Go to cue point and play after release (CUP button behavior). If stopped, sets a cue point at the current location. | binary |
| `cue_point` | The current position of the cue point in samples. | absolute value |
| `cue_preview` | Plays from the current cue point. | binary |
| `cue_set` | Sets a cue point at the current location. | binary |
| `cue_simple` | If the player is not playing, set the cue point at the current location otherwise seek to the cue point. | binary |
| `duration` | Outputs the length of the current song in seconds | absolute value |
| `end` | Jump to end of track | binary |
| `fwd` | Fast forward (FF) | binary |
| `play` | Toggles playing or pausing the track. | binary |
| `play_stutter` | A play button without pause. Pushing while playing, starts play at cue point again (Stutter). | binary |
| `playposition` | Sets the absolute position in the track. | -0.14 to 1.14 (0 = beginning -> Midi 14, 1 = end -> Midi 114) |
| `repeat` | Enable repeat-mode for the specified deck | binary |
| `reverse` | Toggles playing the track backwards | binary |
| `reverseroll` | Enables reverse and slip mode while held (Censor) | binary |
| `slip_enabled` | Toggles slip mode. When active, the playback continues muted in the background during a loop, scratch etc. Once disabled, the audible playback will resume where the track would have been. | binary |
| `start` | Jump to start of track | binary |
| `start_play` | Start playback from the beginning of the deck. | binary |
| `start_stop` | Seeks a player to the start and then stops it. | binary |
| `stop` | Stops a player. | binary |

#### Hotcues

`X` is the hotcue number, 1 to 37.

| Key | Description | Range |
|---|---|---|
| `hotcue_X_activate` | If hotcue X is not set, this sets a hotcue at the current play position and saves it as hotcue X of `type` "Hotcue". In case a loop is currently enabled (i.e. if `[ChannelN],loop_enabled` is set to 1), the loop will be saved as hotcue X instead and `hotcue_X_type` will be set to "Loop". | binary |
| `hotcue_X_activatecue` | Identical to `hotcue_X_activate`, but this always sets a regular cue point, regardless of whether a loop is enabled or not. This control can be used for controllers that have dedicated hotcue/saved loop pad modes. | — |
| `hotcue_X_activateloop` | Identical to `hotcue_X_activate`, but this always sets a saved loop, regardless of whether a loop is enabled or not. If no loop is available, this sets and enables a beat loop of of `beatloop_size`. If the loaded track has no beat grid, seconds are used instead of beats. | — |
| `hotcue_X_cueloop` | Enables or disables a loop from the position of hotcue X. If X is a saved loop, that loop will be used, otherwise it will set a beatloop of `beatloop_size` from the cue position. If the loaded track has no beat grid, seconds are used instead of beats. In case the hotcue is not set, this control will set a regular cue point at the current position and start a beatloop. | — |
| `hotcue_X_clear` | If hotcue X is set, clears its hotcue status. | binary |
| `hotcue_X_color` | Color of hotcue X or -1 if the hotcue is not set. | 3-Byte RGB color code (or -1) |
| `hotcue_X_status` | Indicates if hotcue slot X is set, active or empty. | see [value tables](#value-tables) |
| `hotcue_X_type` | Indicates the type of the hotcue in hotcue slot X. | see [value tables](#value-tables) |
| `hotcue_X_goto` | If hotcue X is set, seeks the player to hotcue X's position. | binary |
| `hotcue_X_gotoandplay` | If hotcue X is set, seeks the player to hotcue X's position and starts playback. | binary |
| `hotcue_X_gotoandloop` | If hotcue X is set, seeks the player to hotcue X's position, starts playback and looping. If the hotcue is a saved loop, the loop is enabled, otherwise a beatloop of `beatloop_size` is set from the hotcue's position. If the loaded track has no beat grid, seconds are used instead of beats. | binary |
| `hotcue_X_gotoandstop` | If hotcue X is set, seeks the player to hotcue X's position and stops. | binary |
| `hotcue_X_position` | The position of hotcue X in samples, -1 if not set. | positive integer |
| `hotcue_X_set` | Set a hotcue at the current play position and saves it as hotcue X of `type` "Hotcue". In case a loop is currently enabled (i.e. if `[ChannelN],loop_enabled` is set to 1), the loop will be saved as hotcue X instead and `hotcue_X_type` will be set to "Loop". | binary |
| `hotcue_X_setcue` | Identical to `hotcue_X_set`, but this always sets a regular cue point (i.e. `hotcue_X_type` "Hotcue"), regardless of whether a loop is enabled or not. | — |
| `hotcue_X_setloop` | Identical to `hotcue_X_set`, but this always saves a loop (i.e. `hotcue_X_type` "Loop"), regardless of whether a loop is enabled or not. If no loop is available, this sets and enables a beat loop of of `beatloop_size`. If the loaded track has no beat grid, seconds are used instead of beats. | — |
| `hotcue_focus` | Contains the number of the most recently used hotcue (or -1 if no hotcue was used). | positive integer (or -1) |
| `hotcue_focus_color_prev` | If there is a focused hotcue, sets its color to the previous color in the palette. | binary |
| `hotcue_focus_color_next` | If there is a focused hotcue, sets its color to the next color in the palette. | binary |

#### Intro and outro markers

| Key | Description | Range |
|---|---|---|
| `intro_end_activate` | If the intro end cue is set, seeks the player to the intro end position. If the intro end is not set, sets the intro end to the current play position. | binary |
| `intro_end_clear` | If the intro end cue is set, clears its status. | binary |
| `intro_end_position` | The position of the intro end in samples, -1 if not set. | positive integer |
| `intro_end_set` | Set intro end to the current play position. If intro end was previously set, it is moved to the new position. | binary |
| `intro_start_activate` | If the intro start cue is set, seeks the player to the intro start position. If the intro start is not set, sets the intro start to the current play position. | binary |
| `intro_start_clear` | If the intro start cue is set, clears its status. | binary |
| `intro_start_position` | The position of the intro start in samples, -1 if not set. | positive integer |
| `intro_start_set` | Set intro start to the current play position. If intro start was previously set, it is moved to the new position. | binary |
| `outro_end_activate` | If the outro end cue is set, seeks the player to the outro end position. If the outro end is not set, sets the outro end to the current play position. | binary |
| `outro_end_clear` | If the outro end cue is set, clears its status. | binary |
| `outro_end_position` | The position of the outro end in samples, -1 if not set. | positive integer |
| `outro_end_set` | Set outro end to the current play position. If outro end was previously set, it is moved to the new position. | binary |
| `outro_start_activate` | If the outro start cue is set, seeks the player to the outro start position. If the outro start is not set, sets the outro start to the current play position. | binary |
| `outro_start_clear` | If the outro start cue is set, clears its status. | binary |
| `outro_start_position` | The position of the outro start in samples, -1 if not set. | positive integer |
| `outro_start_set` | Set outro start to the current play position. If outro start was previously set, it is moved to the new position. | binary |

#### Loops and beatjump

`X` is a beat size such as 0.03125, 0.5, 1, 4 or 32. Each entry lists the sizes that exist.

| Key | Description | Range |
|---|---|---|
| `beatjump` | Jump forward (positive) or backward (negative) by N beats. If a loop is active, the loop is moved by X beats. | any real number within the range, see `[ChannelN],beatloop_X_activate` |
| `beatjump_size` | Set the number of beats to jump with `beatjump_forward` /`beatjump_backward`. | positive real number |
| `beatjump_size_halve` | Halve the value of `beatjump_size`. | binary |
| `beatjump_size_double` | Double the value of `beatjump_size`. | binary |
| `beatjump_forward` | Jump forward by `beatjump_size`. If a loop is active, the loop is moved forward by X beats. | binary |
| `beatjump_backward` | Jump backward by `beatjump_size`. If a loop is active, the loop is moved backward by X beats. | binary |
| `beatjump_X_forward` | Jump forward by X beats. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512. If a loop is active, the loop is moved forward by X beats. | binary |
| `beatjump_X_backward` | Jump backward by X beats. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512. If a loop is active, the loop is moved backward by X beats. | binary |
| `beatloop_activate` | Set a loop that is `beatloop_size` beats long and enables the loop. If the loaded track has no beat grid, seconds are used instead of beats. | binary |
| `beatloop_X_activate` | Activates a loop over X beats. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512. | binary |
| `beatloop_rX_activate` | Activates a loop over X beats backwards from the current position. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 | binary |
| `beatloop_size` | Set the length of the loop in beats that will get set with `beatloop_activate` and `beatlooproll_activate`. Changing this will resize an existing loop if the length of the loop matches `beatloop_size`. | positive real number |
| `beatloop_X_toggle` | Toggles a loop over X beats. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512. | binary |
| `beatloop_X_enabled` | 1 if beatloop X is enabled, 0 if not. | binary |
| `beatlooproll_activate` | Activates a rolling loop over `beatloop_size` beats. If the loaded track has no beat grid, seconds are used instead of beats. | binary |
| `beatlooproll_X_activate` | Activates a rolling loop over X beats. Once disabled, playback will resume where the track would have been if it had not entered the loop. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512. | binary |
| `beatlooproll_rX_activate` | Activates a rolling loop over X beats backwards from the current position. Once disabled, playback will resume where the track would have been if it had not entered the loop. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 | binary |
| `loop_anchor` | Adjusts whether loops created with `[ChannelN],beatloop_X_activate`, `[ChannelN],beatloop_X_toggle` or `[ChannelN],beatloop_rX_activate` span forward or backward from the current play position. | see [value tables](#value-tables) |
| `loop_double` | Doubles `beatloop_size`. If `beatloop_size` equals the size of the loop, the loop is resized. | binary |
| `loop_enabled` | Indicates whether or not a loop is enabled. | binary |
| `loop_remove` | Clears the last active loop, i.e. deactivates and removes loop, detaches `loop_in`, `loop_out`, `reloop_toggle` and related controls. It does not affect saved loops. | binary |
| `loop_end_position` | The player loop-out position in samples, -1 if not set. | positive integer |
| `loop_halve` | Halves `beatloop_size`. If `beatloop_size` equals the size of the loop, the loop is resized. | binary |
| `loop_in` | If loop is disabled, sets the player loop in position to the current play position. If loop is enabled, press and hold to move loop in position to the current play position. If quantize is enabled, `beatloop_size` will be updated to reflect the new loop size. | binary |
| `loop_in_goto` | Seek to the loop in point. | binary |
| `loop_out` | If loop is disabled, sets the player loop out position to the current play position. If loop is enabled, press and hold to move loop out position to the current play position. If quantize is enabled, `beatloop_size` will be updated to reflect the new loop size. | binary |
| `loop_out_goto` | Seek to the loop out point. | binary |
| `loop_move` | Move loop forward by X beats (positive) or backward by X beats (negative). | real number |
| `loop_move_X_forward` | Moves the loop in and out points forward by X beats. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 | binary |
| `loop_move_X_backward` | Loop moves by X beats. A control exists for X = 0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 | binary |
| `loop_scale` | Scale the loop length by the value scale is set to by moving the end marker. `beatloop_size` is not updated to reflect the change. | 0.0 - infinity |
| `loop_start_position` | The player loop-in position in samples, -1 if not set. | positive integer |
| `reloop_andstop` | Activate current loop, jump to its loop in point, and stop playback. | binary |
| `reloop_toggle` | Toggles the current loop on or off. If the loop is ahead of the current play position, the track will keep playing normally until it reaches the loop. | binary |

#### Beatgrid and BPM

| Key | Description | Range |
|---|---|---|
| `bpmlock` | Toggle the beatgrid/BPM lock state. | binary |
| `beat_closest` | Its value is set to the sample position of the closest beat of the active beat and is used for updating the beat LEDs. | -1, 0.0, real-valued |
| `beat_distance` | Outputs the relative position of the play marker in the section between the previous and next beat marker. | 0.0 - 1.0, real-valued |
| `beats_adjust_faster` | Adjust the average BPM up by +0.01 | binary |
| `beats_adjust_slower` | Adjust the average BPM down by -0.01. | binary |
| `beats_translate_curpos` | Adjust beatgrid so closest beat is aligned with the current playposition. | binary |
| `beats_translate_match_alignment` | Adjust beatgrid to match another playing deck. | binary |
| `beats_translate_earlier` | Move beatgrid to an earlier position. | binary |
| `beats_translate_later` | Move beatgrid to a later position. | binary |
| `beats_translate_move` | Move beatgrid by the given number of ticks, earlier for negative values and later for positive values. Each tick moves the beatgrid by a small amount, equivalent to one press of `beats_translate_earlier` or `beats_translate_later`. | relative value |
| `shift_cues_earlier` | All cue markers move left by 10ms. | binary |
| `shift_cues_later` | All cue markers move right by 10ms. | binary |
| `shift_cues_earlier_small` | All cue markers move left by 1ms. | binary |
| `shift_cues_later_small` | All cue markers move right by 1ms. | binary |
| `beats_undo_adjustment` | Restores the beatgrid state before the last beatgrid adjustment done with the above `beats_` controls. | binary |
| `bpm` | Reflects the perceived (rate-adjusted) BPM of the loaded file. | real-valued |
| `bpm_tap` | When tapped repeatedly, adjusts the BPM of the track on the deck (not the tempo slider!) to match the taps. | binary |
| `tempo_tap` | When tapped repeatedly, adjusts the rate/tempo of the deck to match the taps. | binary |
| `beats_set_halve` | Scale the BPM by 1/2. | binary |
| `beats_set_twothirds` | Scale the BPM by 2/3. | binary |
| `beats_set_threefourths` | Scale the BPM by 3/4. | binary |
| `beats_set_threehalves` | Scale the BPM by 3/2. | binary |
| `beats_set_fourthirds` | Scale the BPM by 4/3. | binary |
| `beats_set_double` | Scale the BPM by 2. | binary |
| `local_bpm` | Reflects the average bpm around the current play position of the loaded file. | positive value |
| `quantize` | Aligns Hot-cues and Loop In & Out to the next beat from the current position. | binary |
| `visual_bpm` | BPM to display in the GUI (updated more slowly than the actual BPM). | ? |

#### Sync

| Key | Description | Range |
|---|---|---|
| `beatsync` | Syncs the tempo and phase (depending on quantize) to that of the other track (if BPM is detected on both). | — |
| `beatsync_phase` | Syncs the phase to that of the other track (if BPM is detected on both). | binary |
| `beatsync_tempo` | Syncs the tempo to that of the other track (if BPM is detected on both). | binary |
| `sync_enabled` | Syncs the tempo and phase (depending on quantize) to that of the other track (if BPM is detected on both). Click and hold for at least one second activates sync lock on that deck. | binary |
| `sync_leader` | Sets deck as leader clock. | binary |
| `sync_mode` | — | see [value tables](#value-tables) |

#### Rate, pitch and key

Knob-like controls also accept the suffixes `_up`, `_down`, `_up_small`, `_down_small`, `_set_one`, `_set_minus_one`, `_set_zero`, `_set_default`, `_toggle` and `_minus_toggle`, for example `volume_set_zero`.

| Key | Description | Range |
|---|---|---|
| `key` | Current key of the track | see [value tables](#value-tables) |
| `keylock` | Enable key-lock for the specified deck (rate changes only affect tempo, not key) | binary |
| `pitch` | The total adjustment to the track's pitch, including changes from the rate slider if keylock is off as well as `pitch_adjust`. | -6.0..6.0 semitones |
| `pitch_up` | Changes the track pitch up one half step, independent of the tempo. | binary |
| `pitch_down` | Changes the track pitch down one half step, independent of the tempo. | binary |
| `pitch_adjust` | Adjusts the pitch in addition to the tempo slider pitch and keylock. It is reset after loading a new track. | -3.0..3.0 semitones |
| `rate` | Speed control | -1.0..1.0 |
| `rate_dir` | Indicates orientation of speed slider. | -1 or 1 |
| `rate_perm_down` | Sets the speed one step lower (4 % default) lower | binary |
| `rate_perm_down_small` | Sets the speed one small step lower (1 % default) | binary |
| `rate_perm_up` | Sets the speed one step higher (4 % default) | binary |
| `rate_perm_up_small` | Sets the speed one small step higher (1 % default) | binary |
| `rate_temp_down` | Holds the speed one step lower while active | binary |
| `rate_temp_down_small` | Holds the speed one small step lower while active | binary |
| `rate_temp_up` | Holds the speed one step higher while active | binary |
| `rate_temp_up_small` | Holds the speed one small step higher while active | binary |
| `rateRange` | Sets the range of the Speed slider (0.08 = 8%) | 0.0..4.0 |
| `rateSearch` | Seeks forward (positive values) or backward (negative values) at a speed determined by the value | -300..300 |
| `rateEngine` | Actual rate (used in visuals, not for control) | — |
| `reset_key` | Resets the key to the original track key. | binary |
| `sync_key` | Match musical key. | — |
| `visual_key` | Current musical key after pitch shifting to display in the GUI using the notation selected in the preferences | ? |
| `visual_key_distance` | The distance to the nearest key measured in cents | -0.5..0.5 |

#### Mixer and levels

Knob-like controls also accept the suffixes `_up`, `_down`, `_up_small`, `_down_small`, `_set_one`, `_set_minus_one`, `_set_zero`, `_set_default`, `_toggle` and `_minus_toggle`, for example `volume_set_zero`.

| Key | Description | Range |
|---|---|---|
| `orientation` | Set channel orientation for the crossfader. | see [value tables](#value-tables) |
| `orientation_center` | Assign channel to the center of the crossfader. Also in `[AuxiliaryN]`. | — |
| `orientation_left` | Assign channel to the left side of the crossfader. Also in `[AuxiliaryN]`. | — |
| `orientation_right` | Assign channel to the right side of the crossfader. Also in `[AuxiliaryN]`. | — |
| `passthrough` | Connects the vinyl control input for vinyl control on that deck to the channel output. Allows to mix external media into DJ sets. | binary |
| `peak_indicator` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) | binary |
| `peak_indicator_left` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) for the left channel | binary |
| `peak_indicator_right` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) for the right channel | binary |
| `pfl` | Toggles headphone cueing (PFL). | binary |
| `pregain` | Adjusts the pre-fader gain of the track (to avoid clipping) | 0.0..1.0..4.0 |
| `volume` | Adjusts the channel volume fader | default |
| `mute` | Mutes the channel | binary |
| `update_replaygain_from_pregain` | Applies the deck pregain knob value to the detected ReplayGain value for the current track. This is a way to update the ReplayGain value of a track if it has been detected incorrectly. When this control is triggered, the pregain value for the deck will be centered so that there is no audible difference in track volume, so this operation is safe to use during performance, if the controller mapping uses soft-takeover for the pregain knob. | binary |
| `vu_meter` | Outputs the current instantaneous deck volume | default |
| `vu_meter_left` | Outputs the current instantaneous deck volume for the left channel | default |
| `vu_meter_right` | Outputs the current instantaneous deck volume for the right channel | default |

#### Scratch, jog and wheel

| Key | Description | Range |
|---|---|---|
| `jog` | Affects relative playback speed and direction for short instances (additive & is automatically reset to 0). Use this control to map controller jog wheel turns to pitch bend. | -3.0..3.0 |
| `scratch2` | Affects absolute play speed & direction whether currently playing or not when `[ChannelN],scratch2_enable` is active. (multiplicative). Use JavaScript functions `engine.scratchEnable`, `engine.scratchDisable`, `engine.isScratching` and `engine.isScratching` to manipulate in controller mappings. See the example in the [Mixxx Wiki -> Controller Scripting -> Scratching and jog wheels](https://github.com/mixxxdj/mixxx/wiki/midi%20scripting#user-content-scratching-and-jog-wheels) . | -3.0..3.0 |
| `scratch2_enable` | Takes over play speed & direction for `[ChannelN],scratch2`. | binary |
| `scratch_position` | Affects absolute play speed & direction whether currently playing or not when `[ChannelN],scratch_position_enable` is active. This is used for scratching with scrolling waveforms and spinning vinyl widgets, but can also be used in mappings for controllers with jogwheels that send absolute or relative position values. Like with `[ChannelN],scratch2` and [engine.scratchTick()](https://github.com/mixxxdj/mixxx/wiki/midi%20scripting#user-content-scratching-and-jog-wheels) , input values need to be scaled in order to achieve the desired wheel/waveform scratch ratio. Consider that waveforms, spinnies and `scratch_position` mappings of a specific deck use the same control. | double |
| `scratch_position_enable` | When active this enables scratching with `[ChannelN],scratch_position`. | binary |
| `wheel` | Affects relative playback speed and direction persistently (additive offset & must manually be undone). | -3.0..3.0 |

#### Loading and track info

| Key | Description | Range |
|---|---|---|
| `CloneFromDeck` | Clone the given deck number, copying the play state, position, rate, and key. If 0 or a negative number is given, Mixxx will attempt to select the first playing deck as the source for the clone. | integer between 1 and `[Master],num_decks` (inclusive) |
| `CloneFromSampler` | Clone the given sampler number, copying the play state, position, rate, and key. | integer between 1 and `[App],num_samplers` (inclusive) |
| `LoadTrackFromDeck` | Load the track currently loaded to the given deck number. | integer between 1 and `[App],num_decks` (inclusive) |
| `LoadTrackFromSampler` | Load the track currently loaded to the given sampler number. | integer between 1 and `[App],num_samplers` (inclusive) |
| `eject` | Eject currently loaded track. If no track is loaded the last-ejected track (of any deck) is reloaded. | binary |
| `LoadSelectedTrack` | Loads the currently highlighted track into the deck | binary |
| `LoadSelectedTrackAndPlay` | Loads the currently highlighted track into the deck and starts playing. | binary |
| `show_track_menu` | Toggle the track context menu for the track currently loaded in this deck. The control value is `1` if there is already a menu shown for this deck. The menu can be navigated with the `MoveUp/Down` controls and selected actions or submenus can be activated with `GoToItem`. | Binary |
| `stars_up` | Increase the rating of the currently loaded track (if the skin has star widgets in the decks section). | binary |
| `stars_down` | Decrease the rating of the currently loaded track (if the skin has star widgets in the decks section). | binary |
| `track_color` | Color of the currently loaded track or -1 if no track is loaded or the track has no color. | 3-Byte RGB color code (or -1) |

#### Vinyl control

| Key | Description | Range |
|---|---|---|
| `vinylcontrol_enabled` | Toggles whether a deck is being controlled by digital vinyl. | binary |
| `vinylcontrol_cueing` | Determines how cue points are treated in vinyl control relative mode. | see [value tables](#value-tables) |
| `vinylcontrol_mode` | Determines how vinyl control interprets needle information. | see [value tables](#value-tables) |

#### Waveform

| Key | Description | Range |
|---|---|---|
| `waveform_zoom` | Zooms the waveform to look ahead or back as needed. | 1.0 - 10.0 |
| `waveform_zoom_up` | Waveform Zoom Out | ? |
| `waveform_zoom_down` | Waveform Zoom In | ? |
| `waveform_zoom_set_default` | Return to default waveform zoom level | ? |

### `Sampler`

| Key | Description | Range |
|---|---|---|
| `SaveSamplerBank` | Save sampler configuration. Make currently loaded tracks in samplers instantly available at a later point. | binary |
| `LoadSamplerBank` | Load saved sampler configuration file and add tracks to the available samplers. | binary |

### `MicrophoneN`

`N` is the microphone number, from 1.

| Key | Description | Range | Also in |
|---|---|---|---|
| `main_mix` | Hold value at 1 to mix channel input into the main output. For `[MicrophoneN]` use `[MicrophoneN],talkover` instead. Note that `[AuxiliaryN]` also take `[AuxiliaryN],orientation` into account. | binary | `[AuxiliaryN]` |
| `peak_indicator` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) | binary | `[AuxiliaryN]` |
| `peak_indicator_left` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) for the left channel | binary | `[AuxiliaryN]` |
| `peak_indicator_right` | Indicates when the signal is clipping (too loud for the hardware and is being distorted) for the right channel | binary | `[AuxiliaryN]` |
| `pfl` | Toggles headphone cueing (PFL). | binary | `[AuxiliaryN]` |
| `talkover` | Hold value at 1 to mix channel input into the main output. For `[AuxiliaryN]` use `[AuxiliaryN],main_mix` instead. Note that `[AuxiliaryN]` also take `[AuxiliaryN],orientation` into account. | binary | `[AuxiliaryN]` |
| `volume` | Adjusts the channel volume fader | default | `[AuxiliaryN]` |
| `pregain` | Adjusts the gain of the input | 0.0..1.0..4.0 | `[AuxiliaryN]` |
| `mute` | Mutes the channel | binary | `[AuxiliaryN]` |
| `vu_meter` | Outputs the current instantaneous channel volume | default | `[AuxiliaryN]` |
| `vu_meter_left` | Outputs the current instantaneous deck volume for the left channel | default | `[AuxiliaryN]` |
| `vu_meter_right` | Outputs the current instantaneous deck volume for the right channel | default | `[AuxiliaryN]` |

### `AuxiliaryN`

`N` is the aux input number, from 1.

| Key | Description | Range |
|---|---|---|
| `orientation` | Set channel orientation for the crossfader. | see [value tables](#value-tables) |

### `VinylControl`

| Key | Description | Range |
|---|---|---|
| `Toggle` | Moves control by a vinyl control signal from one deck to another if using the single deck vinyl control (VC) feature. | binary |
| `gain` | Allows to amplify the "phono" level of attached turntables to "line" level. This is equivalent to setting the turntable boost in Options --> Preferences --> Vinyl Control | binary |

### `Recording`

| Key | Description | Range |
|---|---|---|
| `toggle_recording` | Turns recording on or off. | binary |
| `status` | Indicates whether Mixxx is currently recording. | see [value tables](#value-tables) |

### `AutoDJ`

| Key | Description | Range |
|---|---|---|
| `enabled` | Turns Auto DJ on or off. | binary |
| `shuffle_playlist` | Shuffles the content of the Auto DJ playlist. | binary |
| `skip_next` | Skips the next track in the Auto DJ playlist. | binary |
| `fade_now` | Triggers the transition to the next track. | binary |
| `add_random_track` | Adds a random track to the Auto DJ queue. | binary |

### `Library`

| Key | Description | Range | Also in |
|---|---|---|---|
| `MoveUp` | Equivalent to pressing the Up key on the keyboard | Binary | — |
| `MoveDown` | Equivalent to pressing the Down key on the keyboard | Binary | — |
| `MoveVertical` | Move the specified number of locations up or down. Intended to be mapped to an encoder knob. | Relative (positive values move down, negative values move up) | — |
| `ScrollUp` | Equivalent to pressing the PageUp key on the keyboard | Binary | — |
| `ScrollDown` | Equivalent to pressing the PageDown key on the keyboard | Binary | — |
| `ScrollVertical` | Scroll the specified number of pages up or down. Intended to be mapped to an encoder knob. | Relative (positive values move down, negative values move up) | — |
| `MoveLeft` | Equivalent to pressing the Left key on the keyboard | Binary | — |
| `MoveRight` | Equivalent to pressing the Right key on the keyboard | Binary | — |
| `MoveHorizontal` | Move the specified number of locations left or right. Intended to be mapped to an encoder knob. | Relative (positive values move right, negative values move left) | — |
| `MoveFocusForward` | Equivalent to pressing the Tab key on the keyboard | Binary | — |
| `MoveFocusBackward` | Equivalent to pressing the Shift + Tab key on the keyboard | Binary | — |
| `MoveFocus` | Move focus the specified number of panes forward or backwards. Intended to be mapped to an encoder knob. | Relative (positive values move forward, negative values move backward) | — |
| `focused_widget` | Read this control to know which library widget is currently focused, or write in order to focus a specific library widget. | see [value tables](#value-tables) | — |
| `GoToItem` | Triggers different actions, depending on which interface element currently has keyboard focus: | Binary | — |
| `show_track_menu` | Toggle the track context menu for all tracks selected in the current library view. The control value is `1` if there is already a menu shown for the current view. Note that the control is not aware of other track menus, for example those opened by right-clicking track text labels in decks. Only the most recent menu can be navigated with the `MoveUp/Down` controls and selected actions or submenus can be activated with `GoToItem`. | Binary | — |
| `AutoDjAddBottom` | Add selected track(s) to Auto DJ Queue (bottom). | Binary | `[Playlist]` |
| `AutoDjAddTop` | Add selected track(s) to Auto DJ Queue (top). | Binary | `[Playlist]` |
| `AutoDjAddReplace` | Replace the entire Auto DJ Queue with the selected track(s). | Binary | — |
| `font_size_increment` | Increase the size of the library font. If the row height is smaller than the font-size the larger of the two is used. | Binary | — |
| `font_size_decrement` | Decrease the size of the library font | Binary | — |
| `font_size_knob` | Increase or decrease the size of the library font | Relative | — |
| `sort_column` | Indicates the sorting column the track table | see [value tables](#value-tables) | — |
| `sort_column_toggle` | Equivalent to clicking on column headers. A new value sets `[Library],sort_column` to that value and `[Library],sort_order` to 0, setting the same value again will toggle `[Library],sort_order`. | Same as for `[Library],sort_column` or value 0 for sorting according the current column with the cursor on it | — |
| `sort_order` | Indicate the sort order of the track tables. | Binary (0 for ascending, 1 for descending) | — |
| `sort_focused_column` | Sort the column of the table cell that is currently focused, which is equivalent to setting `[Library],sort_column_toggle` to 0. Though unlike that, it can be mapped to pushbuttons directly. | Binary | — |
| `track_color_prev` | Set color of selected track to previous color in palette. | Binary | — |
| `track_color_next` | Set color of selected track to next color in palette. | Binary | — |
| `search_history_next` | Select the next saved search query. Wraps around at the last item to the empty search. | Binary | — |
| `search_history_prev` | Select the previous saved search query. Wraps around at the top to the last item. | Binary | — |
| `search_history_selector` | Select another saved search query. < 0 goes up the list, > 0 goes down. Wraps around at the top and bottom. | -N / +N | — |
| `clear_search` | Clear the search. | Binary | — |

### `Shoutcast`

| Key | Description | Range |
|---|---|---|
| `enabled` | Shows if live Internet broadcasting is enabled. | ? |
| `status` | This control displays whether broadcasting connection to Shoutcast server was successfully established. | binary |

### `Playlist`

| Key | Description | Range |
|---|---|---|
| `SelectPlaylist` | Scrolls the given number of items (view, playlist, crate, etc.) in the side pane (can be negative for reverse direction). | relative value |
| `SelectTrackKnob` | Scrolls the given number of tracks in the track table (can be negative for reverse direction). | relative value |
| `LoadSelectedIntoFirstStopped` | Performs the same action action like `[Library],GoToItem` does when the tracks table has focus and Load Selected Track is set as double-click action in the Library preferences, just regardless of the focus. | binary |
| `SelectNextPlaylist` | Switches to the next view (Library, Queue, etc.). Performs the same action action like `[Library],MoveDown` when the sidebar has focus. | binary |
| `SelectPrevPlaylist` | Switches to the previous view (Library, Queue, etc.). Performs the same action action like `[Library],MoveUp` when the sidebar has focus. | binary |
| `ToggleSelectedSidebarItem` | Toggles (expands/collapses) the currently selected sidebar item. Works regardless which library widget has focus. | binary |
| `SelectNextTrack` | Scrolls to the next track in the track table. Performs the same action action like `[Library],MoveDown` when the tracks table has focus. | binary |
| `SelectPrevTrack` | Scrolls to the previous track in the track table. Performs the same action action like `[Library],MoveUp` when the tracks table has focus. | binary |

### `Controls`

| Key | Description | Range |
|---|---|---|
| `touch_shift` | Once enabled, all touch tab events are interpreted as right click. This control has been added to provide touchscreen compatibility in 2.0 and might be replaced by a general modifier solution in the future. | binary |
| `AutoHotcueColors` | If enabled, colors will be assigned to newly created hotcues automatically. | binary |
| `ShowDurationRemaining` | Represents the current state of the remaining time duration display of the loaded track. | see [value tables](#value-tables) |

### `EffectRack1_EffectUnitN`

`N` is the effect unit number, from 1. `I` is a deck number and `J` a sampler number. Knob-like controls also accept the suffixes `_up`, `_down`, `_up_small`, `_down_small`, `_set_one`, `_set_minus_one`, `_set_zero`, `_set_default`, `_toggle` and `_minus_toggle`, for example `volume_set_zero`.

| Key | Description | Range | Also in |
|---|---|---|---|
| `chain_preset_selector` | Select EffectChain preset. \> 0 goes one forward; \< 0 goes one backward. | +1/-1 | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `clear` | Clear the currently loaded EffectChain in this EffectUnit. | binary | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `enabled` | If true, the EffectChain in this EffectUnit will be processed. Meant to allow the user a quick toggle for the effect unit. | binary, default true | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `focused_effect` | 0 indicates no effect is focused; \> 0 indicates the index of the focused effect. Focusing an effect only does something if a controller mapping changes how it behaves when an effect is focused. | 0..num_effectslots | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `group_[ChannelI]_enable` | Whether or not this EffectChain applies to Deck I | binary | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `group_[Headphone]_enable` | Whether or not this EffectChain applies to the Headphone output | binary | — |
| `group_[Master]_enable` | Whether or not this EffectChain applies to the Main output | binary | — |
| `group_[SamplerJ]_enable` | Whether or not this EffectChain applies to Sampler J | binary | — |
| `loaded_chain_preset` | 0-based index of the currently loaded EffectChain preset. `0` is the empty/passthrough preset, `-1` indicates an unsaved preset (default state of `[EffectRack1_EffectUnitN]`). | integer, -1 .. [`num_chain_presets` - 1] | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `mix` | The dry/wet mixing ratio for this EffectChain with the EngineChannels it is mixed with | 0.0..1.0 | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `next_chain_preset` | Cycle to the next EffectChain preset after the currently loaded preset. | binary | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `prev_chain_preset` | Cycle to the previous EffectChain preset before the currently loaded preset. | binary | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `show_focus` | Whether to show focus buttons and draw a border around the focused effect in skins. This should not be manipulated by skins; it should only be changed by controller mappings. | binary | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `show_parameters` | Whether to show all the parameters of each effect in skins or only show metaknobs. | binary | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |
| `super1` | The EffectChain superknob. Moves the metaknobs for each effect in the chain. | 0.0..1.0 | `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]` |

### `EffectRack1_EffectUnitN_EffectM`

`N` is the effect unit number and `M` the effect slot number, both from 1. `K` is the parameter number, from 1.

| Key | Description | Range | Also in |
|---|---|---|---|
| `clear` | Clear the currently loaded Effect in this Effect slot from the EffectUnit. | binary | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `effect_selector` | Select Effect -- \>0 goes one forward, \<0 goes one backward. | +1/-1 | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `enabled` | If true, the effect in this slot will be processed. Meant to allow the user a quick toggle for this effect. | binary, default true | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `loaded_effect` | 0-based index of the currently loaded effect preset, including the empty/passthrough preset "\-\-\-". | integer, 0 .. [`num_effectsavailable` - 1] | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `next_effect` | Cycle to the next effect after the currently loaded effect. | binary | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `meta` | Controls the parameters that are linked to the metaknob. | 0..1 | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `prev_effect` | Cycle to the previous effect before the currently loaded effect. | binary | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `parameterK` | The scaled value of the Kth parameter. See the [Parameter Values](https://github.com/mixxxdj/mixxx/wiki/Effects-Framework#user-content-parameter-values) section for more information. | double | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `parameterK_link_inverse` | The link direction of the Kth parameter to the effect's metaknob. | bool | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `parameterK_link_type` | The link type of the Kth parameter to the effects's metaknob. | enum | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |
| `button_parameterK` | The value of the Kth parameter. See the Parameter Values section for more information. | double | `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]` |

### `Skin`

| Key | Description | Range |
|---|---|---|
| `show_4effectunits` | Toggle between showing 2 and 4 effect units in the user interface. | binary |
| `show_coverart` | Toggle the display of cover art in the deck sections of the user interface. | binary |
| `show_effectrack` | Toggle the display of the effect rack in the user interface. | binary |
| `show_library_coverart` | Toggle the display of cover art in the library section of the user interface. | binary |
| `show_maximized_library` | Toggle maximized view of library section of the user interface. | binary |
| `show_microphones` | Toggle the microphone and auxiliary section in the user interface. | binary |
| `show_mixer` | Toggle the mixer section in the user interface. | binary |
| `show_preview_decks` | Toggle the preview deck in the user interface. | binary |
| `show_samplers` | Toggle the display of sampler banks in the user interface. | binary |
| `show_settings` | Toggle the skin settings panel in the user interface. | binary |
| `show_spinnies` | Toggle the spinning vinyl widgets in the user interface. | binary |
| `show_vinylcontrol` | Toggle the vinyl control section in the user interface. | binary |

### `Mixer Profile`

| Key | Description | Range |
|---|---|---|
| `xFaderMode` | Select the crossfader mode. A value of 0 selects additive blending, 1 selects constant power blending. | 0 .. 1 |
| `xFaderCurve` | Adjust the steepness of the crossfader curve when using constant power mode. Higher values produce a sharper cut. | 0.6 .. 1000 |
| `xFaderCalibration` | Internal calibration parameter for the constant power crossfader curve, derived from `xFaderCurve`. Not stored in the configuration and not exposed in the preferences dialog. | 0.3 .. 1 |
| `xFaderReverse` | Reverse the crossfader assignment so that decks assigned to the left side are controlled by the right half of the crossfader travel and vice versa. | binary |
| `LoEQFrequency` | Crossover frequency (in Hz) between the low and mid bands of the mixing equalizer. Set in Preferences --> Mixer via the High/Low Shelf EQ slider. | frequency in Hz |
| `HiEQFrequency` | Crossover frequency (in Hz) between the mid and high bands of the mixing equalizer. Set in Preferences --> Mixer via the High/Low Shelf EQ slider. | frequency in Hz |

## From Mixxx source code

Found in the Mixxx source (MIDI learning menu or audio engine). `show_4decks` and `show_waveforms` are provided by skins.

| Group | Key | Description |
|---|---|---|
| `[Master]` | `delay` | Main output delay |
| `[Master]` | `headDelay` | Headphone delay |
| `[Master]` | `boothDelay` | Booth output delay |
| `[Skin]` | `show_4decks` | Switch between showing 2 and 4 decks |
| `[Skin]` | `show_waveforms` | Show or hide the scrolling waveforms |
| `[InternalClock]` | `sync_leader` | Toggle the internal clock as sync leader |
| `[InternalClock]` | `bpm` | Internal leader BPM |
| `[InternalClock]` | `bpm_up`, `bpm_down` | Change internal leader BPM by 1 |
| `[InternalClock]` | `bpm_up_small`, `bpm_down_small` | Change internal leader BPM by 0.1 |

## Value tables

### `ChannelN` `cue_mode`

| Value | compatible hardware |
|---|---|
| 0.0 | Mixxx mode (default) |
| 1.0 | Pioneer mode |
| 2.0 | Denon mode |
| 3.0 | Numark mode |
| 4.0 | Mixxx mode (no blinking) |
| 5.0 | CUP (Cue + Play) mode |

### `ChannelN` `hotcue_X_status`

| Value | Meaning |
|---|---|
| 0 | Hotcue X is not set |
| 1 | Hotcue X is set |
| 2 | Hotcue X is active (saved loop is enabled or hotcue is previewing) |

### `ChannelN` `hotcue_X_type`

| Value | Type |
|---|---|
| 0 | Invalid/Not Set |
| 1 | Hotcue |
| 4 | Saved Loop |

### `ChannelN` `key`

| Value | OpenKey | Lancelot | Traditional |
|---|---|---|---|
| 1 | 1d | 8b | C |
| 2 | 8d | 3b | D♭ |
| 3 | 3d | 10b | D |
| 4 | 10d | 5b | E♭ |
| 5 | 5d | 12b | E |
| 6 | 12d | 7b | F |
| 7 | 7d | 2b | F♯/G♭ |
| 8 | 2d | 9b | G |
| 9 | 9d | 4b | A♭ |
| 10 | 4d | 11b | A |
| 11 | 11d | 6b | B♭ |
| 12 | 6d | 1b | B |
| 13 | 10m | 5a | Cm |
| 14 | 5m | 12a | C♯m |
| 15 | 12m | 7a | Dm |
| 16 | 7m | 2a | D♯m/E♭m |
| 17 | 2m | 9a | Em |
| 18 | 9m | 4a | Fm |
| 19 | 4m | 11a | F♯m |
| 20 | 11m | 6a | Gm |
| 21 | 6m | 1a | G♯m |
| 22 | 1m | 8a | Am |
| 23 | 8m | 3a | B♭m |
| 24 | 3m | 10a | Bm |

### `ChannelN` `loop_anchor`

| Value | Direction |
|---|---|
| 0 | forward |
| 1 | backward |

### `ChannelN` `orientation`

| Value | Meaning |
|---|---|
| 0 | Left side of crossfader |
| 1 | Center (not affected by crossfader) |
| 2 | Right side of crossfader |

### `ChannelN` `sync_mode`

| Value | Meaning |
|---|---|
| 0 | Sync lock disabled for that deck |
| 1 | Deck is sync follower |
| 2 | Deck is sync leader |

### `ChannelN` `vinylcontrol_cueing`

| Value | Meaning |
|---|---|
| 0 | Cue points ignored |
| 1 | One Cue - If needle is dropped after the cue point, track will seek to that cue point |
| 2 | Hot Cue - Track will seek to nearest previous hotcue |

### `ChannelN` `vinylcontrol_mode`

| Value | Meaning |
|---|---|
| 0 | Absolute Mode (track position equals needle position and speed) |
| 1 | Relative Mode (track tempo equals needle speed regardless of needle position) |
| 2 | Constant Mode (track tempo equals last known-steady tempo regardless of needle input |

See Control Mode for details.

### `AuxiliaryN` `orientation`

| Value | Meaning |
|---|---|
| 0 | Left side of crossfader |
| 1 | Center (not affected by crossfader) |
| 2 | Right side of crossfader |

### `Recording` `status`

| Value | Meaning |
|---|---|
| 0 | Recording Stopped |
| 1 | Initialize Recording |
| 2 | Recording Active |

### `Library` `focused_widget`

| Value | writeable | Widget |
|---|---|---|
| 0 |  | none |
| 1 | X | Search bar |
| 2 | X | Tree view |
| 3 | X | Tracks table or root views of library features |
| 4 |  | Context menu (menus of library widgets or other editable widgets, or main menu bar) |
| 5 |  | Dialog (any confirmation or error popup, preferences, track properties or cover art window) |
| 6 |  | Unknown (widgets that don't fit into any of the above categories) |

### `Library` `sort_column`

| Value | Description | Library | Playlist | Crate | Browse |
|---|---|---|---|---|---|
| 1 | Artist | X | X | X | X |
| 2 | Title | X | X | X | X |
| 3 | Album | X | X | X | X |
| 4 | Albumartist | X | X | X | X |
| 5 | Year | X | X | X | X |
| 6 | Genre | X | X | X | X |
| 7 | Composer | X | X | X | X |
| 8 | Grouping | X | X | X | X |
| 9 | Tracknumber | X | X | X | X |
| 10 | Filetype | X | X | X | X |
| 11 | Native Location | X | X | X | X |
| 12 | Comment | X | X | X | X |
| 13 | Duration | X | X | X | X |
| 14 | Bitrate | X | X | X | X |
| 15 | BPM | X | X | X | X |
| 16 | ReplayGain | X | X | X | X |
| 17 | Datetime Added | X | X | X | X |
| 18 | Times Played | X | X | X | X |
| 19 | Rating | X | X | X | X |
| 20 | Key | X | X | X | X |
| 21 | Preview | X | X | X | X |
| 22 | Coverart | X | X | X |  |
| 23 | Position |  | X |  |  |
| 24 | Playlist ID |  | X |  |  |
| 25 | Location |  | X |  |  |
| 26 | Filename |  |  |  | X |
| 27 | File Modified Time |  |  |  | X |
| 28 | File Creation Time |  |  |  | X |
| 29 | Sample Rate |  |  |  |  |
| 30 | Track Color | X | X | X |  |
| 31 | Last Played | X | X | X |  |

### `Controls` `ShowDurationRemaining`

| Value | Meaning |
|---|---|
| 0 | currently showing elapsed time, sets to remaining time |
| 1 | currently showing remaining time , sets to elapsed time |
| 2 | currently showing both (that means we are showing remaining, set to elapsed |

## Mixxx MIDI output

### Read-only controls

#### `App`

| Key | Description | Range |
|---|---|---|
| `gui_tick_50ms_period_s` | A throttled timer that provides the time elapsed in seconds since Mixxx was started. | 0.0 .. n, read-only |
| `gui_tick_full_period_s` | A high-resolution timer that provides the elapsed time in seconds since Mixxx was started. | 0.0 .. n, read-only |
| `indicator_250ms` | Alternates between 0.0 and 1.0 every 250 milliseconds. | binary, read-only |
| `indicator_500ms` | Alternates between 0.0 and 1.0 every 500 milliseconds. | binary, read-only |

#### `Master`

| Key | Description | Range |
|---|---|---|
| `num_effectsavailable` | The number of available effects that can be selected in an effect slot. | integer, read-only |

#### `ChannelN`

| Key | Description | Range |
|---|---|---|
| `end_of_track` | Switches to 1 if the play position is within the end range defined in Preferences --> Waveforms --> End of track warning. | binary, read-only |
| `play_indicator` | Provides information to be bound with the a Play/Pause button e.g blinking when play is possible | binary, read-only |
| `play_latched` | This is set to 1 when the track is playing, but not when previewing (see `play`). | binary, read-only |
| `intro_end_enabled` | 1 if intro end cue is set, (position is not -1), 0 otherwise. | binary, read-only |
| `intro_start_enabled` | 1 if intro start cue is set, (position is not -1), 0 otherwise. | binary, read-only |
| `outro_end_enabled` | 1 if outro end cue is set, (position is not -1), 0 otherwise. | binary, read-only |
| `outro_start_enabled` | 1 if outro start cue is set, (position is not -1), 0 otherwise. | binary, read-only |
| `beat_active` | Indicates, depending on the play direction, how the player is currently positioned to the closest beat. | real number, read-only |
| `file_bpm` | The detected BPM of the loaded track. | positive value, read-only |
| `file_key` | The detected key of the loaded track. | ?, read-only |
| `input_configured` | 1 if there is input is configured for this channel, 0 if not. In the case of `[ChannelN]` it corresponds to Vinyl Control. A configured input is required to enable `[ChannelN],passthrough`. Also in `[MicrophoneN]`, `[AuxiliaryN]`. | binary, read-only |
| `track_loaded` | Whether a track is loaded in the specified deck | binary, read-only |
| `track_samplerate` | Sample rate of the track loaded on the specified deck | absolute value, read-only |
| `track_samples` | Number of sound samples in the track loaded on the specified deck | absolute value, read-only |
| `vinylcontrol_status` | Provides visual feedback with regards to vinyl control status. | 0.0-3.0, read-only |

#### `EffectRack1`

These keys also exist in `[EqualizerRack1]`, `[QuickEffectRack1]`.

| Key | Description | Range |
|---|---|---|
| `num_effectunits` | The number of EffectUnits in this rack | integer, read-only |

#### `EffectRack1_EffectUnitN`

These keys also exist in `[EqualizerRack1_[ChannelI]]`, `[QuickEffectRack1_[ChannelI]]`.

| Key | Description | Range |
|---|---|---|
| `num_chain_presets` | The number of effect chain presets available in this EffectUnit, including the empty/passthrough preset "\-\-\-". | integer, read-only, >=1 |
| `num_effectslots` | The number of effect slots available in this EffectUnit. | integer, read-only |

#### `EffectRack1_EffectUnitN_EffectM`

These keys also exist in `[EqualizerRack1_[ChannelI]_Effect1]`, `[QuickEffectRack1_[ChannelI]_Effect1]`.

| Key | Description | Range |
|---|---|---|
| `loaded` | Whether an Effect is loaded into this EffectSlot | binary, read-only |
| `num_parameters` | The number of parameters the currently loaded effect has. | integer, read-only, 0 if no effect is loaded |
| `num_parameterslots` | The number of parameter slots available. | integer, read-only |
| `num_button_parameters` | The number of button parameters the currently loaded effect has. | integer, read-only, 0 if no effect is loaded |
| `num_button_parameterslots` | The number of button parameter slots available. | integer, read-only |
| `parameterK_loaded` | Whether or not the Kth parameter slot has an effect parameter loaded into it. | binary, read-only |
| `parameterK_type` | The type of the Kth parameter value. See the Parameter Value Types table. | integer, read-only |
| `button_parameterK_loaded` | Whether or not the Kth parameter slot has an effect parameter loaded into it. | binary, read-only |
| `button_parameterK_type` | The type of the Kth parameter value. See the Parameter Value Types table. | integer, read-only |

### Other controls

**Decks, samplers and preview decks** (`[ChannelN]`, `[SamplerN]`, `[PreviewDeckN]`; not every key exists for every player type)

| Category | Controls |
|---|---|
| Playback | `play`, `reverse`, `repeat`, `slip_enabled` |
| Track | `duration`, `track_color` |
| Position | `playposition` (elapsed and remaining time can be computed with `duration`) |
| Tempo and beats | `bpm`, `visual_bpm`, `local_bpm`, `rate`, `rateRange`, `rate_dir`, `rate_ratio`, `beat_distance`, `beat_closest`, `bpmlock`, `quantize` |
| Sync | `sync_enabled`, `sync_leader`, `sync_mode` |
| Key and pitch | `key`, `visual_key`, `visual_key_distance`, `keylock`, `pitch`, `pitch_adjust` |
| Main cue | `cue_point`, `cue_indicator`, `cue_mode` |
| Hotcues | `hotcue_X_status`, `hotcue_X_type`, `hotcue_X_color`, `hotcue_X_position`, `hotcue_focus` |
| Intro and outro | `intro_start_position`, `intro_end_position`, `outro_start_position`, `outro_end_position` |
| Loops and jumps | `loop_enabled`, `loop_start_position`, `loop_end_position`, `loop_anchor`, `beatloop_size`, `beatloop_X_enabled`, `beatjump_size` |
| Mixer | `volume`, `pregain`, `mute`, `pfl`, `orientation` |
| Meters | `vu_meter`, `vu_meter_left`, `vu_meter_right`, `peak_indicator`, `peak_indicator_left`, `peak_indicator_right` |
| Scratch and jog | `scratch2`, `scratch2_enable`, `scratch_position`, `scratch_position_enable`, `jog`, `wheel`, `rateSearch` |
| Vinyl and input | `vinylcontrol_enabled`, `vinylcontrol_mode`, `vinylcontrol_cueing`, `passthrough` |
| View | `waveform_zoom` |

**Everything else**

| Group | Controls |
|---|---|
| `[Master]` | `crossfader`, `balance`, `gain`, `booth_gain`, `booth_enabled`, `headGain`, `headMix`, `headSplit`, `headEnabled`, `enabled`, `latency`, `duckStrength`, `talkoverDucking`, `delay`, `headDelay`, `boothDelay` |
| `[Main]` | `vu_meter`, `vu_meter_left`, `vu_meter_right`, `peak_indicator`, `peak_indicator_left`, `peak_indicator_right` |
| `[App]` | `num_decks`, `num_samplers`, `num_preview_decks`, `num_microphones`, `num_auxiliaries`, `samplerate`, `audio_latency_usage`, `audio_latency_overload`, `audio_latency_overload_count` |
| `[InternalClock]` | `bpm`, `sync_leader` |
| `[MicrophoneN]` | `talkover`, `main_mix`, `volume`, `pregain`, `mute`, `pfl`, `vu_meter`, `vu_meter_left`, `vu_meter_right`, `peak_indicator`, `peak_indicator_left`, `peak_indicator_right` |
| `[AuxiliaryN]` | `orientation` |
| `[EffectRack1_EffectUnitN]` | `enabled`, `mix`, `super1`, `focused_effect`, `loaded_chain_preset`, `show_focus`, `show_parameters`, and the `group_[...]_enable` routing keys |
| `[EffectRack1_EffectUnitN_EffectM]` | `enabled`, `loaded_effect`, `meta`, `parameterK`, `button_parameterK`, `parameterK_link_type`, `parameterK_link_inverse` |
| `[EqualizerRack1_[ChannelI]_Effect1]` | `parameterK` (EQ knobs; usually 1 low, 2 mid, 3 high) and `button_parameterK` (kills) |
| `[QuickEffectRack1_[ChannelI]]` | `super1` (filter / quick effect knob), `enabled` |
| `[Library]` | `focused_widget`, `sort_column`, `sort_order` |
| `[AutoDJ]` | `enabled` |
| `[Recording]` | `status` |
| `[Shoutcast]` | `enabled`, `status` |
| `[VinylControl]` | `gain` |
| `[Controls]` | `touch_shift`, `AutoHotcueColors`, `ShowDurationRemaining` |
| `[Skin]` and `[Mixer Profile]` | All settings listed in those sections |

**Other**

| Item | Notes |
|---|---|
| Button and action controls | `hotcue_X_activate`, `beatsync`, `LoadSelectedTrack`, etc. Report a press or request, not a lasting state |
| Script data | Script variables (layers, shift state), `engine.getSetting`, `engine.isScratching`, ping replies, version numbers |
