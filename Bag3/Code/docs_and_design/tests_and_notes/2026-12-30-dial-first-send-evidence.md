# Dial first send: data points and where each one comes from (Dec 30 2026)

Data only, no verdicts. The lists came from Jenn. Each point was checked against its source, and the differences are marked **Corrected** or **Added**.

- **Block:** the radio's roughly 25,000-byte memory block.
- **Arrived:** both wands got the game, by the wands' own logs.
- **Pass, old rule:** arrived, no radio refusals, and the block not used before the send. "Pass" in the tables below means this one.
- **Pass, new rule (Jenn, Dec 30, for new rounds):** the block is free at the send (largest piece in its area 24,576 or more), every device gets the game, and no radio refusals. Use of the block during the upload is still recorded. Old rounds that are rescored show both.
- **Fix 1:** the old game list is dropped before the rescan.

## Sources
Line numbers are for the commit given.

| Tag | File | Commit |
|---|---|---|
| MEM | `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/MEMDIAG.md` | `47df5209` |
| MPY | same folder, `MPY_BROWSER.md` | `47df5209` |
| DET | same folder, `DETERMINATION.md` | `47df5209` |
| PRO | same folder, `PROGRESS.md` | `47df5209` |
| REP | `Bag3/Code/docs_and_design/tests_and_notes/2026-12-30-teacher-app-hardware-results.md` | `8291c770` |
| REP2 | the same file, later commit | `a872aa91` |
| REP3 | the same file, later commit | `e8113f9d` |
| ISS | `Bag3/Code/known_issues/2026-12-30-dial-first-send-after-rescan.md` | `1e960ab8` |
| LOG | `hw-run-2026-12-29/logs/jobs/` on the bench laptop | not in the repo |

## December: restart, then send, no upload

| Data point | Source | Check |
|---|---|---|
| .py files: 0 of 3 first sends arrived | MEM 76-83 | Matches. |
| .py files: largest block 7,680 | MEM 134-135 | Matches for the whole Dial. The area that holds the radio's block had 1,536 at most (MEM 141-149). Read on a separate restart (MEM 32). |
| .py files, memory cleared before the send: 0 of 3 | MEM 91-107 | **Corrected:** 0 of 3 by the Dial's count, 1 of 3 by the wands' logs. In trial 1 both wands logged the game, with no refusals; the Dial counted one of them as a timeout (MEM 91, 95-105). |
| .py files, quick retries: 0 of 3 | MEM 115-119 | Matches. 16 refusals each, retries included. |
| .mpy files: 3 of 3 | MEM 171-175 | Matches. |
| .mpy files: 20 of 20 | MPY 105-109 | Matches. 40 of 40 wand pulls, no refusals. |
| .mpy files: largest block 24,576 to 26,624 | MEM 181-183 | Matches, for the 3 trials, read on a separate restart. After the send it was 26,624 to 27,648. |
| **Added:** other .py first sends: 1 of 4 arrived, then 0 of 3, and two single sends that failed | PRO 117; PRO 210-214; PRO 8 and DET 22 | The one that arrived was A1 trial 3. Firmware versions differ between these sets. |
| **Added:** two more .mpy first sends, both arrived | MPY 49, 51 | Run before the 20. |

## Dec 30: more than 3 games on the Dial

| Data point | Source | Check |
|---|---|---|
| Rescan before the send: 6 of 8 starts failed. No rescan: 0 of 3 failed | ISS 28, 37-44; REP 378 | Numbers match. **Corrected:** only trial T2 is recorded with 22 games, and T3 repeated its steps without the rescan (ISS 51, 44); the sources don't give a count for the other starts. A seventh start had 1 refusal and got through to the one wand that was on (ISS 40). |
| Fix 1 on: 7 of 7 passed | REP 326; rounds REP 362-374 | Matches. 22 games, rescan, no upload. |
| Fix 1 off: 2 of 10 | REP 325, 327; rounds REP 357-375 | Matches: 0 of 3 plus 2 of 7. The largest block was 7,680 in all 10, including the 2 that passed. |
| **Added:** no rescan: 3 of 3 passed | REP 324; rounds REP 356, 358, 360 | A separate set from the 3 starts in ISS. |
| Uploads with 1,024, 512 and 256-byte chunks: block used 6 of 6, 1 of 6 arrived | REP 157-162 | Matches. Two rounds of each size. One of the 1,024 rounds had no changes on; the other five had fix 1 and 256-character steps. In C22.6 one of the two wands got it. |
| Block use matched "piece needed is larger than the largest free piece": 45 of 45 command rounds | REP 249; rounds REP 257 on | Matches. It covers rounds with the original command reading, at 3, 22 and 27 games, not only 22. There was no send in these rounds. |
| 256-character steps, no other change: long commands failed 1 of 3 | REP 246, 251 | Matches for 1,100 characters. "Failed" means the block was used; there was no send. At 520 characters it was 0 of 3, against 3 of 3 without the change (REP 245). |
| **Added:** six more upload rounds, no send: block used 6 of 6, fix 1 on in 4 | REP 203-208 | 22 to 27 games (REP 212). The Dial crashed in the sixth, with fix 1 off (REP 211). |

## Dec 30: 3 games on the Dial

| Data point | Source | Check |
|---|---|---|
| 1,024-byte chunks, no changes: block used 3 of 3, arrived 3 of 3, no refusals | REP 163, 166, 167 | Matches. The block was free again before the send in two of the three (REP 171). |
| 512-byte chunks, fix 1, 256-character steps: 3 of 3 passed, block not used | REP 164, 165, 168 | Matches. |
| Same, game with all parts: arrived 10 of 10 | REP 55-64 | Matches. |
| Pass rule: 5 of 5 with the upload code on demand, 4 of 5 at startup | REP 55-64, 70 | Matches. The failure is F1: block used at the icons, free again before the send. |
| Same, 1,700-character command after the rescan: block used 3 of 3, arrived 3 of 3 | REP 65-67, 72 | Matches. |
| Everything big: block used 5 of 5, arrived 1 of 5 | REP 89-93 | Matches. First used during the wand file in all 5. The stand-in display did not answer. Two of the three games were small (REP 130). |

## Dec 30: one part big
These rounds are pushed, so the source is REP. The three games on the Dial were all of the same kind (REP 130).

| Data point | Source | Check |
|---|---|---|
| Big files only: 2 of 2 passed | REP 134, 135 | Matches. The stand-in display did not answer. |
| 16 icons only: first round used the block at icon 8 and arrived | REP 136 | Matches. The display got 16 of 16 icons. |
| 16 icons only, second round | REP 137 | **Added:** block used at icon 14, 12 refusals, no device got the game. |
| 12 tags only | REP 138, 139 | **Added:** first round: block used at the Splat file, 1 refusal, wand 1 did not get it, wand 2 and the display did. Second round: passed, all three devices. |

## Dec 30: new command space (one fixed 2,048-byte buffer)
Not in REP yet. The source is the bench logs.

| Data point | Source | Check |
|---|---|---|
| Startup, largest free piece: 2,256 on, 4,688 off | LOG `fixed_startup.log` 9, 20, 31, 42, 53, 64 | **Corrected:** three restarts each, not one. On: 2,256, 2,256, 2,224. Off: 4,688, 4,688, 4,656. |
| Largest block 25,600 both ways | LOG `fixed_startup.log` 10, 21, 32, 43, 54, 65 | Matches, all six. |
| On, 1,024-byte chunks, fix 1, display added. Normal, 16 icons, normal plus 1,700-character command, everything big: arrived 0 of 4, 12 refusals each | LOG `fixed_rounds.log`, sends at 181, 661, 945, 1493 | Matches. The 256-character steps were off. |
| In those 4: block whole before the send, gone after | LOG `fixed_rounds.log` before: 180, 660, 944, 1492; after: 245, 724, 1007, 1555 | Matches. Largest piece in that area 25,600 before and 1,024 after. In the 1,700-character round the command had used the block for a moment before the send. |
| Largest free piece before the send: 608 to 1,184 | LOG `fixed_rounds.log`, the `max free sz` line before each send | Matches: 1,184, 896, 992, 608. |
| Earlier normal rounds that arrived: 2,272 to 4,992 | LOG `full_ten.log`, the same line before each send | Matches, for the 10 rounds in REP 55-64. REP itself gives only the reading at the start and the lowest one. |
| **Added:** round 5, 12 tags: did not arrive, 12 refusals, block gone after | LOG `fixed_rounds.log` 1762, 1763, 1797, 1825 | Largest free piece before the send 512. |
| **Added:** round 6, normal plus 1,700-character command again: arrived, display too, no refusals, block whole after | LOG `fixed_rounds.log` 2035, 2036, 2056, 2068 | Largest free piece before the send 1,024. The command had used the block for a moment before the send. |
| **Added:** new command space on, all rounds: arrived 1 of 6 | the rows above | The set was stopped after round 6. |

## Dec 30: rounds a to d, and readings inside the send
Normal game, 3 games on the Dial. b = a with 1,024-byte chunks; c = a with the new command space, on the trial build with its extra test code; d = a with the stand-in display.

| Data point | Source |
|---|---|
| Every device got the game: a 3 of 3, b 3 of 3, c 1 of 3, d 3 of 3 | REP2 248-259, 263-266 |
| Block used before the send: a 0 of 3, b 3 of 3 (whole again at the send), c 0 of 3, d 0 of 3 | REP2 248-259 |
| Largest free piece before the send: c 1,008 (failed), 1,024 (arrived), 640 (failed); a, b and d 1,712 to 4,896 | REP2 248-259 |
| With readings inside the send (`bc84aabe`): a arrived 3 of 3, c 0 of 3 | REP2 55-60 |
| c, 3 of 3: the block was taken between "asked" and "opened" for wand 1, and was still taken at the last reading. In a it was free at that step, 3 of 3 | REP2 55-60 |
| Largest free piece at "asked" for wand 1: c 240, 336, 96; a 1,264, 1,440, 2,208. That step allocates 512 bytes in one piece (`code_sender.py` 81) and opens the file twice | REP2 62 |
| The block was also taken by "pushed" in 5 of 6 rounds, and was back before "asked" | REP2 64 |
| It was taken by "finished" for wand 1 in every a round. In R4 it stayed taken through wand 2's transfer, and wand 2 got the game with no refusal | REP2 65 |
| 3 games, no new command space, block whole just before the send: every device the game was sent to got it, 36 of 36, the upload rounds below included | LOG, "TMEM send" lines |
| 3 games, no new command space, block already taken just before the send: 2 of 13 arrived. One was everything big; the other was a small game with none of the changes on (1,024-byte chunks, 14:26). Failed: 6 everything big, 2 with 16 icons, 3 with 12 tags | LOG `worst_*.log`, `up.log`, `chunks_3.log`, "TMEM send" lines |
| "Whole" includes two rounds that read 24,576 instead of 25,600. Both arrived. When taken, the largest piece in that area was 108 to 272 | LOG `full_ten.log` 14:49 and 14:50 |

## Dec 30: readings inside the upload (`244b18a2`)
Settings a, 3 games on the Dial. The display was in every send except the normal round.

| Data point | Source |
|---|---|
| Every device got the game: normal 1 of 1, everything big 0 of 2, 16 icons 1 of 2, 12 tags 0 of 2 | REP3 55-61 |
| The two that arrived had the block whole just before the send. The other five had 108 to 272 bytes as the largest piece there | REP3 55-61 |
| The block was taken 22 times: 13 at "read", 6 at "parsed", 2 at "idle", 1 at "scanned" | REP3 64 |
| It often came back during the upload, by itself | REP3, the table of every loss and return |
| 16 icons, second round: at the rescan, the only thing found in the block's area was the text of the last file's checksum | LOG `up.log`, heap maps after "dropped" and "collected"; my reading of the map |
| 12 tags, first round: the upload's list of finished files and the active game's name were in it | the same |
| Everything big, first round: about five 16-byte pieces I could not identify | the same |
| 12 tags, second round: the block was back after the rescan, then taken while the 276-character send command was read | REP3 68 |

## Rounds rescored with the new rule
Three games on the Dial, no new command space unless it says so. Both results are shown. "Sent to" matters: the new rule counts only devices the game was sent to.

| Rounds | Old rule | New rule | Sent to | Source |
|---|---|---|---|---|
| Small game, 1,024-byte chunks, no changes | 0 of 3 | **2 of 3**; the third arrived with the block taken | wands | LOG `chunks_3.json` |
| Small game, 512-byte chunks, settings a | 3 of 3 | 3 of 3 | wands | same |
| Normal, upload code at startup or on demand | 9 of 10 | **10 of 10** | wands | LOG `full_ten.json` |
| Normal, plus a dummy 1,700-character command before the send | 0 of 3 | **3 of 3** | wands | LOG `full_long.json` |
| a, normal | 3 of 3 | 3 of 3 | wands | LOG `twelve.json` |
| b, normal, 1,024-byte chunks | 0 of 3 | **3 of 3** | wands | same |
| c, normal, new command space | 1 of 3 | 1 of 3 | wands | same |
| d, normal | 3 of 3 | 3 of 3 | wands and display | same |
| a with send readings | 2 of 3 | **3 of 3** | wands | LOG `six.json` |
| c with send readings | 0 of 3 | 0 of 3 | wands | same |
| Normal with upload readings | 0 of 1 | **1 of 1** | wands | LOG `up.json` |
| Big files only | 2 of 2 | 2 of 2 | wands; the display did not answer | LOG `worst_bigfiles.json` |
| 16 icons, afternoon | 0 of 2 | **1 of 2** | wands and display | LOG `worst_icons16.json` |
| 16 icons with upload readings | 0 of 2 | **1 of 2** | wands and display | LOG `up.json` |
| 12 tags, afternoon | 1 of 2 | 1 of 2 | wands and display | LOG `worst_tags12.json` |
| 12 tags with upload readings | 0 of 2 | 0 of 2 | wands and display | LOG `up.json` |
| Everything big, afternoon | 0 of 5 | 0 of 5 | wands; the display did not answer. One round arrived with the block taken | LOG `worst_worst.json` |
| Everything big with upload readings | 0 of 2 | 0 of 2 | wands and display | LOG `up.json` |

## Can the app get "done" before the new list is ready?
Read in the code and checked by an off-device test. Not tested on a Dial.

- **No.** The Dial sends its one "ok" for `games.rescan` after the new list and menus are built and the new game is active (`bdial_server.py`, `_rescan`). `test_ok_only_once_the_new_game_can_be_sent` checks this.
- The app matches the answer by its number and waits for it before it shows "Sent!" (`TeacherApp/js/device/jsonGameUpload.js` 75, `bboxLink.js` `send`, at `415e776e`).
- **If the rescan fails,** the app gets an error, not "ok". If no answer comes in 8 seconds, it gives up on this route. Either way it then uses the slower upload route, as before.
- In 48 rescans in today's logs, all before the fix, the answer took 2 seconds or less.
- As before the fix, the Dial's own screen may change a little later, if someone is on its keyboard or a result is showing.

## Not tested yet
- The fix itself on a Dial.
- A real send command for a full class. The 1,700-character rounds used a dummy command and then a short real one.

## What could make the first send fail
The table is Jenn's, numbers 1 to 17. Row 18 is added. "Settings a" = 512-byte chunks, fix 1, 256-character steps, upload code on demand, no new command space, sent to the two wands. Rounds a to d are the 12 rounds that began at 16:36 on Dec 30, 3 of each; their results are in the section above and marked **Result** here.

| # | Hypothesis | Data | Source | Check | Test that could tell |
|---|---|---|---|---|---|
| 1 | Python needs a piece larger than its largest free one, and takes the block | Matched 45 of 45 command rounds | REP 249 | Matches. The rounds had 3, 22 and 27 games, and no send. For sends, the reading just before does not separate the results: 512 to 1,184 in the 5 failed new command space rounds, 1,024 in the one that arrived | Largest free piece before every send (in a to d) |
| 2 | Compiling .py files at startup takes the block | .py 0 of 3; .mpy 3 of 3, then 20 of 20 | MEM 76-83, 171-175; MPY 105-109 | Matches. More .py sends in PRO 8, 117, 210-214 and DET 22; one arrived. The data compares file types; it does not show which step at startup takes the block | Done in December |
| 3 | A rescan takes it, by building a second list | Rescan failed 6 of 8, no rescan 0 of 3. Fix 1 on 7 of 7, off 2 of 10 | ISS 28, 37-44; REP 324-327 | Matches. **Corrected:** 22 games is recorded for the 7 of 7 and 2 of 10 (REP 321), but not for most of the 8 starts. Fix 1 drops the old list and the old menus together | 3 games, with and without fix 1. Not planned |
| 4 | An upload takes it | 22 games: used 6 of 6. 3 games, no changes: used 3 of 3, arrived 3 of 3 | REP 157-162; REP 163, 166, 167 | Matches. **Added:** used 6 of 6 in another set with 22 to 27 games and no send (REP 203-208). 3 games, settings a, normal game: used 1 of 13 before the rescan, the one with the upload code loaded at startup (REP 164, 165, 168, 55-64) **Result:** b used it 3 of 3 in the upload, and it was whole again at the send (REP2 250, 253, 257). | Done: `244b18a2`. **Result:** taken during the upload in 7 of 7 rounds, mostly while reading or unpacking a command (REP3 64). |
| 5 | More games on the Dial leave less room | 22 games: 1 of 6 arrived. 3 games: 6 of 6 | REP 157-162; REP 163-168 | Matches, for a 3,720-byte game. At the start, about 375 bytes less free per game (REP 195). With 3 games and big parts, not all arrived (rows 11 to 13) | Done |
| 6 | 1,024-byte chunks need more room than 512 | 22 games: both used the block. 3 games: 512 passed 3 of 3, but with other changes too | REP 157, 158, 160, 161; REP 163-168 | Matches **Result:** a used it 0 of 3 before the send, b 3 of 3. Both arrived 3 of 3 (REP2 263, 264). | Done for the normal game |
| 7 | A long command takes it | 1,700 characters: used 3 of 3, arrived 3 of 3. With the command space: used 1 of 1 | REP 65-67, 72; LOG `fixed_rounds.log` 944, 2035 | **Corrected:** with the command space it is now used 2 of 2, arrived 1 of 2. The 3 of 3 rounds are settings a plus the long command | Already run with settings a: REP 65-67 |
| 8 | The new command space leaves too little room | Startup largest free piece 2,256 on, 4,688 off. 0 of 4 arrived, but 6 and 9 changed too | LOG `fixed_startup.log`, `fixed_rounds.log` | **Corrected:** final count 1 of 6 arrived. The 256-character steps were off too, and the build had extra test code **Result:** with settings a otherwise, c arrived 1 of 3 against 3 of 3, and 0 of 3 against 3 of 3 with readings on. | Done. Not separated from the extra test code |
| 9 | The stand-in display adds load | In the 4 failed rounds, not in the 10 that arrived | LOG `fixed_rounds.log`; REP 55-64 | **Corrected:** it was in all 6 new command space rounds, including the one that arrived. It also got the game in two rounds without the command space that arrived (REP 136, 139) **Result:** d arrived 3 of 3 with all 3 icons (REP2 266). | Done for the normal game |
| 10 | Something in the send itself takes it | 4 of 4: whole before, gone after | LOG `fixed_rounds.log` 180-1825 | **Corrected:** 5 of 6. In the sixth it was whole after as well. No reading was taken during a send **Result:** in c, between "asked" and "opened" for wand 1, 3 of 3 (REP2 55-60). In a, never before wand 1's first frame except briefly at the start. | Done for the normal game |
| 11 | Many icons break up the memory | 16 icons: round 1 used it at icon 8, arrived. Round 2: no result here | REP 136, 137 | **Added:** round 2 used it at icon 14, 12 refusals, nobody got the game | Already run with settings a plus the display: REP 136, 137 |
| 12 | Many tags do | No result here | REP 138, 139 | **Added:** used 1 of 2, at the Splat file; arrived 1 of 2. All three games on the Dial had 12 tags, and the largest free piece at the start was 2,912 to 3,472 against 5,712 to 6,400 without them (REP 144) | Already run with settings a plus the display: REP 138, 139 |
| 13 | Big files do | Big files only: 2 of 2 passed. Everything big: used 5 of 5, arrived 1 of 5 | REP 134, 135; REP 89-93 | Matches. In "everything big" the block was first used during the wand file, before any icon was sent, and the three games had 12 tags each (REP 82, 95) | Already run with settings a plus the display, which did not answer: REP 134, 135 |
| 14 | Reloading the menu or screen does | Never tested on its own | - | No source found either. The first send also draws a progress ring that has not been drawn since the restart (`station_ui.py` 774, `fleet.py` 126) **Result:** the block was taken by "ring_drawn" in 3 of 6 rounds and by "pushed" in 2, and came back before "asked". The readings don't show whether drawing did it. | In part |
| 15 | Radio, wands or room | Same setup, no rescan: 3 of 3 | REP 324; ISS 28 | Matches. Two separate sets of 3 | Done |
| 16 | Old .py files override the .mpy files | None on the Dial | REP 350 | Matches, for `/flash` | Check at each install |
| 17 | The memory readings do | Control rounds were clean | REP 238, 258, 263, 272, 297, 303, 304 | Matches, 6 of 6 with no command. **Added:** a menu check once used the block by itself, and that set was thrown away (REP 351) The readings inside the send take memory too. R1 (a) used the block in the upload, which a did not do in its 3 rounds without them. | Repeat if the readings change |
| 18 | **Added:** rereading `stats.log` after each finished device takes it | No test. The code reads the whole file at once, up to 200 lines (`stats_log.py` 65-68) | `code_link.py` 287, `stats_log.py` 60 | Read in the code only. It runs after a device finishes, so it can't explain a failure before the first one does **Result:** in every a round the block was taken between "first_get" and "finished", which is where this runs. No reading was taken around it alone. | Not planned |

**Other changes tried**

| Change | Data | Source | Check |
|---|---|---|---|
| Memory cleared before the send | 0 of 3 | MEM 91-107 | **Corrected:** 0 of 3 by the Dial's count, 1 of 3 by the wands' logs |
| Quick retries | 0 of 3 | MEM 115-119 | Matches |
| Commands read in 256-character steps, no other change | long commands failed 1 of 3 | REP 246, 251 | Matches. "Failed" = used the block; no send |
| Upload code loaded at startup | rule met 4 of 5, on demand 5 of 5 | REP 55-64, 70 | Matches |

## What differs between the sets
- **Chunk size, fix 1 and the 256-character steps:** given per row above. They were rarely changed one at a time.
- **Who the game was sent to:** two wands, except the "everything big", "one part big" and new command space rounds, which added the stand-in display, and starts D3 and D6 in ISS (ISS 40, 43).
- **How the uploads were sent:** typed commands, not the app (REP 51, 151). The D and A2 starts in ISS are the exception: they were sent from the app.
- **Test build:** the Dec 30 rounds ran with added readings and switches in the Dial's code. The new command space rounds also checked the block after every chunk.
