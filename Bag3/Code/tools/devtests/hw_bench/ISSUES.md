# Hardware-test issues (local agent → cloud agent)

Format: see "Issue handoff" in docs_and_design/2026-12-post-demo/2026-12-04-shared-plan.md. ChatBroadcast served from this
worktree (12_3_fixes) on :8001 in Chrome; Dial = M5 Dial 3C:DC:75:EE:50:94 on /dev/cu.usbmodem3101 with the C7 bdial_server.py.

## 1. Chat says display needs no file; send then refuses the game (wand+display)
- Time: ~14:20 UTC 2026-12-04
- Device: none reached (simulator + Send dialog only). Dial 3C:DC:75:EE:50:94 was the target.
- Step: H7 game 1, prompt "When a kid shakes their wand, show a star on the big display" → game "Star Shake".
- What the log shows:
  - Chat reply: "The display needs no game file for this. Just leave it on."
  - Sim radio log: wand broadcasts `{"type": "show", "icon": "star"}` 4x on shake. Sim display stays on its green check/square; no
    error line in the sim log; the chat is not told anything.
  - Send to teacher hub → Send: returns at once with toast "The wand file sends "show" messages, but no file of the game reads
    them. Use the same message type in every file." No serial OUT to the Dial.
- So: the generator relies on the icon display running a built-in "show" handler with no game file, the simulator agrees (no
  error) but draws nothing, and the send-time cross-file check rejects it. Three parts disagree about whether a display needs a file.
- User saw: nothing reported.
- Blocks a demo piece: yes if a teacher asks for a wand→display picture game in these words (the game can't be sent). Heart
  Colors (game 2, wand+display with a display file) sent fine.
- Toast persists: the same toast was still in the DOM when game 2 was sent (cosmetic, may just be stale).

## 2. Chat names a Splat game "Frog Splat"; the Send dialog refuses the name
- Time: 14:35 UTC 2026-12-04
- Device: none reached; target Dial 3C:DC:75:EE:50:94.
- Step: H7 game 3 (wand+Splat), prompt "When a kid taps the frog card with their wand, the Splat lights up green and makes a frog sound."
- What the log shows: chat titled the game "Frog Splat" (wand file uses message type "frog_splat", exit_tags_excluding("frog_splat")).
  Send to teacher hub → Send: inline error `"Frog Splat" ends in "_splat", reserved for device staging — pick another name.` Nothing sent.
- The generator's own naming produces a name the send path rejects; a teacher has to know to rename it. Any "<X> Splat" title hits this.
- Workaround used: renamed to "Frog Tap" in the Send dialog (no code change).
- User saw: nothing reported.
- Blocks a demo piece: not blocking (rename works), but it's a confusing first send for any wand+Splat game a teacher names "... Splat".

## 3. "Start on 1" restarts a Splat game the getcode pull already started (low)
- Time: 14:36 and 14:40 UTC 2026-12-04
- Device: Splat companion SPLAT1 B4:3A:45:80:CC:1C (/dev/cu.usbmodem1101, serial_monitor only)
- Step: H7 games 3 and 4, Distribute → "Send to devices" → "Start on 1".
- What the log shows (logs/h7_g3_comp_CC1C.txt, logs/h7_g4_comp_CC1C.txt): after the pull the companion prints `game_start` by itself; ~20 s later
  the Start button's fleet.start gives `game_end` then `game_start` again for the same slug. The wand W-80C3E8 (unassigned) also starts on pull
  and isn't counted by "Start on 1".
- So a teacher who presses Start after sending restarts a game already running (any state lost; Splat start sound twice if it has one).
- User saw: nothing reported.
- Blocks a demo piece: no.

## 4. Color Match: real wand shows a yellow star and real Splat waits white; sim showed the wand's color (blue)
- Time: 14:40-14:44 UTC 2026-12-04 (game running 14:40:16-14:44:16)
- Devices: wand W-80C3E8 B4:3A:45:80:C3:E8 (/dev/cu.usbmodem101), Splat companion SPLAT1 B4:3A:45:80:CC:1C (/dev/cu.usbmodem1101). Both on the 12_3_fixes wand/companion code.
- Step: H7 game 4 (wand+Splat), prompt "Kids shake their wand to send a color to the Splat. Then they run and press the Splat to see if it matches their wand."
- What the log shows: both pulled color_match and printed game_start, no Traceback (logs/h7_g4_wand_C3E8.txt, logs/h7_g4_comp_CC1C.txt). No shake or press on hardware.
- What the sim showed (before any input): wand 5x5 showed a blue 4x4 square (its picked color); Splat had a small cyan/blue waiting dot.
  After Shake: wand broadcast {"type":"color_match","from":"wand","e":"send","c":"turnblue"}; Splat press → Splat blue.
- What the user saw (user report, before any input): **wand shows a yellow star; Splat shows the white waiting animation.**
- So sim and hardware disagree on the idle screen of both devices. Code isn't kept in the app (game discarded for the next one); copies are on the
  Dial at /flash/games/color_match*.py and on the wand at /games/color_match.py — I'll pull the Dial copies during H4 (when its port is free) and
  attach them here.
- For comparison, game 5 Rainbow Steps (Splat-led) matched: user reports Splat red with red waiting animation and wand screen off, which is what the sim showed before the first press.
- Blocks a demo piece: yes if Color Match-style games are demoed (the wand doesn't show the color the kid is meant to match).
- **Update 14:58 UTC: files attached** under `logs/dial_games/`: `color_match.py` (2355 B, the same size the wand pulled) and `color_match_splat.py`
  (1244 B, the same size the companion pulled), copied from the Dial's /flash/games with `mpremote resume fs cp`. I did not stop the wand; its copy came
  from this file.
  - Reading the code: the wand picks `cur = random.choice(CHOICES)` at the start (heart/red, circle/blue, star/yellow, triangle/purple) and shows it
    until a shake. The Splat file starts with `pad.waiting("turnwhite")` and only changes on a wand "send". So what the user saw on hardware (yellow star,
    Splat waiting white) is one of the four states this code starts in; the sim's blue circle is another. The sim and the hardware may not disagree at all:
    the random pick just differed. The sim's Splat dot turning blue was after my Shake; on hardware nobody shook.
  - Still open for cloud: whether the sim's Splat should show the white waiting animation before the first send (my sim notes don't say what it showed then).

## 5. A page reload loses the magic-code unlock (and the teacher-hub link)
- Time: 14:46 UTC 2026-12-04
- Device: ChatBroadcast (12_3_fixes, :8001) in Chrome; Dial 3C:DC:75:EE:50:94 on /dev/cu.usbmodem3101.
- Step: between H7 games 5 and 6; the user mis-clicked and the tab reloaded.
- What the page showed after the reload: the "Welcome! Enter the magic code to get started." screen; the WebSerial link to the Dial was gone, so
  the user had to type the code again and reconnect. The work in progress was lost too (game already sent, so no harm this time).
- User request: "have a refresh not lose the login" — keep the unlock across a reload (e.g. remember it for the session) and, if possible,
  reconnect to the previously granted port without asking.
- Blocks a demo piece: no, but in a classroom one stray click costs the teacher the code and the hub connection.

## 6. Display-only game: Send says it's on the teacher hub, but the Dial doesn't list it and distribute fails `unknown_slug`
- Time: about 14:48 UTC 2026-12-04 (corrected 14:55; I first wrote 14:56, which was later than the entry was written)
- Device: Dial 3C:DC:75:EE:50:94 (/dev/cu.usbmodem3101, C7 bdial_server.py); target icon display D-868748 (A0:F2:62:86:87:48, not on USB).
- Step: H7 game 6, prompt "For the big display only: count down from 10 to 0, one number each second, then show a smiley face." → "Countdown Smiley",
  icon-display code only (wand tab empty, Splat tab disabled).
- Sim 60 s: display counted 10→0 and showed an orange smiley, repeating. No error lines. Chat not told anything.
- What the log shows:
  - Send to teacher hub → Send: success screen ("... is on the teacher hub!") after ~5 s. (The app's serial pane is a ~5 KB ring buffer, so the
    file.* lines had scrolled out by the time I looked.)
  - Distribute ("Send to stations", D-868748 only): `OUT {"cmd":"fleet.distribute","slug":"countdown_smiley","macs":["A0:F2:62:86:87:48"],"id":10}` →
    `IN {"code": "unknown_slug", "id": 10, "type": "error"}`; dialog "Failed. D-868748 Failed".
  - games.list right after (Games panel): color_match, rainbow_steps, heart_colors, frog_tap — no countdown_smiley; active still rainbow_steps.
- Guess (not checked on the device): the file went in as countdown_smiley<designator>.py and the Dial's catalog only lists slugs that have a base
  (wand) file, so a game with no wand file is invisible to fleet.distribute. I'll list /flash/games during H4 when the port is free.
- Blocks a demo piece: yes for any display-only game sent through the Dial.
- **Update 14:57 UTC: checked on the Dial** (`mpremote resume exec os.listdir('/flash/games')`, after Disconnect in the app):
  `countdown_smiley_icon.py` and `countdown_smiley_icon.tags.json` are there, `countdown_smiley.py` is not, and `index.json` has no `countdown_smiley`
  entry (copy in `logs/dial_games/index.json`; the tags file is `["getcode:countdown_smiley","countdown_smiley"]`). So the guess holds: the file
  was stored, but the Dial's catalog only knows slugs with a base (wand) file.

## 7. First distribute of a wand game failed with `ESP_ERR_ESPNOW_NO_MEM` on the Dial; the retry a minute later worked
- Time: 14:53 UTC 2026-12-04 (retry 14:54 UTC)
- Device: Dial 3C:DC:75:EE:50:94 (/dev/cu.usbmodem3101, bdial_server.py); target wand W-80C3E8 (B4:3A:45:80:C3:E8, on /dev/cu.usbmodem101).
- Step: H7 game 7 "Flip Rainbow" (wand-only). Send to teacher hub ok; distribute to W-80C3E8 only; the wand was full, so I picked slot 1 (Heart Colors).
- What the log shows (app serial pane):
  - `OUT {"cmd":"fleet.distribute","slug":"flip_rainbow","macs":["B4:3A:45:80:C3:E8"],"replace":{"B4:3A:45:80:C3:E8":"heart_colors"},"id":24}`
  - `IN {"total": 1, "id": 24, ... "type": "ok"}`
  - `# code_link send failed: (-12391, 'ESP_ERR_ESPNOW_NO_MEM')`
  - The dialog showed "W-80C3E8 Failed". The wand log (logs/h7_wand_101.txt) has no line between 06:44 and the retry: the wand got nothing.
- Retry (Send to teacher hub again → distribute → slot 1), id 27: `[ENX] DONE /flash/games/flip_rainbow.py -> B4:3A:45:80:C3:E8: 1724 B in 415 ms ... send_fail=0`,
  pull ok; wand log (logs/h7_g7_wand_C3E8.txt): rainbow_steps game_end, getcode flip_rainbow 1724 B in 496 ms, game_start. 0 Tracebacks.
- Context: the Dial had been up for ~4.5 min of heartbeats with 11 devices in status_report; earlier in this run one pull had an ESP-NOW ETIMEDOUT
  (game 4) and recovered by itself. This one didn't retry by itself: the dialog stayed at Failed.
- Not known before: no match for NO_MEM in known_issues/.
- Blocks a demo piece: partly. A teacher sees "Failed" and has to send again. One more send worked here.

## 8. Wand B4:3A:45:8A:97:58: NFC `Bad ACK` at boot, then a self-reset (1 boot in 50)
- Time: round 1 H4, 2026-12-04 (before 13:50 UTC). Written up at 15:10 UTC.
- Device: wand B4:3A:45:8A:97:58 on /dev/cu.usbmodem101 (the "old" wand).
- Code: during H4 it ran the **de3404fe demo bundle** (NOTES.md H1: all manifest files = de3404fe, except the local hubtype.py). **Now it runs the 12_3_fixes
  wand_main.mpy (abe4618e…)**, which H5b copied and nobody has restored; backup in logs/backup_wand101/. Whether it's a demo wand: I don't know.
  The user swapped it off port 101 at 14:2x UTC.
- Step: H4 boot loop, cycle 5 of 50 (`mpremote reset`, then read to identity).
- What the log shows (logs/h4_wand_101.txt, lines 142-153):
  ```
    ESPNow: active (MAC: B4:3A:45:8A:97:58)
    Battery: 4.03V, 83.4%
    [FAIL] NFC:
  Traceback (most recent call last):
    File "wand_main.py", line 983, in _boot
    File "/lib/pn532.py", line 132, in begin
    File "/lib/pn532.py", line 118, in _send_command
    File "/lib/pn532.py", line 91, in _read_ack
  RuntimeError: Bad ACK
  ESP-ROM:esp32c6-20220919
  rst:0xc (SW_CPU),boot:0x1e (SPI_FAST_FLASH_BOOT)
  ```
  then "Boot complete — all systems OK", identity (16.7 s). The other 49 cycles have no error lines. H5b on this wand (logs/h5b_101.txt): no result.
- You reported: nothing about this wand's NFC or boot.
- Best guess: **a code/timing bug that could hit other wands**, not a fault in this board. The same error at the same line (the first PN532 ACK in `_boot`)
  shows on wand 8F:D8 at the same rate (#9). The battery was at 4.03 V, and the error was not ENODEV (the reader answered, just not with a valid ACK).
  Likely cause: right after a quick reset the PN532 isn't ready yet, and `_boot` turns the failed ACK into a full CPU reset. It recovered by itself in one reboot.
- Logs: logs/h4_wand_101.txt, logs/h4_wand_101.out, logs/h1_101.txt, logs/h5b_101.txt, logs/backup_wand101/.

## 9. Wand B4:3A:45:8A:8F:D8: the same NFC `Bad ACK` at boot (1 boot in 50); its status_report says BATTERY_EMPTY at battery 104
- Time: round 1 H4, 2026-12-04 (before 13:50 UTC); status_report seen during H7, about 14:40 UTC. Written up at 15:10 UTC.
- Device: wand B4:3A:45:8A:8F:D8 on /dev/cu.usbmodem1101 (the "new" wand), until the user swapped it out for SPLAT1 before H7.
- Code: the **de3404fe demo bundle** (NOTES.md H1), plus 23 extra files from older code not in the manifest. Not changed by me. Whether it's a demo wand: I don't know.
- Step: H4 boot loop, cycle 3 of 50. The second miss (49/50) was an `mpremote reset` that failed; the wand kept running.
- What the log shows (logs/h4_wand_1101.txt, lines 82-93): the same Traceback as #8, after `Battery: 4.04V, 86.8%`:
  ```
    [FAIL] NFC:
  Traceback (most recent call last):
    File "wand_main.py", line 983, in _boot
    File "/lib/pn532.py", line 132, in begin
    File "/lib/pn532.py", line 118, in _send_command
    File "/lib/pn532.py", line 91, in _read_ack
  RuntimeError: Bad ACK
  rst:0xc (SW_CPU),boot:0x1e (SPI_FAST_FLASH_BOOT)
  ```
  then boot complete (17.8 s). Separately, during H7 the app's serial pane (not saved to a file) showed this wand's status_report over the radio with
  `"sh": "BATTERY_EMPTY"` and battery 104.
- You reported: nothing about this wand.
- Best guess: the Bad ACK is the same code/timing bug as #8 (two boards, same line, same rate), so it could hit other wands. BATTERY_EMPTY next to a
  battery reading of 104 looks like a status/threshold bug in the code rather than a power fault (the boot log read 4.04 V); one sighting, not checked again.
- Logs: logs/h4_wand_1101.txt, logs/h4_wand_1101.out, logs/h1_1101.txt, logs/end_1101.txt.
