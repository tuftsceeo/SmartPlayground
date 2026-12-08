# Local hardware agent status

Updated: 2026-12-04 04:02

Devices (ports from the user): wands on /dev/cu.usbmodem101 and /dev/cu.usbmodem1101 (one old, one new),
Broadcast Dial on /dev/cu.usbmodem3101. MACs: 101 = B4:3A:45:8A:97:58, 1101 = B4:3A:45:8A:8F:D8, 3101 = Dial 3C:DC:75:EE:50:94. The user did not name a spare wand: H5 runs
only if a wand's MAC is B4:3A:45:8A:9F:84 (the spare in the shared plan), otherwise it is skipped.

In progress: none. **Done.** See REPORT.md.

| Task | State |
|---|---|
| H1 baseline | done (NOTES.md) |
| H2 radio memory | done (NOTES.md) |
| H3 ESP-NOW loss/delay | done: 0.61% / 0.71% lost over 75 min (NOTES.md) |
| H4 boot loop | done: Dial 20/20, wands 50/50 and 49/50 (one NFC Bad ACK self-reboot each; see REPORT.md) |
| H5 Find Me on spare | skipped: no spare wand connected (MACs B4:3A:45:8A:97:58, B4:3A:45:8A:8F:D8) |
| End check | done: all devices hash-identical to H1, running firmware |

## Round 2 (addendum 2026-12-04)
- 13:50 UTC H6 started. Dial 3C:DC:75:EE:50:94: backed up /flash/bdial_server.py (sha 04df98b4…, matches H1) to logs/backup_dial/;
  copied origin/12_3_fixes bdial_server.py (C7 card.exit, sha 05379f21…, 40326 B; device hash matches). File stays on the Dial.
- H6 H2 again: the log shows boot to identity+mode, 10 heartbeats/60 s, no traceback. 240264-byte region: free 2228, largest 1536,
  minfree 212 (H1: 2236 / 1536 / 216). logs/h6_boot_3101.txt, logs/h6_h2_3101.txt.
- H5b: user said yes, wand B4:3A:45:8A:97:58 (port 101). Wand 1101 (8F:D8) being swapped for a Splat companion for H7.
- Now: H6 card mode with the user (ChatBroadcast from this worktree on :8001).
- 13:57 UTC H6 card mode, first try: NOT exercised. Console shows fleet.scan id 2 answered ok directly (no not_serving, no card.exit, no "press back").
  Retrying with the user holding the Dial on the tag-writing screen.
- H5b started: wand 101 (97:58) backed up (sha 2593fece…, = H1) to logs/backup_wand101/, 12_3_fixes wand_main.mpy copied (abe4618e…); booted, no [ERR].
  Waiting for the user to start a game on it.
- Companion on 1101 = B4:3A:45:80:CC:1C (SPLAT1). One `mpremote run h1_baseline.py` read (logs/h7_h1_companion.txt), then reset; serial_monitor only from here.
- Order change: H6 step 5 (20 Dial resets) moved after H7 because Chrome holds the Dial port for H7.
- 14:13 UTC H6 card mode PASS (user held the Dial on a card-writing screen of an example game): console shows tx card.exit id 25 ->
  rx {"type":"ok","radio":true,"cmd":"card.exit"}, then fleet.scan id 26 ok, 13 devices listed, no "press back" text.
  The Dial's not_serving reply to the first scan is not in the captured console (app sends card.exit only after it).
- Device swap: user replaced wand 97:58 on port 101 with B4:3A:45:80:C3:E8 (old "PlaygroundV5" firmware, source main.py, no wand_main.mpy;
  app shows it as X-80C3E8 "Needs update", cannot be claimed). 97:58 left with the 12_3_fixes wand_main.mpy (NOT restored yet; backup in logs/backup_wand101/).
  The log shows no Find Me during its melody game, so H5b has no result yet.
- User asked to update 80:C3:E8 to current code. deploy.py, mpremote, esptool hard reset + Ctrl-C, and wand_breakin.py all failed to get a REPL:
  the log shows the old firmware ignores Ctrl-C. Waiting for the user to stop it by hand.
- 14:25 UTC wand B4:3A:45:80:C3:E8 updated (user's request): user stopped it with Thonny during boot; one mpremote resume call copied all 44
  flash_manifest files from origin/12_3_fixes (incl. wand_main.mpy abe4618e…); hash check: all 44 match; 15 old non-manifest files left in place
  (lib/wand.py, lib/program_runtime.py, jumpin.py, ...). After reset the log shows Boot complete + identity with the current games list, no traceback.
  For DEVICE_VERSIONS (cloud agent): 80:C3:E8 = 12_3_fixes wand bundle. Logs: logs/c3e8_*.
- PROMPT_update_agent_questions.md written for the user (files missing on 80:C3:E8; game_tags behind on 97:58 / 8F:D8).

### H7 game 1 "Star Shake" (wand+display) — send refused
- Prompt: "When a kid shakes their wand, show a star on the big display". Chat: "The display needs no game file for this."
- Sim 60 s: the radio log shows the wand broadcasting {"type":"show","icon":"star"} 4x; sim display stayed green square, no error line. Chat not told.
- Send to Dial: Send click returns with toast "The wand file sends "show" messages, but no file of the game reads them. Use the same message type in every file."
  (send-time cross-file check in confirmSend). Not sent; no hardware run. Sim and the send check disagree: the sim showed no error.

### H7 game 2 "Heart Colors" (wand+display) — sent, started; card input not exercised
- Prompt: "Each wand picks a random color. When a kid taps a card, the big display shows a heart in that color." Chat gave wand + display files, card "heart".
- Sim 60 s: tapping the heart tag → wand tag "heart", broadcast {"type":"heart_colors","from":"wand","c":"blue"}; sim display drew a blue heart. No error lines. Chat not told anything (nothing to tell).
- Send 14:30 UTC: Dial games.rescan ok (games: 1 active=heart_colors), Dial → mode WRITE. Distribute to only D-868748 + W-80C3E8 (others unticked to keep it quiet):
  dist_done ok 2/2; fleet.start → D-868748 acked. Wand C3:E8 log (logs/h7_g2_wand_C3E8.txt): getcode via espnow, [ENX] OK heart_colors.py 1871 B in 832 ms,
  game_start, "heart_colors does not take 8 arguments; trying 7", then 60 s of heartbeats only, no Traceback. Display not on USB: only its start ack is visible.
- Sim vs hardware: no disagreement seen, but no card was tapped on hardware (I can't), so the heart path is unexercised there.

### H7 game 3 "Frog Splat" → sent as "Frog Tap" (wand+Splat) — ISSUES #2
- Prompt: "When a kid taps the frog card with their wand, the Splat lights up green and makes a frog sound." Chat: no frog sound, so it quacks; wand also shows a happy face.
- Sim 60 s: frog tag → wand broadcast {"type":"frog_splat","from":"wand","e":"frog"}; multi-device view: sim Splat turned green. No error lines. Chat not told anything.
  (Single-device view shows only the wand; the Splat reaction is visible only in "View Multiple Device Simulation".)
- Send: name refused (ISSUES #2); renamed "Frog Tap" in the dialog, sent ok (Dial games: 2). Distribute to SPLAT1 (B4:3A:45:80:CC:1C) + W-80C3E8 only: dist_done 2/2.
  Wand log (logs/h7_g3_wand_C3E8.txt): heart_colors game_end, getcode frog_tap 1650 B in 733 ms, game_start. Companion log (logs/h7_g3_comp_CC1C.txt):
  getcode frog_tap 1088 B in 1955 ms, game_start; Start on 1 → game_end + game_start (restart, 22 s later). 60 s: heartbeats only, 0 Tracebacks on either.
- Sim vs hardware: no disagreement seen; no card tap or Splat press on hardware (I can't), so the frog path is unexercised there.

### H7 game 4 "Color Match" (wand+Splat) — sent, started on both
- Prompt: "Kids shake their wand to send a color to the Splat. Then they run and press the Splat to see if it matches their wand."
- Sim 60 s (multi-device view): Shake → wand broadcast {"type":"color_match","from":"wand","e":"send","c":"turnblue"}; Splat dot turned blue; Splat press → Splat showed blue. No error lines. Chat not told anything.
- Send ok first try. Distribute SPLAT1 + W-80C3E8: dist_done 2/2, fleet.start acked by SPLAT1.
  Wand (logs/h7_g4_wand_C3E8.txt): frog_tap game_end, getcode color_match 2355 B in 1060 ms (one "ESPNow: send err ... ETIMEDOUT" mid-pull, gets=2, pull OK), game_start.
  Companion (logs/h7_g4_comp_CC1C.txt): getcode 1244 B in 620 ms, game_start, then Start → game_end + game_start 20 s later (same restart as game 3). 0 Tracebacks.
- Sim vs hardware: no disagreement seen; no shake/press on hardware.

### H7 game 5 "Rainbow Steps" (Splat-only request) — sent, running
- Prompt: "A Splat game: each time a kid presses the Splat it changes to the next rainbow color and plays a higher note." Chat also wrote a wand file
  (the wand copies the color; "Tap the game card on your wand").
- Sim 60 s (multi view): Splat red at start; press → orange (wand 5x5 orange), press → yellow-orange. Sim log shows no Splat lines (Splat sends aren't logged) and no errors.
- Send ok. Distribute: dialog "2 devices are full. Each device holds 3 games. Pick a slot" — picked slot 2 (Frog Tap, my test game; slot 1 would have removed
  Splatmap from SPLAT1). dist_done 2/2. "Start on 1" NOT pressed this time: both started on the pull alone (wand game_start 14:43:39, companion 14:43:41). 0 Tracebacks.
- User saw (user report): Splat red with red waiting animation, wand screen off — the same as the sim before the first press.
- 14:50 UTC user report: "the color game looks great" (said while Rainbow Steps was the game running on SPLAT1 + W-80C3E8).
- 14:46 UTC my :8001 tab reloaded to the magic-code screen (user: mis-click); Dial WebSerial link dropped; waiting for the user to unlock + reconnect.

### H7 game 6 "Countdown Smiley" (display-only) — Send ok, distribute failed: ISSUES #6
- Sim 60 s: the display counted 10→0, then an orange smiley, repeating. No error lines. Chat not told anything.
- Hardware: distribute → `unknown_slug`; not on the Dial's games.list. No hardware run.

### H7 game 7 "Flip Rainbow" (wand-only) — sent on the 2nd try (ISSUES #7), started
- Prompt: "Just the wand: when a kid flips the wand upside down, it shows a rainbow and plays a short happy tune."
  The chat reply says "Type 1: solo wand game." — internal wording shown to a teacher (minor; not filed).
- Sim (single wand view; ~90 s): first Flip press, the screen stayed dark; second Flip (back upright), dark; third Flip (upside down) → the 5x5 lit purple.
  I can't tell from one frame whether it was cycling rainbow colors. The sim log has only the ESPNow active lines; no errors. Chat not told anything.
- Send ok. First distribute (slot 1, removes Heart Colors) → Dial `code_link send failed: ESP_ERR_ESPNOW_NO_MEM`, "Failed" (ISSUES #7).
  Retry → pull ok 1724 B; wand (logs/h7_g7_wand_C3E8.txt) game_start at 14:54:5x UTC, 60 s with 0 Tracebacks. Start not pressed.
- Sim vs hardware: nothing to compare; no flip on hardware (I can't flip it). The wand now holds flip_rainbow, color_match, rainbow_steps.

### H6 step 5 / H4 again (Dial, after H7)
- 14:56 UTC Disconnect in the app (no reload). `mpremote resume`: listed /flash/games (#6 confirmed); copied color_match*.py and index.json to logs/dial_games/ (#4).
- 14:57–15:02 UTC `h4_bootloop.py /dev/cu.usbmodem3101 dial 20`: 16/20 marker in ~6 s; in 4 cycles `mpremote reset` failed (rc=1, 10 s) and the log shows the Dial
  running on (heartbeats), not rebooting. 0 Tracebacks, no beeps. logs/h4r2_dial.txt. The Dial is still on C7 bdial_server.py; the app is disconnected.

## Wrap-up (15:10 UTC)
- Passed: H1–H3; H4 round 1 (Dial 20/20, wands 50/50 and 49/50 with one NFC Bad ACK reboot each, #8/#9); H6 C7 card mode; H4 round 2 Dial 16/20 boots (4 misses were failed `mpremote reset`s);
  H7: 5 of 7 games ran on hardware with 0 Tracebacks.
- Failed: H7 Star Shake refused at send (#1, fixed, not re-tested); Countdown Smiley can't be distributed (#6); first Flip Rainbow distribute NO_MEM (#7).
- Not run: H5b Find Me on 97:58; #1 re-test; companion green-blink re-test.
- Device state: wand 97:58 **still on the 12_3_fixes wand_main.mpy, NOT restored** (backup logs/backup_wand101/). Dial 3C:DC:75:EE:50:94 on 12_3_fixes C7
  bdial_server.py (not the H1 file; backup logs/backup_dial/) with the H7 test games in /flash/games. Wand 80:C3:E8 on the 12_3_fixes bundle (user's request) with test games
  flip_rainbow, color_match, rainbow_steps. SPLAT1 and display D-868748 got H7 test games over the radio (Splatmap kept on SPLAT1). Nothing is mid-flash.
- Safe to pack for the demo as they were this morning: wand 8F:D8 (untouched de3404fe). The others work but are not in their demo state: 97:58, the Dial, 80:C3:E8 (test games / 12_3_fixes code).
