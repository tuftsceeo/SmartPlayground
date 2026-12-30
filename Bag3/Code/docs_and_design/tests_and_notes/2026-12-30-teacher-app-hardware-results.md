# Teacher App with the real Dial: test results (Dec 30 2026)

**Status:** the app test run is done; the first-send work below is under way. Visit 3 (the checks that need a person) is still to do, so nothing here says what the lights, sound or cards really did. "The log shows" is the strongest claim made.
Questions for the planner are in [QUESTIONS.md](QUESTIONS.md).

## Status now
- **Running:** finding which command length drops the Dial's largest memory block, then the 256-character change, then the same with 3 games. Upload, class-size and control rounds wait. Job 4 is done.
- **Visit 3:** waits until the user is back at the desk.
- **Questions:** none open.
- **Dial:** test copy with fix 1 behind a switch and readings; the original files go back on before visit 3. It holds test games only.
- **Wand 1, wand 2 and the stand-in display:** on their test programs, volume turned down.

## Set-up
- App: `TeacherApp` at `415e776e`, driven by clicks in Chrome over Web Serial.
- Dial: firmware at `03220ead`, volume turned down.
- Wand 1 (real card reader) and wand 2 (pretend reader): wand program at `415e776e`, quiet buzzer.
- **Stand-in display:** a wand running the IconDisplay program with two temporary edits. It covers sending, starting and stopping display games. It says nothing about the real display's picture, card reader, button or power.
- For the app tests, no firmware or app code was changed apart from the volume and the stand-in edits. Job 1 changes `bdial_server.py` in the test copy only. None of it is committed.
- The raw logs and screenshots are on the test laptop only.

## Results
| Test | Result | Evidence |
|---|---|---|
| A1 Dial identity | Pass | features `start_stop`, `replace_map`, `no_wand_games`, `resend_clean` |
| **A2 first send after a Dial restart, 5 rounds** | **Fail, 2 of 5** | 11 or 12 `ESP_ERR_ESPNOW_NO_MEM` in each failed round. Every retry without a restart passed, and the wands lost no games |
| A3 10 minutes idle | Pass | 122 heartbeats, uptime only rose |
| B1 refresh | Pass | reconnected without a click, 3 refreshes |
| B2 Dial restart | Pass, 3 of 3 | connected again in 5.8 s and 7.0 s; one round not timed |
| B3 second tab | Partly | a tab that remembered the port said "being used by another tab", and the first stayed live. The port was put there by script. A fresh second tab says nothing until Connect; that path is not tested |
| B4 restart button | Pass | live again in 10 s. The button was revealed by script, because the hub was not stuck |
| C1 pages, C2 simulator, C3 examples, C5 leaving unsaved work, C9 advanced mode | Pass | |
| C4 save and rename | Pass | a new name plus Save makes a copy, as intended (question 1); the tooltip is wrong |
| C6 refresh with unsaved work | Not tested | needs a person to click Chrome's pop-up (visit 3) |
| C7 code drawer | Partly | tabs, edit and versions pass; the downloaded file is not confirmed |
| C8 icons | Partly | draw, undo and save pass. The running game shows the new icon only after it is reopened; the exported file is not confirmed |
| C10 make a game in chat | Pass | made in under 35 s, then changed; both versions kept. The held button was pressed by script |
| D1 send to one wand | Pass on the second try | the first try was the A2 failure |
| D2, D3, D4 display games (stand-in display) | Pass | each device pulled only its own file |
| D5 choose which game to replace | Pass on the second try | the first try was A2 round 5 |
| D6 one wand not answering, D7 name already used | Pass | |
| E1 to E5 start and stop from Play | Pass | wand logs show each start and end |
| F1, F2 device list and Find Me | Pass by the logs | the wand logs show one wand at a time; needs eyes in visit 3 |
| F3 Games, F4 Clear all | Pass | Dial reports 0 games after Clear all |
| F5 Make tags | Partly | opens, waits for a card and cancels; no card used |
| F6 Open Flasher | Pass | the button was revealed by script; nothing installed |
| G window sizes | Pass with notes | 1280x720, 1440x900, and 1512x948 in place of 1920x1080, which does not fit the screen |

## What else uses up the block: uploads and long commands
**An upload does it by itself.** Largest free block after each step, with no send:

| Round | Game | Start | After `file.begin` | After the last `file.chunk` | After the rescan |
|---|---|---|---|---|---|
| U1 | small, fix 1 | 24,576 | 24,576 | 7,680 | 7,680 |
| U2 | large, fix 1 | 25,600 | 25,600 | 7,680 | 7,680 |
| U3 | small, control, no fix | 24,576 | 24,576 | 7,680 | 7,680 |
| U4 | small, fix 1 | 25,600 | 25,600 | 7,680 | 7,680 |
| U5 | large, fix 1 | 25,600 | 7,680 | 7,680 | 7,680 |
| U6 | large, control, no fix | 25,600 | 7,680 | **the Dial crashed at the third chunk** | |

- Small = 620 bytes, large = 4,620 bytes. Fix 1 can't prevent this: the block is gone before the rescan starts.
- **Job 2's crash happened here, in U6, with the original way of reading commands.** The log shows `MemoryError: memory allocation failed, allocating 8192 bytes` in `json_link.py` line 63, `pump`. The Dial stopped at its prompt and was restarted by command.
- These rounds were stopped for the test below. The test games stayed on the Dial between rounds, so it held 22 games in U1 and up to 27 in U6.

**One long command does it too.** No upload, no rescan, no send. Restart, read, send one harmless command padded to a length, read again (the Dial held 27 games):

| Round | Command length | Big area, free before | after | Largest block before | after |
|---|---|---|---|---|---|
| L1 | 600 | 25,992 | 388 | 25,600 | 7,680 |
| L2 | 450 | 25,992 | 388 | 25,600 | 7,680 |
| L3 | 1100 | 25,992 | 388 | 25,600 | 7,680 |
| L4 | 1100 | 25,992 | 388 | 25,600 | 7,680 |
| L5 | 600 | 25,992 | 388 | 25,600 | 7,680 |
| L6 | 450 | 25,992 | 388 | 25,600 | 7,680 |
| L7 | 450 | 25,992 | 388 | 25,600 | 7,680 |
| L8 | 1100 | 25,992 | 388 | 25,600 | 7,680 |
| L9 | 600 | 25,992 | 388 | 25,600 | 7,680 |

- The plan expected no change at 450 characters. **It dropped every time,** so the test stopped there and the 256-character change was not tested.
- The other three memory areas never changed.

## Job 1: the first send after a restart (typed commands, 22 games on the Dial)
Status: comparison stopped early at 14 of 20 rounds, on the user's instruction; the upload rounds follow. A round passes only if both wands' own logs show the game and the Dial logs no refusal.

- Step 3, no rescan: **3 of 3 passed.**
- Step 3, rescan: **0 of 3 passed.**
- Step 4, rescan, fix 1 on: **7 of 7 passed.**
- Step 4, rescan: **2 of 7 passed.**

- **The rescan shrinks the largest free block.** Read inside the rescan command: largest free block 25,600 when it starts, 7,680 when it ends, in every round without the fix. With fix 1 it stays at 25,600.
- **A small block does not fail every time.** The first 8 rounds with a rescan and no fix all failed; the last two (4.12 and 4.14) passed with the same largest block, 7,680. So passes with the fix after that point prove less.

**What differed between rounds 4.10 (failed) and 4.12 (passed).** From the logs, no cause chosen:

| | 4.10, failed | 4.12, passed | In the other rounds without the fix |
|---|---|---|---|
| Restart of the Dial | typed command, hard | the same | the same |
| Restart to rescan / to send | 28 s / 37 s | 28 s / 35 s | failed at 34, 35, 35, 35 and 39, 39, 39 s; 4.14 passed at 36 s |
| Rescan command took | 4 s | 2 s | failed at 2 s seven times; 4.14 passed at 3 s |
| Wands since their last restart | 2.96 h | 3.00 h | 2.73 to 2.93 h failed; 4.14 passed at 3.02 h |
| Wand 1's reader went to sleep before the send | 7 s | 5 s | 5 to 10 s failed; 4.14 passed at 6 s |
| Game | same file, 620 bytes, 3 pieces | the same | the same |
| Python's free memory: start, before, after, ready, send | 33,520 / 29,488 / 30,848 / 43,696 / 31,520 | 32,864 / 28,832 / 30,672 / 43,616 / 31,488 | 4.14 passed with 37,280 at the send, more than any failed round (30,976 to 34,048) |
| Radio-side free memory at the send | 8,376 | 8,376 | 8,400 failed six times, 8,376 failed once; 4.14 passed with 9,416 |
| Largest block at the send | 7,680 | 7,680 | 7,680 every time; 4.14 started with 24,576 instead of 25,600 |
| My script, commands and log lines | same running program | the same | the same script in all of them |
| Laptop | no command of mine found at that time | writing this report (saved to Git 10 s after the send) | not recorded for every round |

- **Not in the logs:** each memory area on its own (only the total and the largest were recorded; every reading from now on records each area), and other devices on the air. The wands and the Dial logged only each other. The stand-in display was on its charger, and it has no log.
- **An upload shrinks the block too, and so does one long command.** See the next section.
- No `.py` sits beside an `.mpy` of the same name in `/flash`.
- One set of step 3 rounds was thrown away and run again: my own menu check built a large string before the rescan and used up the block by itself.
- `gc.mem_free()` on this board counts the largest free block as well, so "heap" below is total minus that block.

| Round | What was done | Heap | Largest block before the send | Refusals | Wand 1 got it | Wand 2 got it | Seconds |
|---|---|---|---|---|---|---|---|
| 3.1 | no rescan | 158,912 | 25,600 | 0 | yes | yes | 4.7 |
| 3.2 | rescan | 183,872 | 7,680 | 12 | no | no | 33.9 |
| 3.3 | no rescan | 158,912 | 25,600 | 0 | yes | yes | 5.5 |
| 3.4 | rescan | 183,872 | 7,680 | 12 | no | no | 32.6 |
| 3.5 | no rescan | 158,912 | 25,600 | 0 | yes | yes | 4.6 |
| 3.6 | rescan | 183,872 | 7,680 | 12 | no | no | 33.5 |
| 4.1 | rescan, fix 1 on | 158,912 | 25,600 | 0 | yes | yes | 4.5 |
| 4.2 | rescan | 183,872 | 7,680 | 12 | no | no | 33.7 |
| 4.3 | rescan, fix 1 on | 158,912 | 25,600 | 0 | yes | yes | 4.5 |
| 4.4 | rescan | 183,872 | 7,680 | 12 | no | no | 33.5 |
| 4.5 | rescan, fix 1 on | 158,912 | 25,600 | 0 | yes | yes | 4.7 |
| 4.6 | rescan | 183,872 | 7,680 | 12 | no | no | 33.8 |
| 4.7 | rescan, fix 1 on | 158,976 | 25,600 | 0 | yes | yes | 5.3 |
| 4.8 | rescan | 183,872 | 7,680 | 12 | no | no | 33.8 |
| 4.9 | rescan, fix 1 on | 158,912 | 25,600 | 0 | yes | yes | 5.1 |
| 4.10 | rescan | 183,872 | 7,680 | 12 | no | no | 34.6 |
| 4.11 | rescan, fix 1 on | 158,912 | 25,600 | 0 | yes | yes | 4.6 |
| 4.12 | rescan | 183,872 | 7,680 | 0 | yes | yes | 4.7 |
| 4.13 | rescan, fix 1 on | 158,912 | 25,600 | 0 | yes | yes | 5.4 |
| 4.14 | rescan | 182,848 | 7,680 | 0 | yes | yes | 4.7 |

## Why the first send fails
- It goes with `games.rescan`, which the app sends after every upload. With a rescan before the first send, 6 of 8 starts failed. Without one, 0 of 3 failed.
- An upload is not needed: a restart plus a typed rescan failed, and the same steps without the rescan passed. Each was run **once**.
- Likely reason, partly measured in job 1 above: the rescan rebuilds the game list while the old one is still in memory and uses up the last large free block, which the radio needs for full-size packets.
- One start with a rescan passed cleanly, and we don't know why.
- Fix 1 is being tested in job 1 above.

## Dial crash at 09:31:24, during an upload
- `MemoryError` for 8,192 bytes at `json_link.py` line 62, in `pump()`.
- `pump()` keeps every character of a line in a list that doubles, so a line over 1,024 characters needs 8,192 bytes in one piece. This line was 1,040 characters.
- The app restarted the Dial by itself and the next send worked, but the message told the teacher to check the cable.

## App and Dial problems, in the order to fix them
1. First send after a restart fails (above). The messages "stalled at chunk 0/4" and "It did not answer in time." don't help a teacher.
2. The Dial crash above, and the message that blames the cable.
3. The Dial refuses `only_a_picture_icon.tags.json` as "over 16 letters", though the game name is 14. `_long_slug` in `game_upload.py` strips `_icon` and `_splat` only for `.py` files. The app then falls back to a slower route that restarts the Dial.
4. The X on the simulator's display only hides it; the display part is still sent.
5. After "Save game icon", the running simulator keeps the old picture.
6. In the send window, Start and Stop skip ticked devices that aren't under "Mine", without saying so (question 3).
7. The "Simulation paused" bar covers the music button and "View Multiple Device Simulation" at 1440x900.
8. The Save tooltip says "no duplicate", but a new name plus Save makes a second copy, as intended. The tooltip needs changing.
9. Small ones:
   - Raw `[CHOICES:` text and raw code show in chat while a reply is being written.
   - Rainbow says both "Shake for color" and "no player controls".
   - Cooking says 5 tags; the simulator offers 7.
   - The Splat Piano card has an empty picture.
   - Escape closes neither the code drawer nor the send pop-up.
   - Games rows show "0×" for games whose usage shows pulls.
   - At 1280x720 the third device in Devices is only a thin line until you scroll.
   - The "Icon display" label covers the display's ears.

## Job 4: ready for the Splat class hour (nothing flashed)
- `ESP32_GENERIC_C5-20260406-v1.28.0.bin` downloaded from micropython.org; the image's own checksum and hash are valid. SHA-256 starts `ab605cb138e2abc7`.
- `splat_bar_bt_12link_v1.28.0.bin` still matches its `.sha256` file.

## Still to do in visit 3
Find Me by eye, one wand game and one picture game by eye, pulling the Dial's cable, C6, the two downloads, up to five screenshots, and a real card if there is one to overwrite.
