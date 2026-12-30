# Dial first send: data points and where each one comes from (Dec 30 2026)

Data only, no verdicts. The lists came from Jenn. Each point was checked against its source, and the differences are marked **Corrected** or **Added**. Rounds a to d, which began at 16:36 on Dec 30, have no results in here yet.

- **Block:** the radio's roughly 25,000-byte memory block.
- **Arrived:** both wands got the game, by the wands' own logs.
- **Pass:** arrived, no radio refusals, and the block not used before the send. The upload rounds use this rule.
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

## What could make the first send fail
The table is Jenn's, numbers 1 to 17. Row 18 is added. "Settings a" = 512-byte chunks, fix 1, 256-character steps, upload code on demand, no new command space, sent to the two wands. Rounds a to d are the 12 rounds that began at 16:36 on Dec 30; none has a result here yet.

| # | Hypothesis | Data | Source | Check | Test that could tell |
|---|---|---|---|---|---|
| 1 | Python needs a piece larger than its largest free one, and takes the block | Matched 45 of 45 command rounds | REP 249 | Matches. The rounds had 3, 22 and 27 games, and no send. For sends, the reading just before does not separate the results: 512 to 1,184 in the 5 failed new command space rounds, 1,024 in the one that arrived | Largest free piece before every send (in a to d) |
| 2 | Compiling .py files at startup takes the block | .py 0 of 3; .mpy 3 of 3, then 20 of 20 | MEM 76-83, 171-175; MPY 105-109 | Matches. More .py sends in PRO 8, 117, 210-214 and DET 22; one arrived. The data compares file types; it does not show which step at startup takes the block | Done in December |
| 3 | A rescan takes it, by building a second list | Rescan failed 6 of 8, no rescan 0 of 3. Fix 1 on 7 of 7, off 2 of 10 | ISS 28, 37-44; REP 324-327 | Matches. **Corrected:** 22 games is recorded for the 7 of 7 and 2 of 10 (REP 321), but not for most of the 8 starts. Fix 1 drops the old list and the old menus together | 3 games, with and without fix 1. Not planned |
| 4 | An upload takes it | 22 games: used 6 of 6. 3 games, no changes: used 3 of 3, arrived 3 of 3 | REP 157-162; REP 163, 166, 167 | Matches. **Added:** used 6 of 6 in another set with 22 to 27 games and no send (REP 203-208). 3 games, settings a, normal game: used 1 of 13 before the rescan, the one with the upload code loaded at startup (REP 164, 165, 168, 55-64) | b, in part |
| 5 | More games on the Dial leave less room | 22 games: 1 of 6 arrived. 3 games: 6 of 6 | REP 157-162; REP 163-168 | Matches, for a 3,720-byte game. At the start, about 375 bytes less free per game (REP 195). With 3 games and big parts, not all arrived (rows 11 to 13) | Done |
| 6 | 1,024-byte chunks need more room than 512 | 22 games: both used the block. 3 games: 512 passed 3 of 3, but with other changes too | REP 157, 158, 160, 161; REP 163-168 | Matches | a against b |
| 7 | A long command takes it | 1,700 characters: used 3 of 3, arrived 3 of 3. With the command space: used 1 of 1 | REP 65-67, 72; LOG `fixed_rounds.log` 944, 2035 | **Corrected:** with the command space it is now used 2 of 2, arrived 1 of 2. The 3 of 3 rounds are settings a plus the long command | Already run with settings a: REP 65-67 |
| 8 | The new command space leaves too little room | Startup largest free piece 2,256 on, 4,688 off. 0 of 4 arrived, but 6 and 9 changed too | LOG `fixed_startup.log`, `fixed_rounds.log` | **Corrected:** final count 1 of 6 arrived. The 256-character steps were off too, and the build had extra test code | a against c. c also carries the extra test code |
| 9 | The stand-in display adds load | In the 4 failed rounds, not in the 10 that arrived | LOG `fixed_rounds.log`; REP 55-64 | **Corrected:** it was in all 6 new command space rounds, including the one that arrived. It also got the game in two rounds without the command space that arrived (REP 136, 139) | a against d |
| 10 | Something in the send itself takes it | 4 of 4: whole before, gone after | LOG `fixed_rounds.log` 180-1825 | **Corrected:** 5 of 6. In the sixth it was whole after as well. No reading was taken during a send | Reading at each step of the send. Not planned |
| 11 | Many icons break up the memory | 16 icons: round 1 used it at icon 8, arrived. Round 2: no result here | REP 136, 137 | **Added:** round 2 used it at icon 14, 12 refusals, nobody got the game | Already run with settings a plus the display: REP 136, 137 |
| 12 | Many tags do | No result here | REP 138, 139 | **Added:** used 1 of 2, at the Splat file; arrived 1 of 2. All three games on the Dial had 12 tags, and the largest free piece at the start was 2,912 to 3,472 against 5,712 to 6,400 without them (REP 144) | Already run with settings a plus the display: REP 138, 139 |
| 13 | Big files do | Big files only: 2 of 2 passed. Everything big: used 5 of 5, arrived 1 of 5 | REP 134, 135; REP 89-93 | Matches. In "everything big" the block was first used during the wand file, before any icon was sent, and the three games had 12 tags each (REP 82, 95) | Already run with settings a plus the display, which did not answer: REP 134, 135 |
| 14 | Reloading the menu or screen does | Never tested on its own | - | No source found either. The first send also draws a progress ring that has not been drawn since the restart (`station_ui.py` 774, `fleet.py` 126) | Not planned |
| 15 | Radio, wands or room | Same setup, no rescan: 3 of 3 | REP 324; ISS 28 | Matches. Two separate sets of 3 | Done |
| 16 | Old .py files override the .mpy files | None on the Dial | REP 350 | Matches, for `/flash` | Check at each install |
| 17 | The memory readings do | Control rounds were clean | REP 238, 258, 263, 272, 297, 303, 304 | Matches, 6 of 6 with no command. **Added:** a menu check once used the block by itself, and that set was thrown away (REP 351) | Repeat if the readings change |
| 18 | **Added:** rereading `stats.log` after each finished device takes it | No test. The code reads the whole file at once, up to 200 lines (`stats_log.py` 65-68) | `code_link.py` 287, `stats_log.py` 60 | Read in the code only. It runs after a device finishes, so it can't explain a failure before the first one does | Not planned |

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
