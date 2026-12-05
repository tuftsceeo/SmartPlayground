# Splat notes: what worked on 2026-12-03 and how it differs from the failed Bag3 runs

Branch demo-12-2 @ c51ec601. Evidence: `joint-hw-run results.md` (last three sections) and `logs/`.

## Result

A Bag3 Mini Splat companion (usbmodem1101, ESP32-C6) played a full C-major scale twice on Splat AB:42:00:00:7C:34 (the user reported "perfect"). First with Bag3's own `SplatCompanions/lib/ble_splat.py`, unchanged, driven directly from the REPL; then through the companion's own `SplatHub`/`SplatLink` (50 ms pacing, direct connect) with no button polling or keep-alive. The user reported both played. Bag2's `ble_splat.py` also played a note on both bench Splats (7C:34 and 88:ED). These are the first notes these two Splats have played (the user reported).

## How the working runs differ from the failed ones

| | Working runs (today, bench Splats) | Failed Bag3 runs |
|---|---|---|
| Target Splat | 7C:34 / 88:ED, picked by MAC after a scan and confirmed by colour | All of today's REPL tests from usbmodem101 went to 71:7E (that companion's `/splat_mac.txt`), which was **not on the bench**: weakest signal in the scan (−84), and it did not connect in the colour check |
| Code path | `OpenSplat` alone: connect, setLEDsON, noteOn/noteOff, disconnect | The companion program: `MiniSplat` → `SplatGroup`/`SplatAPI` → `SplatHub` → `SplatLink` → `OpenSplat` |
| Traffic besides notes | none | `SplatAPI.poll()` sends `readSwitches` every 150 ms (`SWITCH_POLL_MS`) and `keepAlive` every 2.5 s (`KEEPALIVE_MS`). My first two REPL tests today called `splat.poll()`, so they had this traffic too |
| Note timing | noteOn, then the caller's noteOff 400–500 ms later | Game notes go through `SplatAPI.note()`: auto-off after `NOTE_MS` = 400, and with `OFF_SENDS_ALLTASKS = True` the off is followed by `allTasksOff` |
| Write pacing | 20 ms (`ble_splat._WRITE_PACE_MS` default) | 50 ms (`splat_link` overrides it on import) |
| Connection | `gap_scan` then `gap_connect` with stack defaults | Discovery by `SplatHub`, then `connect_direct()` by address; scan gate; IRQ events routed by connection handle |
| Splat buttons | not pressed; one stray press notification logged in one Bag2 run | Game runs triggered notes from Splat presses |

Bag2 (Mar–May 2026, worked) never polled the Splat's buttons and never triggered notes from a press. Its notes say "Splat button notifications corrupt the note engine".

## What this does and does not show

- Shown: Bag3's `ble_splat.py` command bytes and write path play notes and a scale on a present Splat. The library itself is not corrupted, and the companion's `/lib` copies match the repo.
- Shown: the companion's `SplatHub`/`SplatLink` connection path and its 50 ms pacing play the scale. They are not the cause.
- Shown: today's silent REPL results came from a Splat that wasn't on the bench. They are not evidence about Bag3's code.
- Not shown: which layer silenced notes in the earlier game runs (Splat Piano on 71:7E and 5D:D0, when the Splats were present). Candidates, most likely first:
  1. Button polling (`readSwitches` every 150 ms) or presses triggering notes. This matches the Bag2 note; Bag2 recipe steps 6–7 test it directly.
  2. `SplatAPI.note()`'s off sequence (`allTasksOff` after each note).
- Unexplained: three runs addressed to 71:7E were reported heard (Bag2 lib, Bag3 lib, and red/green). With 71:7E not on the bench, these can't be explained and are marked unconfirmed.

## Suggested next tests (one Splat, blue 7C:34 via usbmodem1101)

1. Done: companion link path, no polling, played (`logs/splat-linkscale-blue-script.py`).
2. Same, plus `readSwitches` every 150 ms during and before the scale.
3. Same, with the user pressing the Splat before the scale.
4. Same, with each note ended by `SplatAPI`'s off sequence (`allTasksOff` after the note-off).
5. Splat Piano as shipped.

The first of these that goes silent names the layer.

## Setup notes

- Companion usbmodem101 is still pinned to 71:7E (not on the bench); usbmodem1101 to 7C:34. Neither file was changed.
- Stopping a companion program with Ctrl-C (any `mpremote exec`/`run`) runs `close_all()`: it disconnects the Splat and blocks reconnects until reset.
