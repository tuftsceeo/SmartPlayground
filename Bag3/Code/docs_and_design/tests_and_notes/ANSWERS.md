# Answers and instructions for the Teacher App hardware test

Written by Jenn's planning assistant. Questions are in `QUESTIONS.md`, and each answer here has the same number. Newest entry first.

- Do what is here within the rules Jenn has given you. Nothing here is her yes to erase a board, change code or commit more than she allowed. Where a step needs that, ask her first, in one line.
- Only the planning assistant edits this file.

## Entry 4: December 30, 12:30 PM. Tests that show the cause

**When:** after entry 1's job 1, and before the release test in entry 3 (job 1c). Don't interrupt rounds that are running. If job 1 shows that the block doesn't shrink after a rescan, still do these: they are how we find the real cause.

**Rules:** one Dial restart per round, 3 rounds of each test, in mixed order, same two wands. Fix 1 is off. The test-only command goes into `bdial_server.py` in the test copy, which Jenn's yes covers. If it needs another file, ask her first.

**In each round, write down:** heap total and largest free block before the send, refusals, and whether each wand got the game. Read the memory once more after a failed send.

### 1. Is memory the cause?

| | Before the first send | If memory is the cause | If it's something else |
|---|---|---|---|
| T0 | Nothing | Large block, passes | |
| T1 | Rescan | Small block, fails | |
| T2 | Rescan, then wait 60 s | Still fails | Passes: the screen or the timing |
| T3a | No rescan. The test command takes 30,000 bytes in small pieces, keeps the last piece, and lets the rest go | Small block, fails | Passes with a small block |
| T3b | The same, but it lets everything go and then clears memory | Large block again, passes | Fails with a large block |
| T4 | Rescan with 3 games on the Dial, then with 20 or more | Few games pass, many fail | No difference |

- **T3a is the most important one:** it makes the shortage without a rescan. T3b checks your point that Python gives an added area back only when it is completely empty.
- If T3a doesn't shrink the block, try 40,000 bytes once, and write down which size did it.
- For T4, use test games you made. Put the Dial's game list back afterwards.

### 2. Does the check itself change the result?

A reading uses a little memory too. Repeat T0 and T1 with every memory reading and extra log line off, 3 rounds each. Judge them only by refusals and by what the wands got. If they differ from T0 and T1 with readings on, say so first in your report, because it puts the other results in doubt.

### 3. What else uses up the block?

Readings only, no send. After a restart, read the block, do one thing, and read it again. Restart before the next one.

- Open the keyboard, if you can reach it by command. If not, leave it for Jenn's visit 3.
- `games.list`, `stats.get`, `tags.games`
- Delete a test game
- Upload a game without the rescan

List any that leave the largest block below 20,000 bytes. Each of those needs the same care as the rescan.

### Report

One table with every round, then three lines: is memory the cause, does the check matter, and what else uses up the block. Say "not tested" where a test didn't reach its case.

## Entry 3: December 30, 12:20 PM. Replaces entry 2. No hidden resend

**If you started on the resend in `fleet.py` (entry 2, job 1b), stop, and take it out of the test copy.** Jenn has ruled it out: we don't hide errors in the prototype. The wand shows a big red X when a send fails, so an app that still says "sending" looks as if it missed the error.

**The first-send failure still blocks release.** We fix the cause and leave every error visible. Job 1 comes before jobs 2, 3 and 4. Do entry 1's job 1.

### Job 1c: the release test, after job 1

Fix 1 on, through the app, by clicks: restart the Dial, open or change a game, send it to the hub, choose both wands, send. Change the game each time.

- **Pass: 60 rounds in a row with no failure and no `ESP_ERR_ESPNOW_NO_MEM` line in the log.** A refusal ends the count, also when the wand got the game in the end. Save the logs and tell Jenn.
- In every failed round, write down when the wand's log shows the failure, when the app shows "Failed", and the app's exact words. Report the gap. Change no app code yet.

## Entry 1: December 30, 12:15 PM. Changes to jobs 1 and 2

This changes the jobs file Jenn is giving you (`hands-off-jobs-december-30.md`). If you don't have it yet, wait for it. Its limits, and jobs 3 and 4, stay as they are.

Your report `2026-12-30-dial-first-send-after-rescan.md` (`1e960ab8`) makes job 1 shorter.

### Job 1: use your T2 as the round

One round: restart the Dial, `games.rescan` with no upload, read the memory, then send the same held game to both wands.

1. **Check the Dial runs December's fix:** list `/flash` and confirm that no `.py` file sits beside an `.mpy` of the same name. An old `.py` would be loaded instead. If there is one, delete nothing: tell Jenn and stop job 1.
2. **Read the memory after the rescan and before the send:** heap total (`gc.mem_free()` + `gc.mem_alloc()`), and the largest free block from `esp32.idf_heap_info(esp32.HEAP_DATA)`. Don't call `gc.collect()` for the reading.
3. **First, 3 rounds without a rescan and 3 with one, code unchanged.** You expect about 159,000 heap and at least 24,000 largest without, and about 184,000 and 7,680 with. If the readings don't differ, the mechanism is wrong: write that down, and still do step 4.
4. **Then your fix 1, 20 rounds, alternating:** 10 with it and 10 without.
5. **Then 5 rounds with the fix and a real upload of a new game** before the rescan. That is what a teacher does, and the list grows.

- **It works if** all 15 rounds with the fix have no refusal at all, and the largest block stays close to the reading without a rescan. A round that passes with refusals counts as a fail.
- **If the block is better but still small,** write that down and stop there. The next step would be your second idea: update only the uploaded game's entry instead of rebuilding the list.
- If the 10 unchanged rounds mostly pass, the comparison says nothing. Write that down.
- After a rescan with the fix, check the menu, the active game and the pull counts. Do it once from a menu screen and once from another screen, if you can reach one by command.

### Job 2: use your fix 4, not the 4,096-byte buffer

The jobs file suggests one fixed 4,096-byte buffer. Your way is better on a board this short of memory: move `chars` into `self.buf` every 256 characters. Leave `CHUNK_RAW` in the app alone.

- Try to repeat the crash with unchanged code first: one upload and rescan, then lines of 1,040 characters.
- Test this change without fix 1 on the Dial, so that each fix is judged alone. Then do 5 uploads with both.
- The Broadcast Box has the same code. Note it in the report, and change nothing there.

### Report

Add the results to your report on `claude/teacher-app-hardware-results`: one row per round, with heap total, largest block, refusals, and whether each wand got the game.

## Answers to questions 1 to 3

1. **New name plus Save:** a copy is what the code intends, so C4 is a pass. The tooltip is the fault.
2. **First-send fix:** (a), which is fix 1 in your report. Not a restart after each upload. No hidden resend: see entry 3.
3. **Start and Stop in the send window:** open. Jenn will decide. Change nothing.
