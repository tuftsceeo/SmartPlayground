# Splat notes: soundOff and allTasksOff are persistent mutes (2026-12-03)

> **Remember this.** `soundOff` (02 00) and `allTasksOff` (04 00) **mute every later note** on a Splat until it receives a `playSound`. They are not "stop this note". End notes with `noteOff` only. This cost most of a day of debugging: the symptom (the first note plays, then silence, while every BLE write returns True) looked like broken pairing, a corrupted library or wrong note bytes. Known-issue note: `Bag3/Code/known_issues/2026-12-03-splat-soundoff-alltasksoff-mute.md`.

## How the day went

1. Morning: power-cycle and Bag2-recipe note tests were all silent or unconfirmed. They were addressed to 71:7E, a Splat not on the bench.
2. Bench Splats identified by colour (blue 7C:34, yellow 88:ED). Bag2 lib, Bag3 lib and companion link-path scales all played. These used noteOn/noteOff only.
3. splat_piano through the Box: first press only.
4. A round test added the game's commands one at a time. Afterwards the Splat was silent everywhere, including the known-good scale.
5. The user suspected soundOff. setVolume did not recover it; playSound did.
6. Direct test: scale, soundOff, scale. The second scale was silent. Fix 1 removed soundOff; the game was still silent.
7. Direct test: scale, allTasksOff, scale. The second scale was silent. Fix 2 removed allTasksOff; a note played on every press.
8. Added: setVolume on connect, a bench volume of 0 via `/splat_volume.txt`, and held notes (`note(name, hold=True)`). All confirmed by the user.

For oversight. Bench: companion usbmodem1101 (B4:3A:45:86:1C:8C), pinned to the blue Splat AB:42:00:00:7C:34. Branch demo-12-2. Everything heard was reported by the user; logs are in `logs/`, and the table rows are in `joint-hw-run results.md`.

## Result

- `soundOff` (02 00) **mutes all later notes** on the Splat. It stays muted until the next `playSound`. `setVolume` does not undo it.
- `allTasksOff` (04 00) **does the same**.
- The companion's `splat_api.py` sent `soundOff` after every note, and both commands in `off()`. That is why `splat_piano` played only the first press.
- **Fixed** in `Bag3/Code/SplatCompanions/lib/splat_api.py`:
  - `_note_off()` sends `noteOff` only.
  - `off()` sends no `soundOff`.
  - `OFF_SENDS_ALLTASKS` now defaults to False.
  - A comment marks both commands as persistent.
  - Host tests are updated; `tests/test_companion.py` passes.
- With the fix deployed on 1101, the user pressed the Splat 10 times in `splat_piano` and reported **a note on every press**.

## Evidence (user reports)

| Run | Sent | Heard |
|---|---|---|
| splat_piano, old api | per press: soundOff, allTasksOff, allLEDsOff, noteOn; noteOff + soundOff after 400 ms | first press only |
| C1 | scale (blue LEDs), soundOff, scale (purple LEDs) | blue yes, purple silent |
| R1 | setVolume(255), then the scale | silent (still muted) |
| R2 / R3 | playSound(1,255), then the scale; then the plain scale | sound + scale; then the scale |
| C3 | soundOff; playSound(cat, vol 0); scale | cat and scale, both quiet but audible |
| C4 | setVolume(255), then the scale | loud again |
| T (2nd run) | quiet cat + setVolume + scale (green); allTasksOff; scale (purple) | green yes, purple silent |
| splat_piano, both fixes | per press: allLEDsOff, noteOn, setLEDs; noteOff after 400 ms | a note on every press |

The second byte of `playSound` appears to set the Splat's overall volume, not just that one sound's: notes stayed quiet after vol 0 until `setVolume(255)`. Recovery from a mute: `playSound(19, 0)` (a quiet cat), then `setVolume(255)`.

## Splat commands: what is and isn't understood

| Command | Bytes | Status |
|---|---|---|
| noteOn / noteOff | 00 40 / 01 40 + (note, octave, velocity, instrument) | Works. Note values 1 3 6 7 10 13 15 give the C–B scale (not MIDI). Velocity and instrument meanings untested. noteOff ends the note cleanly (scale). |
| soundOff | 02 00 | **Persistent mute** (confirmed). Do not send. |
| allTasksOff | 04 00 | **Persistent mute** (confirmed). Its intended effect (stopping animations) is untested. |
| playSound | 00 20 + (index, vol) | Plays a built-in sound and unmutes. vol sets the overall volume. Index 1 is a harsh high-pitched noise; 19 is a cat. |
| setVolume | 01 10 + vol | Restores loudness; does not unmute. |
| setLEDsON / setLEDs | 01 50 | Works. |
| allLEDsOff | 03 00 | In the fixed game, notes still play. Not tested on its own. |
| readSwitches | 05 00 | Polled every 150 ms in the fixed game, and notes still play. Its effect on the Splat is otherwise unknown. |
| keepAlive | 01 00 | Sent every 2.5 s. The user reports Splats sleep after about 2 min of BLE silence. Whether keepAlive prevents that is untested. |
| identifySplat, playRecordedSound, LEDS_OFF (04 20), playLEDSequence, flashLEDs, readBattery | various | Not tested today. |

## Not done / open

- Held notes: done (`note(name, hold=True)`, 3 s safety stop); the user heard notes hold and stop on release. The game change is on the device only.
- Other repo copies still send allTasksOff (Wand Module, Stations/SplatCompanion, Experiments/SplatAuthoringRows, Simulator/vendor, which also sends soundOff) and Bag2 sends soundOff. None changed; listed in the known-issue note.
- Other copies were not changed: `Wand Module/lib/splat_api.py` (if any) and Bag2. The game code is a device-only file, `/games/splat_piano.py` on 1101, which is not in the repo.
- Only one Splat (7C:34) was tested. The yellow Splat (88:ED) and companion 101 were not.
- 1101 runs the fixed api; the repo copy differs from it only by a comment reflow.
- Splat sleep after about 2 min idle: a heartbeat is needed during long gaps (noted for later).
