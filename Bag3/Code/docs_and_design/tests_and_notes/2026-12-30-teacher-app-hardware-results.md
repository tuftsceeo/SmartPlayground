# Teacher App with the real Dial: test results (Dec 30 2026)

**Status:** the app test run is done; the first-send work below is under way. Visit 3 (the checks that need a person) is still to do, so nothing here says what the lights, sound or cards really did. "The log shows" is the strongest claim made.
Questions for the planner are in [QUESTIONS.md](QUESTIONS.md).

## Status now
- **Running:** nothing. The first-send fix rounds are done (Jan 1). The Dial's original files (`03220ead`) and its usual 3 games are back, both checked. Next: the user decides what to change. The release test, the Splat sitting and job 3 wait. Job 4 is done.
- **Visit 3:** waits until the user is back at the desk.
- **Questions:** none open.
- **Dial:** original files, speaker turned down, usual 3 games. One empty leftover file from a stopped upload.
- **Wand 1, wand 2 and the stand-in display:** on their test programs, volume turned down.

## Set-up
- App: `TeacherApp` at `415e776e`, driven by clicks in Chrome over Web Serial.
- Dial: firmware at `03220ead`, volume turned down.
- Wand 1 (real card reader) and wand 2 (pretend reader): wand program at `415e776e`, quiet buzzer.
- **Stand-in display:** a wand running the IconDisplay program with two temporary edits. It covers sending, starting and stopping display games. It says nothing about the real display's picture, card reader, button or power.
- For the app tests, no firmware or app code was changed apart from the volume and the stand-in edits. Job 1 changes `bdial_server.py` in the test copy only. None of it is committed.
- The raw logs and screenshots are on the test laptop only, except the logs of the first-send fix rounds, which are in this folder.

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

## The first-send fix, and a restart before the send: 21 rounds (Dec 31 to Jan 1, final)
Test-only build `9ce37cf7` (the fix plus readings), both switches on, for A to D. The original files (`03220ead`) for E. Steps from `TEST_ORDER.md` at `1c776cf5`, with the user's own list of rounds. All file hashes matched before and after each install. Startup block on the test build: 25,600.

**Result: every device got the game, with no refusals, in 3 of 9 rounds without a restart before the send, and in 6 of 6 with one on the test build. On the original files with the restart: 4 of 6.**

| Set | Dial files | Game | Piece size | Restart between upload and send | Every device got it, no refusals | Also block free at the send |
|---|---|---|---|---|---|---|
| A | test build | everything big | 1,024 | no | 1 of 3 | 1 of 3 |
| B | test build | normal, long send command | 1,024 | no | 1 of 3 | 0 of 3 |
| C | test build | everything big | 512 | no | 1 of 3 | 1 of 3 |
| D1 | test build | everything big | 1,024 | **yes** | 3 of 3 | 3 of 3 |
| D2 | test build | normal, long send command | 1,024 | **yes** | 3 of 3 | 0 of 3 |
| E1 | **original** | everything big | 1,024 | **yes** | 2 of 3 | can't be read |
| E2 | **original** | normal, long send command | 1,024 | **yes** | 2 of 3 | can't be read |

- "Block free at the send" means 24,576 or more once the command has been read. It was part of the pass rule for A to D. The user's rule for E is delivery with no refusals.
- **A and C, the 4 failures:** the block was free when the command had been read, and the radio still refused 12 times. So the cause comes after the command is read. Where exactly is not shown: the reading after the send has the block gone in delivered rounds too.
- **B and D2:** reading the 1,700-character command took the block every time. In D2 it was whole again in the next reading. There is no such reading in B.
- The largest free piece before the send does not predict A and C by itself: C1 delivered with 1,040 bytes, A3 failed with 1,312.
- **The later rescan worked in all 15 test-build rounds:** the block was free after it, including the rounds where the upload still had it just before. In B1 it was 23,552, a little under whole.
- **Piece size made no difference here:** 1,024 and 512 each delivered 1 of 3.
- D has one extra reading right after the send command is answered, which A, B and C don't have. It could have changed the timing slightly. E has no readings.
- **Not counted:** the first try at C1. The Teacher App was refreshed in Chrome, connected to the Dial and talked over the upload. The Dial did not crash. Two later starts of C stopped or were stopped before any send.
- The rounds were typed commands, not clicks in the app. Small numbers: 3 rounds a set.
- **E1.3 is a different failure:** both wands and the display got the game file, with no refusals. The display then fetched 1 of 16 icons and asked for no more. It counts as a miss here because a game counts as delivered only with all its icons.
- **E2.1 is the first-send failure:** 12 refusals, and no device got the game, even with the restart just before the send. So on the original files the restart helps but does not prevent it.
- E sent nothing to the Dial between the restart and the send command.
- **Restart time:** the Dial's USB came back 2.9 to 3.4 s after the restart command. In D it answered the first message, sent at 20.1 s. The script leaves the port alone for 20 s, so the exact moment it is ready was not measured.
- **Left on the Dial:** one empty file from a stopped upload, `tbiggametestrocc_icon.py.part` (0 bytes). Restarts did not remove it. Reported, not fixed.

<details><summary>Every round</summary>

| Round | Block used in the upload | Block before / after the rescan | Block just before the send command | Block after the command is read | Block as the send starts | Largest free piece just before the command | Largest free piece as the send starts | Wand 1 / wand 2 / display got it | Icons | Refusals | Command length | Delivered |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | yes, seen after: wand | free / free | 25,600 | 25,600 | - | 2,848 | - | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| A2 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 1,008 | - | no / no / no | 0 of 16 | 12 | 275 | **no** |
| A3 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 1,312 | - | no / no / no | 0 of 16 | 12 | 275 | **no** |
| B1 | yes, seen after: chunks | free / free | 23,552 | 1,536 | - | 5,840 | - | yes / yes / yes | 3 of 3 | 0 | 1,729 | yes |
| B2 | yes, seen after: chunks | free / free | 25,600 | 128 | - | 5,904 | - | no / no / no | 0 of 3 | 12 | 1,717 | **no** |
| B3 | yes, seen after: chunks | free / free | 25,600 | 128 | - | 5,920 | - | no / no / no | 0 of 3 | 12 | 1,717 | **no** |
| C1 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 1,040 | - | yes / yes / yes | 16 of 16 | 0 | 263 | yes |
| C2 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 976 | - | no / no / no | 0 of 16 | 12 | 276 | **no** |
| C3 | yes, seen after: wand | free / free | 25,600 | 25,600 | - | 992 | - | no / no / no | 0 of 16 | 12 | 276 | **no** |
| D1.1 | yes, seen after: wand | free / free | 25,600 | 25,600 | 25,600 | 8,144 | 4,256 | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| D1.2 | yes, seen after: wand | taken / free | 25,600 | 25,600 | 25,600 | 8,400 | 4,864 | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| D1.3 | yes, seen after: wand | free / free | 25,600 | 25,600 | 25,600 | 8,752 | 6,048 | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| D2.1 | yes, seen after: chunks | free / free | 25,600 | 352 | 25,600 | 12,768 | 2,128 | yes / yes / yes | 3 of 3 | 0 | 1,729 | yes |
| D2.2 | yes, seen after: chunks | free / free | 25,600 | 352 | 25,600 | 13,440 | 2,848 | yes / yes / yes | 3 of 3 | 0 | 1,717 | yes |
| D2.3 | yes, seen after: chunks | free / free | 25,600 | 352 | 25,600 | 14,192 | 2,768 | yes / yes / yes | 3 of 3 | 0 | 1,723 | yes |
| E1.1 | no data | - / - | - | - | - | - | - | yes / yes / yes | 16 of 16 | 0 | 263 | yes |
| E1.2 | no data | - / - | - | - | - | - | - | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| E1.3 | no data | - / - | - | - | - | - | - | yes / yes / yes | 1 of 16 | 0 | 275 | **no** |
| E2.1 | no data | - / - | - | - | - | - | - | no / no / no | 0 of 3 | 12 | 1,729 | **no** |
| E2.2 | no data | - / - | - | - | - | - | - | yes / yes / yes | 3 of 3 | 0 | 1,729 | yes |
| E2.3 | no data | - / - | - | - | - | - | - | yes / yes / yes | 3 of 3 | 0 | 1,717 | yes |

"-" means not recorded: A, B and C have no reading as the send starts, and the original files have none at all. The test build can't show the largest free piece right after the command is read.
</details>

Raw logs: [2026-12-31-dial-first-send-fix-logs](2026-12-31-dial-first-send-fix-logs/), with device addresses replaced by names.

## The first-send fix, and a restart before the send: 21 rounds (Dec 31 to Jan 1, final)
Test-only build `9ce37cf7` (the fix plus readings), both switches on, for A to D. The original files (`03220ead`) for E. Steps from `TEST_ORDER.md` at `1c776cf5`, with the user's own list of rounds. All file hashes matched before and after each install. Startup block on the test build: 25,600.

**Result: every device got the game, with no refusals, in 3 of 9 rounds without a restart before the send, and in 6 of 6 with one on the test build. On the original files with the restart: 4 of 6.**

| Set | Dial files | Game | Piece size | Restart between upload and send | Every device got it, no refusals | Also block free at the send |
|---|---|---|---|---|---|---|
| A | test build | everything big | 1,024 | no | 1 of 3 | 1 of 3 |
| B | test build | normal, long send command | 1,024 | no | 1 of 3 | 0 of 3 |
| C | test build | everything big | 512 | no | 1 of 3 | 1 of 3 |
| D1 | test build | everything big | 1,024 | **yes** | 3 of 3 | 3 of 3 |
| D2 | test build | normal, long send command | 1,024 | **yes** | 3 of 3 | 0 of 3 |
| E1 | **original** | everything big | 1,024 | **yes** | 2 of 3 | can't be read |
| E2 | **original** | normal, long send command | 1,024 | **yes** | 2 of 3 | can't be read |

- "Block free at the send" means 24,576 or more once the command has been read. It was part of the pass rule for A to D. The user's rule for E is delivery with no refusals.
- **A and C, the 4 failures:** the block was free when the command had been read, and the radio still refused 12 times. So the cause comes after the command is read. Where exactly is not shown: the reading after the send has the block gone in delivered rounds too.
- **B and D2:** reading the 1,700-character command took the block every time. In D2 it was whole again in the next reading. There is no such reading in B.
- The largest free piece before the send does not predict A and C by itself: C1 delivered with 1,040 bytes, A3 failed with 1,312.
- **The later rescan worked in all 15 test-build rounds:** the block was free after it, including the rounds where the upload still had it just before. In B1 it was 23,552, a little under whole.
- **Piece size made no difference here:** 1,024 and 512 each delivered 1 of 3.
- D has one extra reading right after the send command is answered, which A, B and C don't have. It could have changed the timing slightly. E has no readings.
- **Not counted:** the first try at C1. The Teacher App was refreshed in Chrome, connected to the Dial and talked over the upload. The Dial did not crash. Two later starts of C stopped or were stopped before any send.
- The rounds were typed commands, not clicks in the app. Small numbers: 3 rounds a set.
- **E1.3 is a different failure:** both wands and the display got the game file, with no refusals. The display then fetched 1 of 16 icons and asked for no more. It counts as a miss here because a game counts as delivered only with all its icons.
- **E2.1 is the first-send failure:** 12 refusals, and no device got the game, even with the restart just before the send. So on the original files the restart helps but does not prevent it.
- E sent nothing to the Dial between the restart and the send command.
- **Restart time:** the Dial's USB came back 2.9 to 3.4 s after the restart command. In D it answered the first message, sent at 20.1 s. The script leaves the port alone for 20 s, so the exact moment it is ready was not measured.
- **Left on the Dial:** one empty file from a stopped upload, `tbiggametestrocc_icon.py.part` (0 bytes). Restarts did not remove it. Reported, not fixed.

<details><summary>Every round</summary>

| Round | Block used in the upload | Block before / after the rescan | Block just before the send command | Block after the command is read | Block as the send starts | Largest free piece just before the command | Largest free piece as the send starts | Wand 1 / wand 2 / display got it | Icons | Refusals | Command length | Delivered |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | yes, seen after: wand | free / free | 25,600 | 25,600 | - | 2,848 | - | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| A2 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 1,008 | - | no / no / no | 0 of 16 | 12 | 275 | **no** |
| A3 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 1,312 | - | no / no / no | 0 of 16 | 12 | 275 | **no** |
| B1 | yes, seen after: chunks | free / free | 23,552 | 1,536 | - | 5,840 | - | yes / yes / yes | 3 of 3 | 0 | 1,729 | yes |
| B2 | yes, seen after: chunks | free / free | 25,600 | 128 | - | 5,904 | - | no / no / no | 0 of 3 | 12 | 1,717 | **no** |
| B3 | yes, seen after: chunks | free / free | 25,600 | 128 | - | 5,920 | - | no / no / no | 0 of 3 | 12 | 1,717 | **no** |
| C1 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 1,040 | - | yes / yes / yes | 16 of 16 | 0 | 263 | yes |
| C2 | yes, seen after: wand | taken / free | 25,600 | 25,600 | - | 976 | - | no / no / no | 0 of 16 | 12 | 276 | **no** |
| C3 | yes, seen after: wand | free / free | 25,600 | 25,600 | - | 992 | - | no / no / no | 0 of 16 | 12 | 276 | **no** |
| D1.1 | yes, seen after: wand | free / free | 25,600 | 25,600 | 25,600 | 8,144 | 4,256 | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| D1.2 | yes, seen after: wand | taken / free | 25,600 | 25,600 | 25,600 | 8,400 | 4,864 | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| D1.3 | yes, seen after: wand | free / free | 25,600 | 25,600 | 25,600 | 8,752 | 6,048 | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| D2.1 | yes, seen after: chunks | free / free | 25,600 | 352 | 25,600 | 12,768 | 2,128 | yes / yes / yes | 3 of 3 | 0 | 1,729 | yes |
| D2.2 | yes, seen after: chunks | free / free | 25,600 | 352 | 25,600 | 13,440 | 2,848 | yes / yes / yes | 3 of 3 | 0 | 1,717 | yes |
| D2.3 | yes, seen after: chunks | free / free | 25,600 | 352 | 25,600 | 14,192 | 2,768 | yes / yes / yes | 3 of 3 | 0 | 1,723 | yes |
| E1.1 | no data | - / - | - | - | - | - | - | yes / yes / yes | 16 of 16 | 0 | 263 | yes |
| E1.2 | no data | - / - | - | - | - | - | - | yes / yes / yes | 16 of 16 | 0 | 275 | yes |
| E1.3 | no data | - / - | - | - | - | - | - | yes / yes / yes | 1 of 16 | 0 | 275 | **no** |
| E2.1 | no data | - / - | - | - | - | - | - | no / no / no | 0 of 3 | 12 | 1,729 | **no** |
| E2.2 | no data | - / - | - | - | - | - | - | yes / yes / yes | 3 of 3 | 0 | 1,729 | yes |
| E2.3 | no data | - / - | - | - | - | - | - | yes / yes / yes | 3 of 3 | 0 | 1,717 | yes |

"-" means not recorded: A, B and C have no reading as the send starts, and the original files have none at all. The test build can't show the largest free piece right after the command is read.
</details>

Raw logs: [2026-12-31-dial-first-send-fix-logs](2026-12-31-dial-first-send-fix-logs/), with device addresses replaced by names.

## Where in the upload the block is lost: 7 rounds with readings (final)
Test-only commit `244b18a2` (readings only), 512-byte chunks, 256-character change on, old list dropped, upload code loaded at the first upload. Startup check passed: largest block 25,600. The stand-in display was in every send except U0. The user's order: worst, 16 icons, 12 tags.

**Result: only the 2 rounds with the block whole just before the send reached every device (U0, U3). In the other 5 it was taken, and at least one device got nothing.**

| Round | Type | Wand 1 / wand 2 / display got it | Refusals | First taken at | "max free sz" just before that | First given back at | Largest block just before the send | Times taken / given back |
|---|---|---|---|---|---|---|---|---|
| U0 | normal | yes / yes | 0 | read, file 5 (icon 2), chunk 4 | 2,176 | idle, file 7 (Splat file), chunk 4 | whole (25,600) | 2 / 1 |
| U1 | worst | no / no / no | 12 | parsed, file 1 (wand file), chunk 47 | 896 | read, file 1 (wand file), chunk 49 | **taken** (128) | 5 / 4 |
| U2 | worst | no / no / no | 12 | read, file 1 (wand file), chunk 25 | 1,104 | never | **taken** (128) | 1 / 0 |
| U3 | 16 icons | yes / yes / yes | 0 | parsed, file 5 (icon 2), chunk 2 | 1,168 | read, file 7 (icon 4), chunk 0 | whole (25,600) | 6 / 5 |
| U4 | 16 icons | no / no / no | 12 | read, file 6 (icon 3), chunk 0 | 1,072 | read, file 6 (icon 3), chunk 3 | **taken** (108) | 5 / 4 |
| U5 | 12 tags | no / yes / yes | 1 | read, file 4 (Splat file), chunk 0 | 1,424 | never | **taken** (272) | 1 / 0 |
| U6 | 12 tags | no / yes / yes | 1 | scanned, file 4 (Splat file), chunk 1 | 2,128 | collected, file 4 (Splat file), chunk 1 | **taken** (272) | 2 / 1 |

- The step names where the reading noticed it. "read" is after the bytes of a command came in, "parsed" is after JSON unpacking, "idle" is since the last command, "scanned" is after the new game list was built. The chunk is the number already written.
- **Block taken, all 7 rounds: 13 at "read", 6 at "parsed", 2 at "idle", 1 at "scanned".** No loss was noticed at making the folders, opening the file, decoding the data or writing it ("dirs", "opened", "decoded", "written").
- "max free sz" was 624 to 2,176 bytes in the reading before each loss during the upload.
- U1, U2, U4 and U5: the rescan did not give the block back. In U1, U2 and U4 the radio refused 12 times and no device got the game.
- U5 and U6: the first message to wand 1 was refused once (`no_ack`), and wand 1 got nothing. Wand 2 and the display got the game.
- **U6: the rescan had given the block back. The Dial lost it again while reading the send command itself (276 characters).**
- Heap maps were printed twice in U0, U1, U2, U4 and U5, once in U3 and not in U6: they are printed only while the block is taken at the rescan.
- Both worst rounds failed, so the 2 comparison rounds without readings were not needed and not run. This afternoon 1 of 5 worst rounds delivered.
- U0 fails the pass rule only: the block was used during the upload.
- The first normal round was stopped before its send by an error in the test script, and is not counted. The Dial was running.
- Not tested: the same rounds with 1,024-byte chunks.

<details><summary>Every loss and return of the block</summary>

**U0, normal**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | read, file 5 (icon 2), chunk 4 | 2,176 | before the send command was answered |
| back | idle, file 7 (Splat file), chunk 4 | 24,240 | before the send command was answered |
| taken | idle, file 7 (Splat file), chunk 4 | 1,504 | after the send command |

**U1, worst**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | parsed, file 1 (wand file), chunk 47 | 896 | before the send command was answered |
| back | read, file 1 (wand file), chunk 49 | 24,272 | before the send command was answered |
| taken | read, file 2 (tags file), chunk 1 | 896 | before the send command was answered |
| back | read, file 3 (display file), chunk 61 | 23,936 | before the send command was answered |
| taken | parsed, file 5 (icon 2), chunk 1 | 880 | before the send command was answered |
| back | read, file 6 (icon 3), chunk 2 | 20,976 | before the send command was answered |
| taken | read, file 6 (icon 3), chunk 3 | 944 | before the send command was answered |
| back | read, file 10 (icon 7), chunk 3 | 20,480 | before the send command was answered |
| taken | read, file 10 (icon 7), chunk 7 | 1,168 | before the send command was answered |

**U2, worst**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | read, file 1 (wand file), chunk 25 | 1,104 | before the send command was answered |

**U3, 16 icons**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | parsed, file 5 (icon 2), chunk 2 | 1,168 | before the send command was answered |
| back | read, file 7 (icon 4), chunk 0 | 19,808 | before the send command was answered |
| taken | read, file 8 (icon 5), chunk 4 | 1,168 | before the send command was answered |
| back | read, file 10 (icon 7), chunk 1 | 19,616 | before the send command was answered |
| taken | read, file 12 (icon 9), chunk 0 | 1,168 | before the send command was answered |
| back | read, file 13 (icon 10), chunk 8 | 19,264 | before the send command was answered |
| taken | parsed, file 14 (icon 11), chunk 0 | 1,392 | before the send command was answered |
| back | read, file 17 (icon 14), chunk 3 | 19,072 | before the send command was answered |
| taken | parsed, file 17 (icon 14), chunk 3 | 624 | before the send command was answered |
| back | collected, file 20 (Splat file), chunk 1 | 24,096 | before the send command was answered |
| taken | idle, file 20 (Splat file), chunk 1 | 2,000 | after the send command |

**U4, 16 icons**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | read, file 6 (icon 3), chunk 0 | 1,072 | before the send command was answered |
| back | read, file 6 (icon 3), chunk 3 | 20,112 | before the send command was answered |
| taken | parsed, file 6 (icon 3), chunk 6 | 752 | before the send command was answered |
| back | read, file 10 (icon 7), chunk 3 | 20,960 | before the send command was answered |
| taken | read, file 11 (icon 8), chunk 4 | 736 | before the send command was answered |
| back | read, file 12 (icon 9), chunk 8 | 18,512 | before the send command was answered |
| taken | read, file 13 (icon 10), chunk 0 | 784 | before the send command was answered |
| back | read, file 15 (icon 12), chunk 3 | 19,728 | before the send command was answered |
| taken | read, file 18 (icon 15), chunk 2 | 704 | before the send command was answered |

**U5, 12 tags**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | read, file 4 (Splat file), chunk 0 | 1,424 | before the send command was answered |

**U6, 12 tags**

| Block | Step the reading names | max free sz just before | When |
|---|---|---|---|
| taken | scanned, file 4 (Splat file), chunk 1 | 2,128 | before the send command was answered |
| back | collected, file 4 (Splat file), chunk 1 | 23,984 | before the send command was answered |
| taken | read, file 4 (Splat file), chunk 1 | 800 | before the send command was answered |

</details>

## Where in the send the block is lost: 6 rounds with readings (final)
Test-only commit `bc84aabe` (`fleet.mpy` and `code_sender.mpy`, readings only) on top of each round's build. Order a c c a c a, normal game, wands only. a and c are the settings from the 12 rounds.

**Result: in all 3 failed rounds (c) Python took the block between "asked" and "opened" for wand 1, before the first frame, and did not give it back before the last reading. In all 3 a rounds the block was free at that step, and both wands got the game.**

| Round | Setting | Wand 1 / wand 2 got it | Refusals | "max free sz" before the send | Block before the send | Least ever free after it | First step with the block taken | First step with it back | At "opened", wand 1 | Pass rule |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | a | yes / yes | 0 | 2,320 | 25,600 | 136 | ring_drawn | main loop | free | **fail** |
| R2 | c | no / no | 12 | 544 | 25,600 | 164 | pushed | main loop | taken | **fail** |
| R3 | c | no / no | 12 | 800 | 25,600 | 160 | ring_drawn | main loop | taken | **fail** |
| R4 | a | yes / yes | 0 | 1,824 | 25,600 | 156 | ring_drawn | main loop | free | pass |
| R5 | c | no / no | 12 | 544 | 25,600 | 160 | pushed | main loop | taken | **fail** |
| R6 | a | yes / yes | 0 | 3,264 | 25,600 | 128 | finished | main loop | free | pass |

- "max free sz" at "asked" for wand 1: 240, 336 and 96 bytes in c; 1,264, 1,440 and 2,208 in a.
- "asked" to "opened" took 42 to 63 ms. The first refusal came about 2 s after "first_get".
- In 5 of 6 rounds the block also went by "pushed" and came back in the main loop before "asked". In R6 it did not.
- In every a round the block was taken by "finished" for wand 1. In R4 it was still taken for the whole of wand 2's transfer, and wand 2 got the game with no refusal. So a taken block does not always stop a send; in these rounds it did when it was taken before wand 1's first frame.
- R1 fails the pass rule: the upload used the block at the third icon file (`icon02`).
- With the 12 rounds: c delivered in 1 of 6, a in 6 of 6.
- Not tested: whether the readings themselves change the result, and the display with readings on.
- The run stopped once, after R3: the test script could not open the Dial's prompt while changing builds. The Dial was running. The script got one retry and the last 3 rounds followed.

<details><summary>Every step of the 6 rounds</summary>

**R1, a**

| Step | ms after the command | max free sz | max new split | total |
|---|---|---|---|---|
| command | 0 | 608 | 25,600 | 158,912 |
| ring_set | 11 | 608 | 25,600 | 158,912 |
| ring_drawn | 288 | 24,960 | 7,680 | 183,872 |
| pushed | 303 | 24,960 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 896 | 1,264 | 25,600 | 158,912 |
| asked | 1,600 | 1,264 | 25,600 | 158,912 |
| opened | 1,653 | 752 | 25,600 | 158,912 |
| offered | 1,667 | 752 | 25,600 | 158,912 |
| first_get | 1,758 | 752 | 25,600 | 158,912 |
| finished | 2,267 | 20,240 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 2,825 | 1,136 | 25,600 | 158,912 |
| pushed | 2,839 | 1,136 | 25,600 | 158,912 |
| asked | 4,305 | 1,136 | 25,600 | 158,912 |
| opened | 4,344 | 1,136 | 25,600 | 158,912 |
| offered | 4,357 | 1,136 | 25,600 | 158,912 |
| first_get | 4,448 | 1,136 | 25,600 | 158,912 |
| finished | 4,992 | 20,208 | 7,680 | 183,872 |

**R2, c**

| Step | ms after the command | max free sz | max new split | total |
|---|---|---|---|---|
| command | 0 | 432 | 25,600 | 158,912 |
| ring_set | 11 | 432 | 25,600 | 158,912 |
| ring_drawn | 21 | 432 | 25,600 | 158,912 |
| pushed | 310 | 24,960 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 795 | 432 | 25,600 | 158,912 |
| asked | 1,782 | 240 | 25,600 | 158,912 |
| opened | 1,831 | 24,448 | 7,680 | 183,872 |
| offered | 1,845 | 24,272 | 7,680 | 183,872 |
| first_get | 1,941 | 24,272 | 7,680 | 183,872 |
| first_refusal | 3,953 | 23,744 | 7,680 | 183,872 |
| pushed | 3,978 | 23,248 | 7,680 | 183,872 |
| asked | 20,350 | 16,016 | 7,680 | 183,872 |
| opened | 20,377 | 15,152 | 7,680 | 183,872 |
| offered | 20,391 | 14,752 | 7,680 | 183,872 |
| asked | 26,570 | 15,152 | 7,680 | 183,872 |
| opened | 26,599 | 15,152 | 7,680 | 183,872 |
| offered | 26,614 | 15,152 | 7,680 | 183,872 |
| finished | 26,747 | 11,392 | 7,680 | 183,872 |
| asked | 27,041 | 16,224 | 7,680 | 183,872 |
| opened | 27,069 | 16,224 | 7,680 | 183,872 |
| offered | 27,083 | 16,224 | 7,680 | 183,872 |
| finished | 33,974 | 16,224 | 7,680 | 183,872 |

**R3, c**

| Step | ms after the command | max free sz | max new split | total |
|---|---|---|---|---|
| command | 0 | 320 | 25,600 | 158,912 |
| ring_set | 11 | 288 | 25,600 | 158,912 |
| ring_drawn | 302 | 24,960 | 7,680 | 183,872 |
| pushed | 317 | 24,960 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 778 | 432 | 25,600 | 158,912 |
| asked | 1,762 | 336 | 25,600 | 158,912 |
| opened | 1,804 | 23,936 | 7,680 | 183,872 |
| offered | 1,819 | 23,936 | 7,680 | 183,872 |
| first_get | 1,912 | 23,936 | 7,680 | 183,872 |
| first_refusal | 3,924 | 23,680 | 7,680 | 183,872 |
| pushed | 3,947 | 23,280 | 7,680 | 183,872 |
| asked | 20,313 | 16,128 | 7,680 | 183,872 |
| opened | 20,337 | 15,264 | 7,680 | 183,872 |
| offered | 20,351 | 14,864 | 7,680 | 183,872 |
| asked | 24,489 | 15,264 | 7,680 | 183,872 |
| opened | 24,512 | 15,264 | 7,680 | 183,872 |
| offered | 24,526 | 15,264 | 7,680 | 183,872 |
| finished | 26,695 | 11,200 | 7,680 | 183,872 |
| asked | 26,978 | 16,336 | 7,680 | 183,872 |
| opened | 27,001 | 16,336 | 7,680 | 183,872 |
| offered | 27,015 | 16,336 | 7,680 | 183,872 |
| finished | 33,945 | 16,336 | 7,680 | 183,872 |

**R4, a**

| Step | ms after the command | max free sz | max new split | total |
|---|---|---|---|---|
| command | 0 | 1,072 | 25,600 | 158,912 |
| ring_set | 11 | 1,072 | 25,600 | 158,912 |
| ring_drawn | 293 | 24,960 | 7,680 | 183,872 |
| pushed | 308 | 24,960 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 930 | 1,440 | 25,600 | 158,912 |
| asked | 1,682 | 1,440 | 25,600 | 158,912 |
| opened | 1,724 | 1,440 | 25,600 | 158,912 |
| offered | 1,739 | 1,440 | 25,600 | 158,912 |
| first_get | 1,829 | 1,440 | 25,600 | 158,912 |
| finished | 2,383 | 20,128 | 7,680 | 183,872 |
| pushed | 2,811 | 19,984 | 7,680 | 183,872 |
| asked | 4,267 | 19,984 | 7,680 | 183,872 |
| opened | 4,300 | 19,984 | 7,680 | 183,872 |
| offered | 4,315 | 19,984 | 7,680 | 183,872 |
| first_get | 4,408 | 19,984 | 7,680 | 183,872 |
| finished | 4,929 | 17,696 | 7,680 | 183,872 |

**R5, c**

| Step | ms after the command | max free sz | max new split | total |
|---|---|---|---|---|
| command | 0 | 512 | 25,600 | 158,912 |
| ring_set | 11 | 512 | 25,600 | 158,912 |
| ring_drawn | 21 | 512 | 25,600 | 158,912 |
| pushed | 314 | 24,960 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 801 | 512 | 25,600 | 158,912 |
| asked | 1,817 | 96 | 25,600 | 158,912 |
| opened | 1,880 | 24,192 | 7,680 | 183,872 |
| offered | 1,895 | 24,016 | 7,680 | 183,872 |
| first_get | 1,989 | 24,016 | 7,680 | 183,872 |
| first_refusal | 4,001 | 23,600 | 7,680 | 183,872 |
| pushed | 4,026 | 23,184 | 7,680 | 183,872 |
| asked | 20,394 | 16,000 | 7,680 | 183,872 |
| opened | 20,425 | 15,136 | 7,680 | 183,872 |
| offered | 20,440 | 14,720 | 7,680 | 183,872 |
| asked | 24,585 | 15,136 | 7,680 | 183,872 |
| opened | 24,616 | 15,136 | 7,680 | 183,872 |
| offered | 24,631 | 15,136 | 7,680 | 183,872 |
| finished | 26,802 | 11,040 | 7,680 | 183,872 |
| asked | 27,102 | 16,208 | 7,680 | 183,872 |
| opened | 27,133 | 16,208 | 7,680 | 183,872 |
| offered | 27,148 | 16,208 | 7,680 | 183,872 |
| finished | 34,032 | 16,208 | 7,680 | 183,872 |

**R6, a**

| Step | ms after the command | max free sz | max new split | total |
|---|---|---|---|---|
| command | 0 | 592 | 25,600 | 158,912 |
| ring_set | 11 | 592 | 25,600 | 158,912 |
| ring_drawn | 21 | 592 | 25,600 | 158,912 |
| pushed | 309 | 2,208 | 25,600 | 158,912 |
| asked | 1,388 | 2,208 | 25,600 | 158,912 |
| opened | 1,437 | 1,440 | 25,600 | 158,912 |
| offered | 1,452 | 1,264 | 25,600 | 158,912 |
| first_get | 1,554 | 1,440 | 25,600 | 158,912 |
| finished | 2,172 | 19,904 | 7,680 | 183,872 |
| pushed | 2,543 | 24,960 | 7,680 | 183,872 |
| *BLOCK moved -7,040* | | | | |
| loop | 2,732 | 2,208 | 25,600 | 158,912 |
| asked | 3,908 | 2,208 | 25,600 | 158,912 |
| opened | 3,944 | 1,952 | 25,600 | 158,912 |
| offered | 3,957 | 1,776 | 25,600 | 158,912 |
| first_get | 4,034 | 1,952 | 25,600 | 158,912 |
| finished | 4,621 | 19,824 | 7,680 | 183,872 |

</details>

### What the Dial runs now
- The original `bdial_server`, `json_link`, `game_upload`, `fleet` and `code_sender` are back, checked by sha256 against `03220ead`. Both test switches are removed.
- `dial_board` still has the speaker turned down for the tests, as the user asked.
- The usual 3 games are on it, and it answers.

## The fixed command space, and which change stops the first send
**Trial code, not a fix.** The exact code is in [2026-12-30-dial-trial-code-NOT-A-FIX.txt](2026-12-30-dial-trial-code-NOT-A-FIX.txt), as a diff against `03220ead`. Commands are read into one 2,048-byte buffer made once at startup, after the radio has its memory, and file chunks are decoded inside it.

**Result: with the command space on, 2 of 3 normal first sends reached no wand. In the 9 matching rounds without it, every device got the game.**

### 12 normal rounds, one change at a time (final)
3 of each, mixed order, the usual 3 games.
- **a:** the settings and the build of the 10 rounds that delivered: 512-byte chunks, old list dropped before the rescan, 256-character change on, upload code loaded at the first upload, wands only.
- **b:** a with 1,024-byte chunks, as the app sends them.
- **c:** a with the fixed command space on. It exists only in the trial build, so c also carries that build's extra test code and a memory check after each chunk.
- **d:** a with the stand-in display in the send.

Different from the 10 earlier rounds in all four: leftover icons were removed and every device was checked as idle before each round. The Dial restarted after both.

| Round | Type | "max free sz" at the start | Lowest | Just before the send | Block first used before the send | Largest block just before the send | After it | Got it | Refusals | Pass rule |
|---|---|---|---|---|---|---|---|---|---|---|
| N1 | **a** | 4,800 | 576 | 4,896 | never | 25,600 | 24,576 | yes / yes | 0 | pass |
| N2 | **d** | 4,768 | 1,216 | 3,776 | never | 25,600 | 24,576 | yes / yes / yes | 0 | pass |
| N3 | **b** | 4,432 | 576 | 3,056 | icon01 | 25,600 | 24,576 | yes / yes | 0 | **fail** |
| N4 | **c** | 2,448 | 1,008 | 1,008 | never | 25,600 | 928 | no / no | 12 | **fail** |
| N5 | **c** | 3,760 | 208 | 1,024 | never | 25,600 | 1,024 | yes / yes | 0 | pass |
| N6 | **b** | 4,016 | 752 | 3,568 | chunks | 25,600 | 24,576 | yes / yes | 0 | **fail** |
| N7 | **a** | 3,632 | 704 | 3,632 | never | 25,600 | 25,600 | yes / yes | 0 | pass |
| N8 | **d** | 3,536 | 800 | 2,688 | never | 25,600 | 24,576 | yes / yes / yes | 0 | pass |
| N9 | **d** | 3,248 | 976 | 2,944 | never | 25,600 | 24,576 | yes / yes / yes | 0 | pass |
| N10 | **b** | 3,280 | 496 | 1,712 | chunks | 25,600 | 24,576 | yes / yes | 0 | **fail** |
| N11 | **a** | 4,032 | 1,040 | 2,336 | never | 25,600 | 24,576 | yes / yes | 0 | pass |
| N12 | **c** | 5,120 | 256 | 640 | never | 25,600 | 928 | no / no | 12 | **fail** |

| Setting | Delivered to every device | Passed the pass rule |
|---|---|---|
| a | 3 of 3 | 3 of 3 |
| b, 1,024-byte chunks | 3 of 3 | 0 of 3: the block was used during the upload |
| c, command space | **1 of 3** | 1 of 3 |
| d, display added | 3 of 3, with all 3 icons | 3 of 3 |

- In the failed c rounds the block was whole just before the send, and Python held it afterwards. **So the block is lost during the send itself.** The step is in the section above.
- In a, b and d the block was also used at some point in or after the send, but was free again at the reading after it.
- "max free sz" just before the send was 640 to 1,024 bytes in c and 1,712 to 4,896 in a, b and d. N5 delivered with 1,024 and N4 did not with 1,008, so that figure alone does not decide it.
- c can't say whether the command space itself or the rest of the trial build does it.

### The 15 planned rounds, stopped after 6 (partial)
Trial build, command space on, old list dropped, 256-character change off, 1,024-byte chunks, both wands and the display in every send. Stopped on the user's order.

| Round | Type | "max free sz" at the start | Lowest | Just before the send | Block first used before the send | Largest block just before the send | After it | Got it | Refusals | Pass rule |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 | normal | 2,144 | 1,184 | 1,184 | never | 25,600 | 1,024 | no / no / no | 12 | **fail** |
| S2 | 16 icons | 2,384 | 224 | 896 | never | 25,600 | 1,024 | no / no / no | 12 | **fail** |
| S3 | normal + 1,700-character command | 1,856 | 608 | 992 | long | 25,600 | 1,024 | no / no / no | 12 | **fail** |
| S4 | everything big | 2,352 | 96 | 608 | never | 25,600 | 1,024 | no / no / no | 12 | **fail** |
| S5 | 12 tags | 2,368 | 288 | 512 | never | 25,600 | 1,024 | no / no / no | 12 | **fail** |
| S6 | normal + 1,700-character command | 2,448 | 464 | 1,024 | long | 25,600 | 25,600 | yes / yes / yes | 0 | **fail** |

- S1 to S5 reached no device. S6 reached all three and fails only the pass rule.
- The upload never used the block in these 6 rounds. The 1,700-character command still did, 2 of 2, with the command space on.
- The Dial kept the file and chunk of the first use during the upload: "never" in all 6. The planned take-out rounds were not run.

### Checks of the command space on the Dial (final)
- Partial lines, two commands in one read, noise, bad JSON, `line_too_long` at 2,048 bytes, files in 1 to 1,024-byte chunks, bad base64 and Ctrl-C in the middle of a line: all as before.
- The radio's largest block at startup, 3 restarts each: 25,600 bytes with it on and with it off.
- "max free sz" at startup: 2,224 to 2,256 with it on, 4,656 to 4,688 with it off, 5,872 to 5,904 with the build before it. Earlier the same day the same moment read about 11,800 in most rounds. That part is not explained.

### Changes so far
| Change | With it | Without it | What the tests support |
|---|---|---|---|
| Fixed command space | delivered 1 of 3 | delivered 9 of 9 (a, b, d) | remove |
| 512-byte chunks in place of 1,024 | delivered 3 of 3, pass rule 3 of 3 | delivered 3 of 3, pass rule 0 of 3 | keeps the block unused during the upload; no difference in delivery with 3 games |
| Old list dropped before the rescan | 22 games: passed 7 of 7 | 22 games: passed 2 of 10 | helps with 22 games; not taken out with 3 games |
| 256-character change | on in every a, b and d round | not tested on its own with 3 games | not proven |
| Upload code loaded at startup | passed 4 of 5 | passed 5 of 5 | remove |

**Disproven, or not supported:** that only the number of games matters and not the length of a command; that smaller chunks are enough with 22 games (0 of 6); that loading the upload code at startup helps; that the fixed command space keeps the block free for the send; that adding the display breaks the send (3 of 3 delivered).

## Complete games with 3 games on the Dial, and the worst case
The Dial is limited to 3 games from here on. Each round: restart, 3 games on the Dial, `games.delete` one, upload a complete new game (wand, tags, display, icons, Splat, in the app's order), `games.rescan`, first send to both wands. 512-byte chunks, fix 1 and the 256-character change on. Pass = both wands got it, no refusal, and the big area was never used before the send.

**Typed commands, not the app. All first sends in this section reached both wands unless a table says otherwise.**

| Round | Upload code loaded | 1,700-character command after the rescan | Free storage at the start | "max free sz" at the start | Lowest "max free sz" | Big area, least ever free | Big area first used | Wand 1 / 2 got it | Refusals | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | at startup | no | - | 8,176 | 1,056 at icons | 136 | icons | yes / yes | 0 | **fail** |
| F2 | at the first upload | no | - | 11,808 | 32 at splat | 25,612 | never | yes / yes | 0 | pass |
| F3 | at the first upload | no | - | 11,680 | 2,096 at chunks | 25,624 | never | yes / yes | 0 | pass |
| F4 | at startup | no | - | 8,448 | 1,360 at icons | 25,628 | never | yes / yes | 0 | pass |
| F5 | at the first upload | no | - | 11,808 | 752 at tags | 25,628 | never | yes / yes | 0 | pass |
| F6 | at startup | no | - | 8,752 | 1,248 at display | 25,628 | never | yes / yes | 0 | pass |
| F7 | at startup | no | - | 8,448 | 2,192 at splat | 25,616 | never | yes / yes | 0 | pass |
| F8 | at the first upload | no | - | 11,952 | 784 at tags | 25,616 | never | yes / yes | 0 | pass |
| F9 | at startup | no | - | 8,400 | 528 at splat | 25,600 | never | yes / yes | 0 | pass |
| F10 | at the first upload | no | - | 11,888 | 1,856 at icons | 25,600 | never | yes / yes | 0 | pass |
| F11 | at the first upload | yes | 268 KB | 11,888 | 832 at splat | 136 | long | yes / yes | 0 | **fail** |
| F12 | at the first upload | yes | 268 KB | 11,808 | 800 at splat | 164 | long | yes / yes | 0 | **fail** |
| F13 | at the first upload | yes | 268 KB | 8,496 | 1,184 at icons | 164 | long | yes / yes | 0 | **fail** |

- The complete game is 18,425 bytes in 7 files, with 3 icons. The menu, the active game and the 3 games were right after every round.
- **Loading the upload code at startup: 4 of 5. Loading it at the first upload, as now: 5 of 5.** One round is a small difference. In F1 the block was used while the icons came in and was free again before the send.
- "Lowest max free sz" got down to 32 bytes in a round that passed, so there is little to spare.
- **A 1,700-character command used the block in 3 of 3 rounds,** even with both changes on. It is about the size of a full-class send in which each wand drops a game. Both wands still got the game each time.
- The first 10 rounds have no storage figure; it was added after them.

### Deleted games leave their icons on the Dial
- `games.delete` removes a game's code and tag files but not its `<slug>_icons/` folder. `games.clear` has the same gap: with 3 games on the Dial, it left the 3 icon files of the one game that had icons. Nothing else was left behind, and the menu was right.
- After 9 deleted games with 3 icons each, free storage was down to 16 KB; removing the 9 folders brought it to 268 KB. **A Dial whose games are often replaced can fill up this way.** Not fixed, only reported. For the tests, the leftover folders were removed between rounds.

### Three worst-case games do not fit on the Dial
- One worst-case game is 136,037 bytes in 20 files: a 31,900-byte wand file, a 31,900-byte display file, an 8,000-byte Splat file, 12 tags and 16 icons of 4,000 bytes. The names have 16 letters.
- With no games on it the Dial had 332 KB free of 768 KB. Two such games fit. The third upload stopped with `write_failed` (error 28, storage full). The Dial kept running.
- So each worst-case round uploads and sends **one** full-size game. The other two have the same kind of names, 12 tags and every file type, but small files and no icons. The icons of the game being replaced are removed before the round, or the new game would not fit.

### The worst case: 0 of 5 pass
Upload code loaded at the first upload. Every device was stopped and answered as idle before each round. A game "arrived" by the wand's own log.

| Round | Free storage at the start | "max free sz" at the start | Lowest "max free sz" | Big area, least ever free | Big area first used | Wand 1 / wand 2 / stand-in display got it | Icons on the display | Only its own files | Refusals | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | 220 KB | 3,328 | 1,440 at icon02 | 124 | wand | no / no / did not answer | - | no | 12 | **fail** |
| W2 | 220 KB | 3,072 | 400 at delete | 112 | wand | no / no / did not answer | - | no | 12 | **fail** |
| W3 | 220 KB | 3,024 | 784 at icon02 | 112 | wand | no / no / did not answer | - | no | 12 | **fail** |
| W4 | 220 KB | 2,912 | 928 at icon11 | 112 | wand | no / no / did not answer | - | no | 12 | **fail** |
| W5 | 220 KB | 2,912 | 432 at tags | 136 | wand | yes / yes / did not answer | - | yes | 0 | **fail** |

- **In all 5 rounds the block was first used while the wand file came in.** In 4 of them the radio then refused 12 times and neither wand got the game.
- In W5 both wands got the game and reported it running, so a 31,900-byte game is not too big for a wand. The 16,000-byte rounds were not needed.
- The stand-in display did not answer in these 5 rounds, so sending it a worst-case game is **not tested**. It answered again later.
- The menu showed all 12 tags and the active game was right in every round.

"max free sz" after each file. It does not shrink file by file: it falls until Python takes the radio's block, and then jumps to about 20,000.

| After | W1 | W2 | W3 | W4 | W5 |
|---|---|---|---|---|---|
| start | 3,328 | 3,072 | 3,024 | 2,912 | 2,912 |
| delete | 1,904 | 400 | 1,472 | 1,424 | 1,456 |
| begin | 1,920 | 1,152 | 1,232 | 1,072 | 1,504 |
| wand | 21,088 | 21,216 | 18,784 | 21,808 | 1,680 |
| tags | 3,088 | 1,392 | 1,232 | 21,600 | 432 |
| display | 21,568 | 1,856 | 1,072 | 20,288 | 21,744 |
| icon01 | 3,088 | 22,704 | 896 | 1,424 | 1,280 |
| icon02 | 1,440 | 22,064 | 784 | 1,296 | 21,424 |
| icon03 | 20,112 | 22,064 | 784 | 22,784 | 22,560 |
| icon04 | 22,000 | 19,936 | 20,256 | 24,704 | 18,720 |
| icon05 | 19,664 | 20,240 | 22,896 | 24,960 | 21,696 |
| icon06 | 3,088 | 21,504 | 24,240 | 22,896 | 22,528 |
| icon07 | 20,000 | 21,504 | 22,336 | 22,928 | 19,360 |
| icon08 | 18,336 | 21,504 | 24,080 | 19,888 | 22,528 |
| icon09 | 3,088 | 19,376 | 19,760 | 22,032 | 20,800 |
| icon10 | 20,960 | 20,064 | 24,272 | 18,944 | 22,528 |
| icon11 | 2,720 | 21,504 | 19,600 | 928 | 19,200 |
| icon12 | 22,928 | 18,448 | 20,480 | 20,272 | 20,080 |
| icon13 | 20,688 | 19,936 | 19,536 | 22,640 | 22,528 |
| icon14 | 19,296 | 21,440 | 17,136 | 20,544 | 18,320 |
| icon15 | 21,936 | 18,336 | 20,912 | 17,760 | 19,680 |
| icon16 | 21,696 | 20,320 | 22,640 | 20,544 | 22,464 |
| splat | 19,056 | 19,760 | 19,088 | 19,776 | 18,992 |
| rescan | 21,712 | 22,368 | 21,984 | 21,632 | 992 |

### Which part does it: icons or tags, not big files
All three games on the Dial are of the same kind in these rounds. **W rounds differ in this:** there, two of the three games are small.

| Round | Free storage at the start | "max free sz" at the start | Lowest "max free sz" | Big area, least ever free | Big area first used | Wand 1 / wand 2 / stand-in display got it | Icons on the display | Only its own files | Refusals | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| B1 | 112 KB | 6,400 | 1,648 at wand | 25,624 | never | yes / yes / did not answer | - | yes | 0 | pass |
| B2 | 112 KB | 5,968 | 624 at wand | 25,624 | never | yes / yes / did not answer | - | yes | 0 | pass |
| I1 | 52 KB | 6,144 | 112 at icon14 | 136 | icon08 | yes / yes / yes | 16 of 16 | yes | 0 | **fail** |
| I2 | 52 KB | 5,712 | 192 at icon13 | 136 | icon14 | no / no / no | 0 of 16 | no | 12 | **fail** |
| T1 | 280 KB | 3,472 | 96 at display | 284 | splat | no / yes / yes | 0 of 0 | no | 1 | **fail** |
| T2 | 280 KB | 3,152 | 176 at tags | 25,816 | never | yes / yes / yes | 0 of 0 | yes | 0 | pass |

- **B, big files only: 2 of 2 pass,** with the same 31,900-byte wand file as the worst case.
- **I, 16 icons only: 0 of 2.** The block was first used while icon 8 and icon 14 came in. In I2 no device got the game.
- **T, 12 tags only: 1 of 2.** In T1 the radio refused once, and wand 1 logged no pull.
- With 12 tags on all three games, "max free sz" at the start was 2,912 to 3,472 bytes; without them, 5,712 to 6,400.
- The display got every icon in I1, 16 of 16, and only its own files.

### At which chunk is the block first used?
The logs can't say. The W rounds have readings before the first chunk and after the last of the wand file's 63 chunks, and none between. In the I rounds it was icon 8 and icon 14, so not the same place each time. The next rounds record the file and chunk on the Dial.

## Smaller upload chunks, and what `file.begin` costs
A new 3,720-byte game in each round, typed upload, one restart per round, sent to both wands. Pass = both wands got it, no refusal, and the big area was never used from `file.begin` to the send. The 22-game rounds were stopped after 6, on the user's instruction. The 27-game rounds and the 25-address send were not run.

**With 22 games no chunk size passed. With 3 games, both changes and 512-byte chunks passed 3 of 3.**

| Round | Games | Chunk bytes | Changes on | "max free sz" at the start | after `file.begin` | Big area, least ever free | Free at the send | Refusals | Wand 1 / 2 got it | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| C22.1 | 22 | 512 | fix 1 + 256-character | 2,432 | 624 | 104 | 152 | 12 | no / no | fail |
| C22.2 | 22 | 1024 | none | 2,528 | 784 | 104 | 152 | 12 | no / no | fail |
| C22.3 | 22 | 256 | fix 1 + 256-character | 2,320 | 416 | 276 | 300 | 0 | yes / yes | fail |
| C22.4 | 22 | 1024 | fix 1 + 256-character | 2,320 | 896 | 112 | 160 | 12 | no / no | fail |
| C22.5 | 22 | 512 | fix 1 + 256-character | 2,480 | 320 | 112 | 160 | 12 | no / no | fail |
| C22.6 | 22 | 256 | fix 1 + 256-character | 2,384 | 480 | 280 | 308 | 1 | no / yes | fail |
| C3.1 | 3 | 1024 | none | 12,400 | 3,136 | 112 | 25,764 | 0 | yes / yes | fail |
| C3.2 | 3 | 512 | fix 1 + 256-character | 12,336 | 3,616 | 25,624 | 25,764 | 0 | yes / yes | **pass** |
| C3.3 | 3 | 512 | fix 1 + 256-character | 12,352 | 3,440 | 25,624 | 25,764 | 0 | yes / yes | **pass** |
| C3.4 | 3 | 1024 | none | 12,208 | 3,808 | 108 | 25,764 | 0 | yes / yes | fail |
| C3.5 | 3 | 1024 | none | 12,352 | 5,120 | 112 | 160 | 0 | yes / yes | fail |
| C3.6 | 3 | 512 | fix 1 + 256-character | 12,352 | 3,488 | 25,624 | 25,764 | 0 | yes / yes | **pass** |

- In every failed round the block was first used while the chunks came in, not in `file.begin` and not in the rescan.
- With 22 games Python kept the block through the send every time. With 3 games and no changes it was used in all 3 rounds, but it was free again before the send in two of them, and all three sends arrived with no refusal.
- 256-byte chunks with 22 games: one send arrived with no refusal. In the other, the radio refused the Dial's first message to wand 1, so wand 1 logged no pull at all.
- 512-byte chunks without the changes were not tested, so the pass with 3 games can't be credited to one of them.

**What `file.begin` costs.** Restart, read, `file.begin`, read, `file.abort`, read, `gc.collect`, read. No chunk is sent.

| Games | How | Free: start | `file.begin` | `file.abort` | `gc.collect` | Largest piece: start | `file.begin` | `file.abort` | `gc.collect` |
|---|---|---|---|---|---|---|---|---|---|
| 22 | as asked | 8,944 | 560 | 3,536 | 5,328 | 3,648 | 544 | 1,296 | 1,024 |
| 22 | as asked | 8,816 | 6,624 | 2,672 | 5,280 | 3,776 | 1,040 | 1,040 | 1,040 |
| 22 | as asked | 7,840 | 2,464 | 4,880 | 5,328 | 3,760 | 336 | 1,600 | 768 |
| 22 | memory cleared first | 8,992 | 2,336 | 4,816 | 5,168 | 3,744 | 992 | 1,696 | 1,600 |
| 22 | memory cleared first | 9,008 | 2,368 | 4,832 | 5,296 | 3,568 | 1,008 | 1,696 | 1,712 |
| 22 | memory cleared first | 8,992 | 2,432 | 4,976 | 5,248 | 3,536 | 992 | 1,712 | 1,776 |
| 3 | as asked | 16,064 | 7,424 | 13,184 | 12,416 | 13,952 | 7,408 | 4,736 | 4,736 |
| 3 | as asked | 15,952 | 6,736 | 13,072 | 12,384 | 13,936 | 6,720 | 4,032 | 4,048 |
| 3 | as asked | 15,856 | 6,176 | 12,080 | 12,544 | 14,032 | 6,160 | 3,952 | 7,376 |
| 3 | memory cleared first | 16,128 | 9,584 | 5,552 | 12,464 | 13,808 | 5,568 | 5,456 | 4,160 |
| 3 | memory cleared first | 16,128 | 9,584 | 5,552 | 12,464 | 13,840 | 5,584 | 5,472 | 4,160 |
| 3 | memory cleared first | 16,128 | 9,584 | 5,552 | 12,464 | 13,840 | 5,600 | 5,488 | 4,160 |

- **With memory cleared first, the clean comparison, `file.begin` uses about 6,600 bytes and about 2,900 come back. About 3,700 stay in use,** with 22 games and with 3.
- A second `file.begin` in the same restart leaves nothing more in use, so it is a one-time cost. It fits the upload code, which loads at the first `file.begin`.
- **The largest free piece does not come back:** from 3,536 to 3,776 bytes at the start to 768 to 1,776 after `gc.collect` with 22 games; from about 13,900 to between 4,048 and 7,376 with 3 games.
- At the start, with memory cleared, there are about 7,100 bytes less free with 22 games than with 3. That is about 375 bytes per game.
- `file.begin` and `file.abort` never touched the big area.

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

- The plan expected no change at 450 characters, but it dropped every time. That was because of the 27 games; see the next section.
- The other three memory areas never changed.

## Which command length uses up the block
**Correction:** an earlier version of this section said that length made no difference with 22 games. That was wrong. The block was used and then given back before the second reading. The "least ever free" figure of the big area shows it.

One restart per round. The areas and `mem_info()` are read once before and once after. A round counts as "used" when the least-ever-free figure fell during the command.

| Command length | Used the block, 3 games | 22 games | 27 games | 22 games, 256-character change |
|---|---|---|---|---|
| no command | - | 0 of 3 | 0 of 3 | - |
| no padding | 0 of 3 | 0 of 3 | 0 of 3 | 0 of 3 |
| 100 | - | 0 of 3 | - | - |
| 200 | - | 0 of 3 | - | - |
| 300 | 0 of 3 | 0 of 3 | - | - |
| 450 | 0 of 3 | 0 of 3 | 3 of 3 | 0 of 3 |
| 500 | - | 0 of 3 | - | - |
| 520 | 0 of 3 | 3 of 3 | - | 0 of 3 |
| 1100 | - | 3 of 3 | 3 of 3 | 1 of 3 |

- **With 22 games the limit is between 500 and 520 characters,** as the plan expected (513).
- **Which starting "max free sz" goes with a drop:** the list that holds the command doubles, and needs 2,048 bytes in one piece from 257 characters, 4,096 from 513 and 8,192 from 1,025. The block was used when that need was larger than "max free sz", and not otherwise. This fits 45 of 45 rounds that sent a command with the original file.
- With 27 games the largest free piece is under 2,048 bytes, so 450 characters is already too long. With 3 games it is over 14,000, and 520 characters does no harm.
- **Step 2, the 256-character change: better, not enough.** It fixed 520 characters (0 of 3, from 3 of 3), but 1,100 characters still used the block in 1 of 3 rounds. That round started with a "max free sz" of 3,280 bytes, more than the 1,024 the list now needs, so the list is not the only thing that needs room. The finished line is also copied several times while it is put together and read, each copy up to 1,100 bytes. That is a possible reason, not tested.
- The plan expected no use at any length, so the upload, class-size and control rounds have not been started.
- Python sometimes gives the block back and sometimes keeps it. It was kept in step 1's nine rounds and in all six upload rounds. Why is not tested.

| Round | Games | Command length | One piece needed | "max free sz" at the start | Big area, least ever free, before | after | Used | Free 2 s later |
|---|---|---|---|---|---|---|---|---|
| N1 | 22 | 200 | 1,024 | 3,360 | 25,808 | 25,808 | no | 25,992 |
| N2 | 22 | no command | - | 2,528 | 25,808 | 25,808 | no | 25,992 |
| N3 | 22 | 100 | 512 | 3,008 | 25,808 | 25,808 | no | 25,992 |
| N4 | 22 | no padding | 128 | 2,832 | 25,808 | 25,808 | no | 25,992 |
| N5 | 22 | 300 | 2,048 | 2,736 | 25,820 | 25,820 | no | 26,004 |
| N6 | 22 | 450 | 2,048 | 2,576 | 25,820 | 25,820 | no | 26,004 |
| N7 | 22 | no command | - | 2,688 | 25,820 | 25,820 | no | 26,004 |
| N8 | 22 | 300 | 2,048 | 2,544 | 25,820 | 25,820 | no | 26,004 |
| N9 | 22 | 100 | 512 | 2,544 | 25,820 | 25,820 | no | 26,004 |
| N10 | 22 | 450 | 2,048 | 2,656 | 25,808 | 25,808 | no | 25,992 |
| N11 | 22 | no padding | 128 | 2,544 | 25,808 | 25,808 | no | 25,992 |
| N12 | 22 | 200 | 1,024 | 2,560 | 25,808 | 25,808 | no | 25,992 |
| N13 | 22 | 100 | 512 | 2,192 | 25,820 | 25,820 | no | 26,004 |
| N14 | 22 | 450 | 2,048 | 2,720 | 25,808 | 25,808 | no | 25,992 |
| N15 | 22 | 200 | 1,024 | 2,832 | 25,808 | 25,808 | no | 25,992 |
| N16 | 22 | no command | - | 2,896 | 25,820 | 25,820 | no | 26,004 |
| N17 | 22 | 300 | 2,048 | 2,688 | 25,796 | 25,796 | no | 25,980 |
| N18 | 22 | no padding | 128 | 2,432 | 25,808 | 25,808 | no | 25,992 |
| N19 | 22 | 520 | 4,096 | 2,784 | 25,808 | 388 | **yes** | 25,992 |
| N20 | 22 | 500 | 2,048 | 2,704 | 25,808 | 25,808 | no | 25,992 |
| N21 | 22 | 1100 | 8,192 | 2,384 | 25,808 | 388 | **yes** | 25,992 |
| N22 | 22 | 500 | 2,048 | 3,024 | 25,808 | 25,808 | no | 25,992 |
| N23 | 22 | 1100 | 8,192 | 2,688 | 25,808 | 388 | **yes** | 25,992 |
| N24 | 22 | 520 | 4,096 | 2,656 | 25,808 | 388 | **yes** | 25,992 |
| N25 | 22 | 1100 | 8,192 | 2,688 | 25,808 | 388 | **yes** | 25,992 |
| N26 | 22 | 520 | 4,096 | 3,264 | 25,808 | 388 | **yes** | 25,992 |
| N27 | 22 | 500 | 2,048 | 2,784 | 25,796 | 25,796 | no | 25,980 |
| N28 | 3 | 450 | 2,048 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N29 | 3 | no padding | 128 | 14,320 | 25,820 | 25,820 | no | 26,004 |
| N30 | 3 | 300 | 2,048 | 14,320 | 25,820 | 25,820 | no | 26,004 |
| N31 | 3 | 520 | 4,096 | 15,296 | 25,820 | 25,820 | no | 26,004 |
| N32 | 3 | 300 | 2,048 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N33 | 3 | 450 | 2,048 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N34 | 3 | 520 | 4,096 | 14,320 | 25,820 | 25,820 | no | 26,004 |
| N35 | 3 | no padding | 128 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N36 | 3 | 450 | 2,048 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N37 | 3 | 520 | 4,096 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N38 | 3 | no padding | 128 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N39 | 3 | 300 | 2,048 | 15,312 | 25,820 | 25,820 | no | 26,004 |
| N40 | 27 | 450 | 2,048 | 1,504 | 1,024 | 388 | **yes** | 25,992 |
| N41 | 27 | no command | - | 1,440 | 1,024 | 1,024 | no | 25,992 |
| N42 | 27 | 1100 | 8,192 | 416 | 25,808 | 388 | **yes** | 25,992 |
| N43 | 27 | no padding | 128 | 1,488 | 1,024 | 1,024 | no | 25,992 |
| N44 | 27 | 1100 | 8,192 | 1,488 | 1,024 | 388 | **yes** | 25,992 |
| N45 | 27 | 450 | 2,048 | 1,424 | 1,024 | 388 | **yes** | 25,992 |
| N46 | 27 | no padding | 128 | 656 | 25,808 | 25,808 | no | 25,992 |
| N47 | 27 | no command | - | 816 | 25,808 | 25,808 | no | 25,992 |
| N48 | 27 | no command | - | 880 | 25,808 | 25,808 | no | 25,992 |
| N49 | 27 | 1100 | 8,192 | 1,008 | 25,808 | 388 | **yes** | 25,992 |
| N50 | 27 | 450 | 2,048 | 1,472 | 1,188 | 388 | **yes** | 25,992 |
| N51 | 27 | no padding | 128 | 720 | 25,808 | 25,808 | no | 25,992 |
| N52 | 22, with the change | 520 | 1,024 | 2,688 | 25,808 | 25,808 | no | 25,992 |
| N53 | 22, with the change | no padding | 128 | 2,688 | 25,808 | 25,808 | no | 25,992 |
| N54 | 22, with the change | 1100 | 1,024 | 3,360 | 25,808 | 25,808 | no | 25,992 |
| N55 | 22, with the change | 450 | 1,024 | 3,120 | 25,796 | 25,796 | no | 25,980 |
| N56 | 22, with the change | no padding | 128 | 2,896 | 25,808 | 25,808 | no | 25,992 |
| N57 | 22, with the change | 1100 | 1,024 | 3,280 | 25,808 | 388 | **yes** | 25,992 |
| N58 | 22, with the change | 450 | 1,024 | 3,024 | 25,808 | 25,808 | no | 25,992 |
| N59 | 22, with the change | 520 | 1,024 | 3,264 | 25,808 | 25,808 | no | 25,992 |
| N60 | 22, with the change | 1100 | 1,024 | 2,768 | 25,808 | 25,808 | no | 25,992 |
| N61 | 22, with the change | 520 | 1,024 | 2,688 | 25,808 | 25,808 | no | 25,992 |
| N62 | 22, with the change | no padding | 128 | 3,344 | 25,808 | 25,808 | no | 25,992 |
| N63 | 22, with the change | 450 | 1,024 | 3,152 | 25,808 | 25,808 | no | 25,992 |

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
