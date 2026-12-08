# Splat code: differences between working and current versions (2026-12-03)

Compared from git only. Nothing was run on hardware and no code was changed.

The working versions, as reported by you:

- the Bag2 Splat Companion
- the Bag3 wand Splat host at 11-18 (`87507bd1`)
- the `Chat_to_Tap_Doggle` branch (`543fb98c`)

The current commit (`demo-12-2`) does not work at all.

## Summary

- **The BLE driver is the same in all of them.** The command bytes, `playSound` and `noteOn` all match.
- **Where they differ:**
  - **Note and stop code:** `splat_api.py` changes how notes are stopped.
  - **Startup program:** on the current commit, the Splats are run by a new Companion `main.py` instead of the wand.
- **What hasn't been read yet:** the new `main.py`, `espnow_manager.py`, `hubtype.py` and `device_cfg.py`.

## 1. Bag2 compared with Bag3 11-18

Both versions are reported as working.

### The same

**Command bytes.** The command constants in `ble_splat.py` are identical:

| Command | Bytes |
|---|---|
| `PLAY_SOUND` | `00 20` |
| `NOTE_ON` | `00 40` |
| `NOTE_OFF` | `01 40` |
| `SOUND_OFF` | `02 00` |
| `ALL_TASKS_OFF` | `04 00` |
| `SET_LEDS` | `01 50` |

**Command functions.** `playSound`, `noteOn`, `noteOff`, `soundOff`, `allTasksOff` and `setLEDsON` are the same line for line.

**Animal sound.** `playSound(index, 255)` writes `00 20 <index> FF`.

| Sound | Index | Sound | Index |
|---|---|---|---|
| cat | 19 | duck | 24 |
| chicken | 20 | elephant | 25 |
| cow | 21 | horse | 26 |
| dog | 22 | goat | 28 |
| pig | 23 | | |

**Note.** `noteOn(note, 127, 4, 17)` writes `00 40 <note> 04 7F 11`.

| Note | C | D | E | F | G | A | B |
|---|---|---|---|---|---|---|---|
| Value | 0 | 2 | 4 | 5 | 7 | 9 | 11 |

These values come from Bag2's Companion `main.py`. Bag3 adds `note_c_high`, which is note 0 one octave up.

### Different

| | Bag2 Companion | Bag3 11-18 |
|---|---|---|
| Write spacing | 20 ms | 50 ms (`splat_link.py`) |
| Splats per device | 1 | up to 4 (`splat_link`, `splat_hub`, `splat_host`) |
| A note plays until | the Splat button is released (`noteOff` for each note, then `allLEDsOff` and `soundOff`) | the next note or `off()` (`noteOff` only) |
| `off()` sends | `allLEDsOff`, then `soundOff` | `noteOff`, then `allTasksOff`, then `allLEDsOff` |
| A failed send is printed | always | only when verbose |

### Other Bag2 findings

**Two sets of note values.** The archived Jan 2026 wand code (`legacy_jan26_wand_ble_splat_ctrl.py`) used a different set:

| | Notes C D E F G A B | Velocity | Instrument |
|---|---|---|---|
| Bag2 Companion | 0 2 4 5 7 9 11 | 127 | 17 |
| Jan 2026 wand code | 1 3 6 7 10 13 15 | 255 | 16 |

**`Bag2/Code/Splat Companion/ble_splat.py` is the wrong file.** It contains the wand's `ble_splat_ctrl.py`, which has no `OpenSplat` class. The real driver is `Bag2/Code/lib/ble_splat.py`.

## 2. `Chat_to_Tap_Doggle` compared with 11-18

`ble_splat.py`, `splat_link.py`, `splat_hub.py` and `splat_api.py` are identical. Doggle's Splat code is the 11-18 code, still in `Wand Module/lib/`.

## 3. Current commit (`demo-12-2`) compared with `Chat_to_Tap_Doggle`

### Moved without changes

`ble_splat.py`, `splat_link.py` and `splat_hub.py` moved from `Wand Module/lib/` to `SplatCompanions/lib/`. Their contents are identical.

### `splat_api.py` changed (+32 / −7 lines)

1. **Notes stop themselves.** With `NOTE_MS = 400`, `poll()` stops each note 400 ms after it starts.
2. **Every note stop sends more.** It is now `noteOff`, then `soundOff`. Before, it was `noteOff` only.
3. **An animal sound stops a playing note first.** `sound()` now calls `_note_off()` before `playSound`. If a note is playing, that adds `noteOff` and `soundOff` before the sound.
4. **`off()` sends more.** It is now:
   1. `noteOff`
   2. `soundOff`, only if no note was playing
   3. `allTasksOff`, gated by the new `OFF_SENDS_ALLTASKS`, which is set to True
   4. `allLEDsOff`

The code comment says a held note droned on hardware, and that `noteOff` alone didn't stop it.

**A guess, not tested:** the added `soundOff` and `noteOff` writes are 50 ms apart. They can land next to a new note or sound and cut it off. That would explain notes not being heard, but not a device that does nothing at all.

### The Splats are run by a different program

**Removed from the wand:**

| File | Lines |
|---|---|
| `splat_host.py` | 376 |
| `splatpair.py` | 537 |
| `ble_splat.py` | 577 |
| `splat_link.py` | 263 |
| `splat_hub.py` | 229 |
| `games/host_splattag.py` | 110 |
| `tools/devtests/test_splat_host.py` | 348 |

**Changed or added in `SplatCompanions/`:**

| File | Change | Lines |
|---|---|---|
| `main.py` | the diff counts it as a rename of `MiniSplatCompanion/main.py`, with changes | about 300 changed |
| `espnow_manager.py` | changed | +43 / −? |
| `hubtype.py` | changed | +22 |
| `mini_splat.py` | changed | 34 changed |
| `stubs.py` | changed | 22 changed |
| `device_cfg.py` | new | 74 |
| `tests/` | new | about 1,500 |

If the device does nothing at all, the cause is more likely in this new startup path than in `splat_api.py`. That covers the order of imports before ESP-NOW and BLE come up (see the AGENTS.md memory rule), the device role and the pairing. None of it has been read yet.

## Other 11-18 notes (from commits)

**`400ccfe9` (11-17).** A host wand drops back to player after 2 boots in a row with no Splat. It counts them in the file `/host_nosplat`, and the log shows `back to player`.

**`3c897264` (11-17).** A code push that arrives mid-game is now pulled after the game ends. It doesn't touch the BLE code.

**The 11-18 debrief.**

- The host wand booted with 4 Splats and ran a game.
- The other Splat findings are about usability: the device count, and setup being unclear.

## Next checks

1. **Diff `SplatCompanions/main.py`** against the Doggle wand's Splat-host startup: imports before the radio comes up, role, and pairing.
2. **Bench test `splat_api.py`.** Put Doggle's `splat_api.py`, which is the 11-18 version, on the Companion. That separates the note and stop changes from the startup changes.
