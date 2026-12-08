# Joint HW run results — demo-12-2 @ b753d1ca (2026-12-03)

| Step | Device / port | Result | Evidence |
|---|---|---|---|
| A1 copy | M5Paper remote, /dev/cu.usbserial-5B1F0126401 | Done: main.py, ui.py, espnow_manager.py, remote_games.py → /flash/ (all four differed; remote_games.py was new) | mpremote cp output |
| A2 boot | M5Paper remote | Log shows UIFlow V2.4.3 banner, `ESPNow: active (MAC: 5C:01:3B:0D:BE:94)`, no traceback in 25 s. Six `i2c.master: port has not been initialized` lines from firmware before banner. | serial_monitor 25 s |
| A3 screen | M5Paper remote | Not confirmed — awaiting user | — |
| A4 controller scan | M5Paper remote | Not run — no controller connected | — |
| B1 version | Capsule 1, /dev/cu.usbmodem101 | STOP: reads MicroPython v1.27.0-dirty (2026-11-18), machine 'M5STACK Capsule with ESP32-S3-FN8' (UIFlow special), not v1.28.0 ESP32_GENERIC_S3. Nothing copied; awaiting user decision on flashing. | mpremote exec sys.version |
| B2 version | Capsule 2, /dev/cu.usbmodem1101 | STOP: reads MicroPython v1.27.0-dirty (2026-11-18), machine 'M5STACK Capsule with ESP32-S3-FN8' (UIFlow special), not v1.28.0 ESP32_GENERIC_S3. Nothing copied; awaiting user decision on flashing. | mpremote exec sys.version |
| B decision | both Capsules | User chose to keep UIFlow (v1.27.0-dirty) instead of flashing v1.28.0. Two esptool attempts made the ports drop; nothing was erased. | user, esptool output |
| B1 copy | Capsule 1, usbmodem101 | main.py, jumpin.py, stubs.py, mini_splat.py → /flash/; capsule_boot.py → /flash/boot.py; lib/*.py → /flash/libs/ (UIFlow has no /lib; /flash/libs is on sys.path); /flash/hubtype.txt = splat_capsule. G3/G14 question unanswered. | mpremote cp, readback |
| B2 copy | Capsule 2, usbmodem1101 | Same as B1. | mpremote cp, readback |
| B1/B2 boot | both Capsules | FAIL: `import main` → leds.py line 35 `ImportError: no module named 'neopixel'`. UIFlow build has no neopixel module. Boot log after reset not captured (USB re-enumerates). LED/power-hold/pairing checks not run. | mpremote exec import main |
| B fix copy | both Capsules | origin/demo-12-2 @ c931d24c capsule_neopixel.py → /flash/libs/neopixel.py (extracted with git show; local checkout not pulled because of a pre-existing unresolved conflict in logs/wand-updates.log) | mpremote cp |
| B1 boot (fix) | Capsule 1, usbmodem101 | STOP: neopixel import now passes; banner "Mini Splat Companion 0.2.0 (splat_capsule)", `ESPNow: active (MAC 48:27:E2:E3:AB:0C)`, then `MemoryError: memory allocation failed, allocating 1336 bytes` at splat_link.py:34 (via splat_hub.py:30 ← mini_splat.py:14 ← main.py:596 _boot). Run via `mpremote exec "import main"`, not a cold boot. | mpremote exec |
| B2 boot (fix) | Capsule 2, usbmodem1101 | STOP: same path; `ESPNow: active (MAC 48:27:E2:E3:AC:78)`, then `MemoryError ... allocating 584 bytes` at splat_link.py:34. | mpremote exec |
| B pins | both Capsules | User reports nothing wired to G3 or G14. | user |
| B cold boot | both Capsules | User reports LED stays white on both after unplug/replug. No log captured (boot output lost during USB re-enumeration). Afterwards both consoles silent and no raw REPL (Ctrl-C ignored). Dropped by user before step 2 (.mpy); no further changes made. | user, serial probe |

# Splat note audio test — demo-12-2 @ 6e20058d (2026-12-03)

| Step | Device / port | Result | Evidence |
|---|---|---|---|
| 1 copy | Mini Splat companion, /dev/cu.usbmodem101 | PASS: SplatCompanions/lib/splat_api.py → :/lib/splat_api.py (reset, resume cp, reset). Log shows Splat AB:42:00:00:71:7E connected. The user reported the Splat shows the companion's 3 colours. | logs/splat-audio-testA.log |
| 2 start | via Broadcast Box, /dev/cu.usbmodem3101 | PASS: splatsoak_splat.py not used (it plays no note on press). Sent `fleet.start splat_piano` to the Box; Box acked B4:3A:45:80:C0:20; companion log shows `game_start splat_piano` at 343 s. | Box reply, logs/splat-audio-testA.log |
| 3 Test A (OFF_SENDS_ALLTASKS = True) | companion | FAIL: the user reported 0 of 10 presses made a note (a note played only when the note was first assigned to the Splat); the user reported the colour changed on every press. Log shows no [ERR] lines or relinks after game_start (Splat Piano prints nothing per press). | logs/splat-audio-testA.log |
| 4 Test B (OFF_SENDS_ALLTASKS = False) | companion | NOT RUN: scratch copy deployed and splat_piano started, then the user redirected to the meow debug before pressing. | logs/splat-audio-testB.log (boot only) |
| 5 meow debug (user request) | companion | PASS for sound: scratch splat_piano with pad.sound("cat") in place of pad.note(); repo splat_api.py. The user reported all 10 presses meowed, each cut off very fast. Log shows only 4 `piano press` lines for 10 presses. | logs/splat-audio-meow.log |
| 6 timing debug (user request) | companion | FAIL: scratch splat_piano holds each note min 1 s / max 5 s; scratch splat_api.py NOTE_MS = 5000, OFF_SENDS_ALLTASKS = True. The user reported no sound at all. Log shows 5 `piano press: note note_c -> True` lines (writes queued), stops at 1 s, 2.8 s and 5 s, no [ERR]. | logs/splat-audio-timing.log |
| 7 Test B on timing build | companion | FAIL: OFF_SENDS_ALLTASKS = False, notes held 1–5 s. The user reported no note on any press. Log shows 9 `piano press: note note_c -> True`, no [ERR]. Read-back confirmed the device loads /lib/splat_api.py with NOTE_MS 5000, OFF_SENDS_ALLTASKS False. | logs/splat-audio-timingB.log |
| 8 REPL raw commands | companion, game stopped, fresh BLE link | FAIL for notes: the user reported only step 1 (playSound cat) made a sound. Silent: raw noteOn C 1 s with nothing before it (twice), after soundOff, after allTasksOff, noteOn G instrument 0, noteOn ended by soundOff. Log shows every write returned True (write-without-response; no Splat acknowledgement). | logs/splat-audio-repl.log |
| restore | companion | Original device splat_piano.py and repo splat_api.py (6e20058d) copied back and reset; read-back matches. Debug builds kept outside the repo in the session scratchpad. | mpremote cp, cmp |
| step 5 [ERR] search | all logs | No `[ERR] splat` lines in any saved log. | grep |

# Splat note follow-up, REPL — demo-12-2 @ 6e20058d (2026-12-03)

Mini Splat companion usbmodem101; scripts run with `mpremote resume run` after a fresh BLE link. Every write returned True (write-without-response; no Splat acknowledgement).

| Test | Splat | Result | Evidence |
|---|---|---|---|
| 1 setVolume(255), noteOn(0,127,4,17) 0.5 s, noteOff, soundOff | AB:42:00:00:71:7E | FAIL: the user reported no note | logs/splat-note-t1.log |
| 2 noteOn(1,255,4,16) 0.5 s, noteOff, soundOff (Bag2 wand values) | AB:42:00:00:71:7E | FAIL: the user reported no note | logs/splat-note-t2.log |
| 3 Test 2 after setVolume(255) | AB:42:00:00:71:7E | FAIL: the user reported no note | logs/splat-note-t3.log |
| 4 Test 1 after the user power-cycled the Splat | AB:42:00:00:71:7E | FAIL: the user reported no note | logs/splat-note-t4.log |
| 5 Test 1 on a second Splat (/splat_mac.txt removed with the user's OK, auto-paired) | AB:42:00:00:5E:9F | FAIL: the user reported no note | logs/splat-note-t5.log |
| restore | companion | /splat_mac.txt restored to AB:42:00:00:71:7E, companion reset | mpremote cp/cat |

# Splat note power-cycle test, REPL — demo-12-2 @ c51ec601 (2026-12-03)

Mini Splat companion usbmodem101, Splat AB:42:00:00:71:7E. Scripts run with `mpremote resume run` against the stopped program's `splat` (MiniSplat) object. Write pacing 50 ms (unchanged); commands at least 100 ms apart. Times are the companion's `ticks_ms`; host clock in each log. No stop commands except where listed. allTasksOff() was never needed (nothing stuck).

Method note: stopping the program with Ctrl-C runs `close_all()`, which disconnects the Splat and sets its scan gate to refuse reconnects. Each script restored the gate (`L.scan_gate = splat._gate`), serviced the link until ready, then sent. The link also drops while the REPL sits idle; each script reconnects first.

| Step | Commands (companion ms) | Result | Evidence |
|---|---|---|---|
| 1 | Splat power-cycled by the user; log showed `SplatLink: ready` (connects=1); program stopped (close_all disconnected it); reconnected in script (connects=2), ~1.3 s | — | logs/splat-pc-s2.log |
| 2 | noteOn(0,127,4,17) 636671 → True; noteOff 637218 → True | not heard: the user reported no note | logs/splat-pc-s2.log |
| 3 | ~27 s after step 2 (pause to ask, not 1 s). noteOn(0,127,4,17) 664462 → True; noteOff 664965 → True | not heard | logs/splat-pc-s3.log |
| 4 (first try) | link had dropped while idle (~11 min); noteOn(4,127,4,17) 1329728 → False; noteOff → False. Not delivered; not counted | — | logs/splat-pc-s4.log |
| 4 | reconnected (connects=3). noteOn(4,127,4,17) 1338099 → True; noteOff 1338645 → True | not heard | logs/splat-pc-s4b.log |
| 5 | user power-cycled; reconnected (connects=4). soundOff() 1412382 → True; noteOn(0,127,4,17) 1413384 → True; noteOff 1413885 → True | not heard | logs/splat-pc-s5.log |
| 6 | user power-cycled; reconnected (connects=5). noteOn(1,255,4,16) 1446084 → True; noteOff 1446632 → True | not heard | logs/splat-pc-s6.log |
| 6b (user request) | user power-cycled; reconnected (connects=6); waited 10 s after ready. noteOn(0,127,4,17) 1575049 → True; noteOff 1575565 → True | not heard | logs/splat-pc-s6b.log |
| 7 | plain `mpremote reset`; log shows `Splat: pinned AB:42:00:00:71:7E`, `SplatLink: ready ... (connects=1)`, `Splat connected` at 7.7 s | PASS | logs/splat-pc-s7.log |

Conclusion: neither (a) nor (b) is supported on this Splat. No note was heard on the first note after a power-cycle with no soundOff sent (steps 2, 6, 6b), so the first note does not play here either. Writes are write-without-response; True means queued, not acknowledged.

# Splat note, Bag2 recipe and Bag2 library — demo-12-2 @ c51ec601 (2026-12-03)

Companion usbmodem101 (program stopped), Splat AB:42:00:00:71:7E. Step scripts used only `SplatLink.service()`: no readSwitches or keepAlive except where listed. Correction to the previous section: its scripts called `splat.poll()`, which sends keepAlive every 2.5 s and readSwitches every 150 ms, so that test was not free of polling.

| Step | Commands (companion ms) | Result | Evidence |
|---|---|---|---|
| 1 | program stopped (close_all); user power-cycled; reconnected (connects=2) | — | logs/splat-b2-s1.log |
| 2 (first try) | noteOn(1,255,4,16) 1735876 → True, 0.2 s after ready | not counted: the user reported the Splat was still pairing (takes ≥ 20 s) | logs/splat-b2-s2.log |
| 2 | 25 s after ready. noteOn(1,255,4,16) 1806704 → True; noteOff 1807206 → True | silent | logs/splat-b2-s2b.log |
| 3 | user power-cycled (silent rule); 25 s after ready (connects=3). noteOn(1,255,4,16) 2329924 → True; noteOff 2330427 → True | not asked: the user stopped the run | logs/splat-b2-s3.log |
| 4–7 | not run: user redirected to a code investigation | — | — |
| device check | /lib ble_splat, splat_link, splat_api, splat_hub read back from the companion: identical to the repo | — | mpremote cp, diff |
| Bag2 lib, try 1 | Bag2/Code/lib/ble_splat.py verbatim, sent by `mpremote run` (nothing written to flash). connect() timed out at 40 s (Splat not advertising); writes False | not delivered | logs/splat-bag2lib.log |
| Bag2 lib, try 2 | user power-cycled. connect True 3308726; setLEDsON red 3308726; 25 s wait (one button notification `pressed=True` logged); noteOn(1,255,4,16) 3333727 → True; noteOff 3334229 → True; setLEDsON green 3334530 → True | **heard**: the user reported it went red (after a long delay), a note played, then it went green | logs/splat-bag2lib-b.log, logs/splat-bag2lib-test.py |

Finding: the same companion and Splat play a note with Bag2's ble_splat.py and do not with the Bag3 companion's code path (SplatLink/SplatHub over Bag3's ble_splat.py). The note bytes are the same in both, so the difference is in how Bag3 connects, or in Bag3's changes to ble_splat.py.
| Bag3 ble_splat only | Bag3/Code/SplatCompanions/lib/ble_splat.py verbatim (no splat_link/splat_hub), same script shape; first disconnected the Bag2 test object (its disconnect() turns BLE off, so this connect started a fresh stack). User power-cycled. connect True 3437792; setLEDsON red 3437792; 25 s wait; noteOn(1,255,4,16) 3462794 → True; noteOff 3463295 → True; setLEDsON green 3463597 → True | **heard**: the user reported red, a note, then green | logs/splat-bag3lib.log, logs/splat-bag3lib-test.py |

Finding: Bag3's ble_splat.py plays the note too. The silent path is the companion's SplatLink/SplatHub link, or the BLE stack state it runs on (both library tests ran on a freshly restarted BLE stack; the silent runs used the stack the companion brought up at boot).
| link test (71:7E) | companion's MiniSplat on the fresh stack; ready (direct) 3630739; red, 25 s, noteOn(1,255,4,16) 3655741, noteOff, green: all True | no answer: the user redirected (below) | logs/splat-linktest.log |

**Correction (found after the rows above):** companion 101 is pinned to AB:42:00:00:71:7E, and that Splat was **not on the bench**. Every test in this section and the three sections before it went to 71:7E. Its silent results say nothing about whether notes work. The three "heard" reports above were also sent to 71:7E by MAC and can't be explained; treat them as unconfirmed.

# Splat identification and note tests on bench Splats — demo-12-2 @ c51ec601 (2026-12-03)

Two Mini Splat companions (ESP32-C6): usbmodem101 (B4:3A:45:80:C0:20, /splat_mac.txt AB:42:00:00:71:7E) and usbmodem1101 (B4:3A:45:86:1C:8C, /splat_mac.txt AB:42:00:00:7C:34).

| Step | What was done | Result | Evidence |
|---|---|---|---|
| scan | 15 s passive BLE scan from 101 | 4 Splats advertising: 7C:34 (RSSI −46), 88:ED (−51), 20:60 (−76), 71:7E (−84) | logs/splat-scan-1.log, logs/splat-scan-script.py |
| colour ID | connected to each in turn from 101 and lit 7C:34 blue, 88:ED yellow, 20:60 magenta, 71:7E cyan | 7C:34, 88:ED, 20:60 connected; 71:7E timed out (15 s). The user reported seeing blue and yellow: **bench Splats are 7C:34 (blue) and 88:ED (yellow)** | logs/splat-colourid.log |
| round 1, Bag2 lib | user power-cycled both; both re-lit (blue/yellow). Bag2/Code/lib/ble_splat.py verbatim + red, 25 s, noteOn(1,255,4,16), 0.5 s, noteOff, green, disconnect. Blue via 1101: noteOn 474527, noteOff 475028; yellow via 101: noteOn 506206, noteOff 506708; all True | **heard on both**: the user reported red, a note, green on each | logs/splat-r1-bag2-blue.log, logs/splat-r1-bag2-yellow.log |
| round 2, Bag3 lib | blue via 1101: connected, red 556226; stopped by the user during the 25 s wait; no note sent | not run | logs/splat-r2-bag3-blue.log |
| scale, Bag3 lib | blue via 1101. Bag3 SplatCompanions/lib/ble_splat.py verbatim (20 ms pace, no SplatLink/SplatHub, no readSwitches/keepAlive). connect 616420, blue, 1 s, then C D E F G A B C5 = notes 1 3 6 7 10 13 15 (oct 4), 1 (oct 5), velocity 255, instrument 16: each noteOn, 400 ms, noteOff, 150 ms. First noteOn 617422, last noteOff 621693; all True | **heard**: the user reported "perfect" | logs/splat-scale-blue.log, logs/splat-scale-blue-script.py |
| scale, link path | blue via 1101. Companion's own SplatHub/SplatLink from /lib (50 ms pace, direct connect), pinned to 7C:34; only SplatLink.service() between commands: no readSwitches or keepAlive. ready 522942; blue; 1 s; same scale, first noteOn 523943, last noteOff 528234; all True; no button events | **heard**: the user reported the scale played | logs/splat-linkscale-blue.log, logs/splat-linkscale-blue-script.py |
| reset | plain reset of both companions | 1101: log shows `Splat: pinned AB:42:00:00:7C:34`, `SplatLink: ready ... (connects=1)`. 101: log shows heartbeats (program running); still pinned to 71:7E, which is not on the bench | logs/splat-reset-1101.log, logs/splat-reset-101.log |

These are the first notes these two Splats have played (the user reported).

## Splat tone check, 2026-12-03 (demo-12-2 @ 7f78493f, companion usbmodem1101 → blue Splat 7C:34)

| Step | What | Result | Logs |
|---|---|---|---|
| 1 | Copied SplatCompanions/lib/splat_api.py (b8e1d11e note values 1 3 6 7 10 13 15, velocity 255, instrument 16) to 1101 `:/lib/`, reset | Read-back identical; `/splat_mac.txt` still AB:42:00:00:7C:34 (unchanged) | logs/splat-tone-copy-1101.log |
| 2a | `fleet.start splat_piano` via the Box (3101) to B4:3A:45:86:1C:8C | Box acked; companion refused: "needs 1 Splat(s), 0 connected". The Splat had gone to sleep. The user reports Splats sleep after about 2 min with no BLE traffic, so long idle periods need a heartbeat (note for later). | logs/splat-tone-box.log, logs/splat-tone-piano-1101.log |
| 2b | User power-cycled both Splats; link came up at 201 s; `fleet.start` resent | Box acked; log shows `game_start splat_piano` at 351 s. User pressed 10 times: **note on first press only**, then silent. The log has no per-press lines. | same |
| 3 (replaces planned 3–4) | Round test, same note C ×4 per round, one command added per round: red noteOn/noteOff; yellow +soundOff; green +allTasksOff; blue +allLEDsOff; purple +readSwitches/keepAlive | All writes True. No per-colour answer from the user. Afterwards the user reported no sound at all, and suspects soundOff (02 00) mutes the Splat until something re-enables it. | logs/splat-bisect-blue.log, logs/splat-bisect-blue-script.py |
| R1 | Green LEDs, setVolume(255), then the ground-truth scale | Went green, **silent** | logs/splat-recover1.log, logs/splat-recover1-script.py |
| R2 | Yellow LEDs, playSound(1,255), then the ground-truth scale | **Heard**: a very unpleasant high-pitched sound, then the scale | logs/splat-recover2.log, logs/splat-recover2-script.py |
| R3 | Red LEDs, plain ground-truth scale (no playSound) | **Heard** the scale; sound stays restored | logs/splat-recover3.log, logs/splat-recover3-script.py |

Working reading (not yet confirmed by a direct soundOff-then-scale test): soundOff leaves the Splat's note engine silent; setVolume does not undo it, but playSound does. splat_api.py sends soundOff after every note (_note_off) and in off(), which fits splat_piano playing only the first press.
| C1 | Blue LEDs scale; soundOff; purple LEDs scale | User: **blue heard, purple silent**. soundOff mutes notes: **confirmed**. | logs/splat-confirm-soundoff.log, logs/splat-confirm-soundoff-script.py |
| C2 | Green LEDs, playSound(1,255), scale (restore) | No answer; the user asked for a less abrasive unmute instead | logs/splat-restore.log, logs/splat-restore-script.py |
| C3 | Purple soundOff; cyan playSound(19 cat, vol 0); scale | User: cat heard, then scale, **both quiet but audible**. playSound unmutes; vol 0 doesn't silence it and appears to lower the overall volume. | logs/splat-unmute0.log, logs/splat-unmute0-script.py |
| C4 | White LEDs, setVolume(255), scale | User: **loud again**. setVolume restores loudness but (R1) doesn't unmute after soundOff. | logs/splat-vol255.log, logs/splat-vol255-script.py |

Finding: `soundOff` (02 00) mutes notes until the next `playSound`. `setVolume` sets loudness only. The companion's splat_api.py sends soundOff after every note and in off(), which is why splat_piano plays only its first press.
| F1 | splat_api.py without soundOff, deployed to 1101 (read-back identical), reset, splat_piano | User: silent. Plain scale afterwards also silent, so the Splat was muted. | logs/splat-fix-copy-1101.log, logs/splat-fix-piano-1101.log, logs/splat-fix-checkscale.log |
| T | Green: playSound(19,40) + setVolume(255) + scale; allTasksOff; purple: scale (run twice) | 2nd run, user: **green yes, purple silent**. allTasksOff is also a persistent mute. | logs/splat-alltasks.log, logs/splat-alltasks-2.log, logs/splat-alltasks-script.py |
| F2 | Unmuted (cat vol 40, setVolume 255). OFF_SENDS_ALLTASKS=False deployed (read-back identical), reset, splat_piano | User: **notes on every press** | logs/splat-unmute-quiet.log, logs/splat-fix2-copy-1101.log, logs/splat-fix2-piano-1101.log |

Report: 2026-12-03-splat-soundoff-report.md
| V0 | splat_api.py sends setVolume(SOUND_VOLUME) on each connect; `/splat_volume.txt` = 0 on 1101 (bench only; delete it for games → 255). splat_piano | User: **quiet note on every press**; note does not sustain while held (expected: NOTE_MS 400). | logs/splat-vol0-copy-1101.log, logs/splat-vol0-piano-1101.log |
| H1 | splat_api.py: note(name, hold=True) + note_off(), HOLD_MAX_MS 3000 safety stop. Device-only /games/splat_piano.py patched to hold=True (before/after copies in logs/). Volume 0. | User: **note holds while pressed, stops on release** | logs/splat-held-copy-1101.log, logs/splat-held-piano-1101.log, logs/splat_piano-device-before.py, logs/splat_piano-device-held.py |
