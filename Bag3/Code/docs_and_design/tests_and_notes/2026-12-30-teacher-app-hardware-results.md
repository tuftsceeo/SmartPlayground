# Teacher App with the real Dial: test results (Dec 30 2026)

**Status:** the unattended part is done. Visit 3 (the checks that need a person) is still to do, so nothing here says what the lights, sound or cards really did. "The log shows" is the strongest claim made.
Questions for the planner are in [QUESTIONS.md](QUESTIONS.md).

## Status now
- **Done:** every test that can run without a person.
- **Waiting for:** the user, for visit 3 (5 to 10 minutes). Nothing else is running or planned until then.
- **Questions 1 to 3:** open, no answers yet. None of them stops the run.
- **Dial:** connected to the app; holds one test game, "Sun and glow", for the card test. Clear all removed the rest, as the user agreed.
- **Wand 1, wand 2 and the stand-in display:** still on the test programs, volume turned down, no game started since the last stop.
- **After visit 3:** final results table and problem list, `DEVICE_VERSIONS.md` rows (not committed), and the 12-connection Splat bar firmware back on the wand that is now the stand-in display. Then stop for sign-off.

## Set-up
- App: `TeacherApp` at `415e776e`, driven by clicks in Chrome over Web Serial.
- Dial: firmware at `03220ead`, volume turned down.
- Wand 1 (real card reader) and wand 2 (pretend reader): wand program at `415e776e`, quiet buzzer.
- **Stand-in display:** a wand running the IconDisplay program with two temporary edits. It covers sending, starting and stopping display games. It says nothing about the real display's picture, card reader, button or power.
- No firmware or app code was changed apart from the volume and the stand-in edits, and none of that is committed.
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
| C4 save and rename | Partly | see question 1 |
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

## Why the first send fails
- It goes with `games.rescan`, which the app sends after every upload. With a rescan before the first send, 6 of 8 starts failed. Without one, 0 of 3 failed.
- An upload is not needed: a restart plus a typed rescan failed, and the same steps without the rescan passed. Each was run **once**.
- Likely reason, **not measured**: the rescan rebuilds the game list while the old one is still in memory and uses up the last large free block, which the radio needs for full-size packets.
- One start with a rescan passed cleanly, and we don't know why.
- No fix has been tested. See question 2.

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
8. The Save tooltip says "no duplicate", but a new name plus Save makes a second copy (question 1).
9. Small ones:
   - Raw `[CHOICES:` text and raw code show in chat while a reply is being written.
   - Rainbow says both "Shake for color" and "no player controls".
   - Cooking says 5 tags; the simulator offers 7.
   - The Splat Piano card has an empty picture.
   - Escape closes neither the code drawer nor the send pop-up.
   - Games rows show "0×" for games whose usage shows pulls.
   - At 1280x720 the third device in Devices is only a thin line until you scroll.
   - The "Icon display" label covers the display's ears.

## Still to do in visit 3
Find Me by eye, one wand game and one picture game by eye, pulling the Dial's cable, C6, the two downloads, up to five screenshots, and a real card if there is one to overwrite.
