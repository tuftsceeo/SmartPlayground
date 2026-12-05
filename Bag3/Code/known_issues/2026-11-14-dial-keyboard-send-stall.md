---
title: Dial distribute fails just after the keyboard is built (D2); TypeError lines after a soft reset (D3)
date: 2026-11-14
status: open (not reproduced; S11 bench steps never run)
devices: [BroadcastDial]
components: [BDialFirmware/bdial_server.py, BDialFirmware/station_ui.py, BDialFirmware/code_link.py, m5ui port.py]
code:
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/station_ui.py
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/code_link.py
open:
  - D2 cause not confirmed (screen work vs memory); 2026-12-04 bench shows main DRAM nearly full after boot
  - D3 source unknown
  - S11 hands-on block not yet run
keywords: [keyboard, distribute, schedule queue full, code_req, ENX offer, timeout, send_fail, soft reset, TypeError, LVGL, S11]
related:
  - Bag3/STRESS_TEST_FINDINGS_2026-11-14.md (D2, D3, S11 step 1)
  - Bag3/Code/docs_and_design/2026-11-14-stress-test-prep-plan.md (S11)
---

# Dial: distribute fails just after the keyboard is built, 2026-11-14

Draft from one hands-on session (ChatBroadcast, Dial, two wands). Not yet reproduced.

## D2: what was seen
- With the keyboard open, a distribute to two wands failed for both. The Dial sent both pushes
  (`why: pushed`), but neither wand's request arrived (no `[ENX] offer`). Both timed out after 30 s.
- The Dial printed `RuntimeError: schedule queue full` from its screen timer.
- The failure came about 14 s after the keyboard was first built. Free memory dropped from about
  53 KB to 27 KB at the build.
- After a USB reconnect, with no restart and the keyboard still open (about 160 s after the
  build), the same send worked. One wand needed retries (`send_fail=2`).

## D2: what the code suggests (not confirmed)
- The main loop takes **one** ESP-NOW message per pass (`code_link.poll`), from a 1024-byte
  receive buffer.
- The keyboard's rim labels are rotated and drawn through an LVGL layer, so building and
  repainting the page is slow. m5ui runs the LVGL handler through `micropython.schedule` from a
  timer. "schedule queue full" means those handlers are not keeping up.
- Best guess: right after the build, LVGL work holds up the main loop, so wand requests queue
  up and some are lost. Low free memory (GC pauses) may add to it.

## D2: test (S11 steps 2-3)
Restart the Dial, open the keyboard and send at once; send while turning the dial; send again
2 minutes later. Record free memory and "schedule queue full" for each. If only the first fails:
hold a distribute until the keyboard build finishes, or don't schedule a screen update while one
is pending. If memory is the cause, report the numbers and stop.

## D3: what was seen
Right after the soft reset that ends a raw-REPL game upload, about 20 lines of
`TypeError: '' object isn't callable` and `'bool' object isn't callable` came before the
program's first output, then USB dropped. Source unknown. S11 step 4 captures these lines.
A game sent over the JSON link (S5 step 4, `game_upload.py`) does no soft reset, so it should not
trigger D3; the raw-REPL fallback still can.

## 2026-11-16: upload no longer moves the screens (commit ed11e36, branch ccr-f088eeaa-v7hily)
`do_games_rescan` updates the index and replies at once, but the screen reload and the
IDLE/WRITE change wait (`_apply_rescan`) until `Station.serving()` is true (HOME, GAMES or TAGS
with no held result), checked each main-loop pass. A teacher on the keyboard or a result screen
stays put. IDLE/WRITE is only reported; it does not gate serving. Host-tested only
(`tools/test_game_upload.py`); not yet run on hardware. Fallback if the bench block fails:
make `supportsJsonUpload` in `ChatBroadcast/js/device/jsonGameUpload.js` return `false`
(back to raw-REPL upload, which restarts the Dial and can still trigger D3).

## 2026-11-19: outcome

The S11 bench steps were not run before the test. On 2026-11-17 another agent reported a JSON upload of 10 games, a distribute to 3 wands and a slot replace from the Dial with no stall seen (`Bag3/STRESS_TEST_UNATTENDED_2026-11-17.md`, "Earlier today"); the keyboard was not part of that run. D2 and D3 stay open.

## 2026-12-04: Dial memory after boot (hw_bench, read-only, Dial 3C:DC:75:EE:50:94 at `dbb274ea`)
From `tools/devtests/hw_bench/REPORT.md` and `NOTES.md` (H2); not a D2 reproduction.
- The log shows the main 240 KB IDF DRAM region with 2236 B free after boot, largest block 1536 B,
  minimum ever free 216 B. Largest IDF block anywhere 7680 B. GC free about 60 KB.
- The boot log has no figure from before the radio comes up, so headroom at bring-up is unknown.
- 20/20 reset boots reached the main loop; 3 took about 62 s to break into with Ctrl-C.
- ESP-NOW echo over 75 min with no keyboard open: 0.71% lost, all in the first ~15 min, no reset.
Bearing on D2: the radio and LVGL share that region, so "memory" stays a live candidate beside
screen work. Compare with `docs_and_design/2026-09-23-ap-memory-order.md`. Not worked (open issue).
