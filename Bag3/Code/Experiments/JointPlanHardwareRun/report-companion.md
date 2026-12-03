# Splat companion hardware tests: report for oversight

Branch `joint-hw-run` (code under test: `joint-claim-splat` a894211c, merged in). Date 2026-12-02.
Every step, with log references, is in [results.md](results.md). "User" means the person at the
bench saw it; "log" means the serial or controller log shows it.

Devices: Splat companion B4:3A:45:80:CC:1C with Splat AB:42:00:00:5D:D0; Dial (controller A,
host 5094); Box (controller B); wand W-8A8FD8 (B4:3A:45:8A:8F:D8).

## Result

| Test (hardware-run-companion.md) | Result | Evidence |
|---|---|---|
| Update and boot | PASS | log |
| 3. Device list: Not assigned | PASS | controller replies |
| 4. Claim from a wand tap | PASS | Mine on A, Other controller on B; survives a reset |
| Status lights: ID code breathing | PASS | user |
| ID code colours (purple, red, blue) | PASS | user |
| ID code on the Splat, 3 bands | PASS (after a layout change, below) | user photos |
| 5. Find Me, idle | PASS | user: cat once, short; companion blinked ~5 s |
| 5. Find Me during a game | PASS (log) | game stops, Find Me, same game restarts 5.4 s later; user heard the cat |
| 5. Find Me from the Box (not the owner) | PASS (log) | companion ignored it |
| 6. Edit (set_config) | PASS | A reports nk/sh/co; user: lights still show the ID code |
| 7. Controller start (`jumpin`) | PASS | log + user (one random colour per game, cat per press) |
| 8. Download a `_splat` game | FAIL once, then PASS | try 1 stalled at chunk 0/10; retry worked in 742 ms |
| 9. Mid-game tap, game not installed (`rainbow`) | PASS | user saw the red flash 3 times; log `not installed` |
| 9. Mid-game tap, game on both (`jumpin`) | PASS (after fixes below) | companion idle, `jumpin` started on the wand only; wand log shows the sticker read with the hook set; the companion then reports `r: jumpin`; user: worked |
| Wand Splat symbol after a sticker tap (user request) | PASS | user, W-8A8FD8 |
| Splat LED layout (`splatmap`) | DONE | user photos; indexes run clockwise from the lower-left arm, even = inner, odd = outer |

Antenna: onboard kept; it measured 11–27 dB better than external, so most likely no external
antenna is fitted.

Not tested: low-battery blink (battery near 100 %), the download lights, `splatping` press,
step 9's "tap again within 2 s does nothing" (the wand read only the first tap), other short flashes on the companion lights.

## Failures

1. **Find Me note chime droned (fixed by removal).** The Find Me chime played a loud, long tone
   ("like a fog horn") that the note off did not stop. It stopped after `jumpin`'s `unit.off()`
   or a companion reset; which one is unknown. Bag2's stop also sent `soundOff`; Bag3's `off()`
   does not. All notes were removed from the companion and its test games; only the cat sound
   is used (e81b6b8f).
2. **Download try 1 stalled** at chunk 0/10 (`frames=0`); the Dial's pull event said role
   `wand`, slug null, why `idle`. An immediate retry worked. Intermittent; not in known_issues.
3. **`jumpin` lost Splat sticker taps** on W-8A8FD8. Two causes:
   - the wand's `/jumpin.py` was an old version (8121 B vs repo 8414 B) with its own tag read
     that bypasses `nfc_reader`; copying the repo file fixed detection;
   - in the repo, `splat_join` fired only from `NfcReader.read_command`, not from
     `read_ndef_text`, which `jumpin`, `color_quest`, `freeze_dance` and `splatecho` use. Fixed in
     3c6d0b9d; confirmed on hardware (3 clean reads, hook set).
   Other staging wands may also carry stale root game files: earlier hash checks covered only
   `lib/` and `wand_main.mpy`.
4. **set_config skips invalid fields silently.** `fleet.set` with lowercase values was acked
   (`acked: true`) but stored nothing. Valid values (capitals, `SHAPE_*` / `ID_COLORS` names)
   worked.

## Firmware changes made during the run (for the owning sessions)

The user allowed firmware edits partway through, then withdrew that permission ("you are no
longer permitted to edit the code"). Changes on `joint-hw-run`:

| Commit | Tree | Change | Owner |
|---|---|---|---|
| e81b6b8f | SplatCompanions | cat sound only; no notes in Find Me, `jumpin`, test games | S2 |
| 9a4dc791, 084f0a34 | SplatCompanions | `mini_splat.SEGMENTS` = `((0,1,2,3,13), (4,5,6,11,12), (7,8,9,10))`: left/middle/right bands of about equal area, from the user's marked photo | S2 |
| 21a30c2b | Wand Module | Splat symbol (blue border, white 3x3) for 1 s after a sticker tap | S1 |
| 3c6d0b9d | Wand Module | `nfc_reader.read_ndef_text` calls the `on_splat` hook | S1 |

## Device state now (not matching the repo)

- **Companion** runs a quiet bench copy of `main.py` (`main_quiet_bench.py`: Find Me sound
  off, at the user's request for no sounds). **Restore `SplatCompanions/main.py` before
  handing back.** It also has `splatmap` installed and the config nk SPLAT1 / STAR / GREEN.
- **W-8A8FD8** has `wand_main.mpy` (21a30c2b), `lib/nfc_reader.py` (3c6d0b9d) and the repo
  `jumpin.py`. It is running through an in-memory logging launcher (not saved); a reset clears it. A `stop` was broadcast from it once (ESPNowManager in the REPL) to idle the companion.
- Other staging wands (W-862EA8, W-8628FC) have none of these.

## Questions for oversight

1. Keep the equal-area `SEGMENTS`? It is a 5/5/4 split by area, not by LED count.
2. Should set_config reply with the fields it skipped?
3. Should Bag3 `off()` also send `soundOff`, and should notes return only once a 1 s stop is
   proven? User rule: every note must be followed by an off within 1 s.
4. Should deploys check root game files, not only `lib/` and `wand_main.mpy`?
5. The download stall on try 1: worth a known_issues note?
6. Open from earlier: companion reports `g: []` without built-in `jumpin`; duplicate scan
   replies; wand replies over 240 B on serial.
