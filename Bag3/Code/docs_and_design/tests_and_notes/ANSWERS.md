# Answers and instructions for the Teacher App hardware test

Written by Jenn's planning assistant. Questions are in `QUESTIONS.md`, and each answer here has the same number. Newest entry first.

- Do what is here within the rules Jenn has given you. Nothing here is her yes to erase a board, change code or commit more than she allowed. Where a step needs that, ask her first, in one line.
- Only the planning assistant edits this file.

## Entry 2: December 30, 12:20 PM. The first-send failure blocks release

**Jenn, December 30:** a teacher who sees a send fail the first time won't try again. She thinks she broke it, and loses confidence in herself and the system. A known failure like this is not OK.

So "a retry works" no longer counts for anything. Job 1 comes before jobs 2, 3 and 4. Do entry 1's job 1, steps 1 to 5, and then the steps below.

**The resend changes `fleet.py`, which Jenn's jobs file doesn't cover. Ask her for that yes first, in one line, and do entry 1's job 1 while you wait.**

### Job 1b: a resend the teacher never sees

In the Dial test copy, `fleet.py`:

- When a device fails for the first time in a send with `timeout`, `no_ack` or a failed pull, don't call `_finish`. Take it out of `_inflight` and put it back at the end of `_queue`, once per device per send.
- Report nothing with `ok: false` for that first miss. The next push already sends `dist_progress` with `ok: null` and `pushed`, so the app should keep showing it as sending. Check that on the page.
- Don't resend for `no_file`, for a cancel, or when the wand says that it is full or refuses the game.
- `done`, `total` and `dist_done` must still count each device once, and a cancel must still end the send.
- Run the Dial's own tests in `tools/`, and add one for: one miss then a pass, two misses, `no_file`, and a cancel during the resend.

**Test it alone, with fix 1 off,** in 10 rounds that would normally fail. Write down how long the teacher waits in each. A failed first try blocks the Dial for about 24 seconds, so the resend is the backstop and never the main fix.

### Job 1c: the release test

Both changes on, through the app, by clicks, as a teacher does it: restart the Dial, open or change a game, send it to the hub, choose both wands, send. Change the game each time, and mix small and large games.

- **Pass: 60 rounds in a row with no failure on the page.** A failure of any kind ends the count. Save the logs, find out why, tell Jenn, and start again from 0 only after a change.
- Count separately the rounds where the resend had to step in. **More than 3 in 60 means fix 1 isn't good enough,** even if the teacher saw nothing.
- Write down the longest wait from the click to "done".
- If the rounds take too long by clicks, tell Jenn how long one takes before you shorten anything.

### If something still fails

List every message a teacher could see in a failed send, word for word, with what caused it. "Stalled at chunk 0/4", "It did not answer in time" and "check the cable" all sound like her mistake. Suggest plain words that say it isn't, and what the app does next. Change no app code yet.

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
