---
title: Splat soundOff and allTasksOff are persistent mutes
date: 2026-12-03
status: fixed in all Bag3 splat_api copies (SplatCompanions, Wand Module, Stations/SplatCompanion, Experiments/SplatAuthoringRows, Simulator/vendor); no live Bag3 driver can send either command since 2026-12-24; Bag2 open
devices: [Splat (OpenSplat BLE), Mini Splat companion (ESP32-C6)]
components: [splat_api, ble_splat, Splat Piano]
code:
  - Bag3/Code/SplatCompanions/lib/splat_api.py
  - Bag3/Code/SplatCompanions/lib/ble_splat.py
  - Bag3/Code/lib/ble_splat.py
  - Bag3/Code/Stations/SplatCompanion/Companion/lib/ble_splat.py
  - Bag3/Code/Wand Module/lib/splat_api.py
  - Bag3/Code/Stations/SplatCompanion/Companion/splat_api.py
  - Bag3/Code/Simulator/vendor/lib/splat_api.py
  - Bag2/Code/Splat Companion/ble_splat.py
open:
  - Bag2 Splat Companion sends soundOff (main.py, ble_splat.py). Fielded; not changed.
  - Whether a muted Splat plays animal sounds. The user reported hearing them right after soundOff on 2026-12-03 (tests C3, R2) and said on 2026-12-23 that soundOff mutes all sounds. Not resolved.
  - Nothing clears a mute a Splat arrives with (from a Bag2 device or old firmware) until a game or Find Me plays a sound.
  - Other commands untested (identifySplat, playRecordedSound, LEDS_OFF 04 20, playLEDSequence, flashLEDs, readBattery); readSwitches/allLEDsOff/keepAlive side effects unknown.
  - Splats sleep after ~2 min with no BLE traffic (user report); whether keepAlive prevents it is untested.
keywords: [soundOff, allTasksOff, mute, silent, no sound, first note only, playSound, setVolume, noteOff, 02 00, 04 00, splat_piano]
---

# Splat soundOff and allTasksOff are persistent mutes

**Never send `soundOff` (02 00) or `allTasksOff` (04 00) to a Splat to end a note.** Either one
mutes every later note. The Splat stays muted, across reconnects, until it gets a `playSound`.
`setVolume` does not undo it, and neither do companion resets or a power cycle of the Splat
(user report, 2026-12-23). Stop notes with `noteOff` (01 40 + the same four bytes as the noteOn).

This took most of a day (2026-12-03) to find, because the symptom looks like a dead
library, dead pairing or wrong note bytes: the first note of a session plays, then
nothing.

## Symptoms

- A game plays its first note, then is silent (splat_piano: sound on the first press only).
- A known-good scale script goes silent after any run that sent soundOff or allTasksOff.
- All BLE writes return True (write-without-response), and the LEDs still change.

## Confirmed (blue Splat 7C:34, companion usbmodem1101; user heard)

| Sent | Heard |
|---|---|
| scale; soundOff; scale | first yes, second silent |
| scale; allTasksOff; scale | first yes, second silent |
| setVolume(255); scale (while muted) | silent |
| playSound(any, vol); scale (while muted) | sound, then scale |
| scale with noteOn/noteOff only, repeatedly | always plays |

## Recovery

`playSound(19, 0)` (a quiet cat), then `setVolume(255)`. playSound's second byte sets the
Splat's overall volume, not just that sound's, so restore it with setVolume. Index 1 is a
harsh high-pitched noise; avoid it.

The reports disagree on animal sounds while muted. On 2026-12-03 the user heard them straight
after `soundOff` (tests C3 and R2); on 2026-12-23 the user said `soundOff` mutes every sound.
Both agree that notes are muted. The rule is the same either way: never send it.

## Fix

`SplatCompanions/lib/splat_api.py`: `note_off()` sends noteOff only, and `off()` is gone
(2026-12-23). The three live copies of `ble_splat.py` have neither command, and their low-level write
refuses 02 00 and 04 00. setVolume is sent on every connect
(`/splat_volume.txt` on the companion overrides 255 for bench testing). Held notes:
`note(name, hold=True)` plus `note_off()`.

Evidence and logs: `Experiments/JointPlanHardwareRun/2026-12-03-splat-soundoff-report.md`,
`joint-hw-run results.md`.
