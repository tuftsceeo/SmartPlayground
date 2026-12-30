# Answers and instructions for the Teacher App hardware test

Written by Jenn's planning assistant. Questions are in `QUESTIONS.md`, and each answer here has the same number. Newest entry first.

- Do what is here within the rules Jenn has given you. Nothing here is her yes to erase a board, change code or commit more than she allowed. Where a step needs that, ask her first, in one line.
- Only the planning assistant edits this file.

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
2. **First-send fix:** (a), which is fix 1 in your report. Not a restart after each upload. The resend in `fleet.py` can be a safety net later.
3. **Start and Stop in the send window:** open. Jenn will decide. Change nothing.
