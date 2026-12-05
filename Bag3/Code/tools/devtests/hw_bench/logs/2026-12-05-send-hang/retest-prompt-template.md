# Send-hang retest: hardware agent prompt (template; the coordinator fills in the «» fields)

**Coordinator: retest of the send-hang fixes.** Same rules, ports, stop conditions and reporting branch (`hw-send-hang-1205`) as the v3 prompt, and the same coordinator channel. Read `COORDINATOR.md` after every push. Write results under `## Retest` in PROGRESS.md.

**Purpose.** Check that each fix removes the failure its hypothesis predicted, using the same measurement that confirmed it. Don't change code, and don't try anything that isn't in this prompt. If a fix doesn't pass, record the evidence and go on; the coordinator decides what comes next.

## What's being retested

| Group | Branch @ commit | Fixes (hypothesis → expected result) |
|---|---|---|
| App | `fix-sendhang-app` @ «APP_COMMIT» | «APP_ROWS» |
| Dial | `fix-sendhang-dial` @ «DIAL_COMMIT» | «DIAL_ROWS» |

Hypotheses that were inconclusive or ruled out aren't retested: «OPEN_LIST».

## R0: state check (no user)

- Record what's on each device now. Expected:
  - the bench Dial on the September_2026 files from Stage S;
  - the stub wand with the TEMPORARY TEST-ONLY stub;
  - the NFC wand on de3404fe.
- Check that `backup_dial_<mac>/` holds the September_2026 Dial files, so the Dial can go back to them.

## R1: app from the fix branch (the user is needed for about 5 minutes)

1. **Serve the app:**
   - `git worktree add ~/sendhang-app-wt origin/fix-sendhang-app` (detached);
   - serve `Bag3/Code/ChatBroadcast/` with `python3 -m http.server 8000` in that worktree;
   - if your permission check refuses the server, ask the user to start it.
2. **Ask the user to:**
   1. open `http://localhost:8000/` in a Chrome tab you can control;
   2. enter the magic code;
   3. turn on dev mode;
   4. open DevTools with Preserve log on and the level set to Verbose;
   5. connect the Dial (port 3101) in Chrome's dialog.
3. **Control reload:** reload once with no send and record whether the app reconnects by itself (H1c).
4. **If the user doesn't answer within 15 minutes,** run R3 and R4 first, then come back to R1 and R2. Before R2, restore the Dial to the September_2026 files from the backup, so the hang can still happen.

## R2: app retests (on the September_2026 Dial, so the hang can still happen)

- **Repeat** C0 (reuse the same silent game), C1, C2–C4, C3, C5 and C6 exactly as in v3, with the same snapshots and console lines.
- **Expected with the fixes:**
  - **H3a:** X after the "Lost" toast closes the overlay, with no red error. Esc and clicking outside also close it.
  - **H1a:** after the link drops, heartbeats either bring the link back to live by themselves, or Connect works with no InvalidStateError and no picker.
  - **H1b:** every `disconnect() requested` is followed by its `disconnected (session totals …)` line.
  - **H1c:** a reload reconnects by itself, with and without a hang.
  - **H5 (app side):** no row turns green unless that wand's log shows a successful pull of this game.
- **If no hang happens in 3 sends,** record "hang not reproduced"; the hang-path checks are then "not tested on hardware".

## R3: release the Dial port

- Close the tab, then run lsof three times, 5 s apart.
- **Expected with the H1b fix:** the port is freed. If Chrome still holds it, record it, skip R4, and go to R5.

## R4: Dial fixes (terminal, no user)

1. **Back up** the Dial's current files.
2. **Flash** from `origin/fix-sendhang-dial` @ «DIAL_COMMIT»:
   - only `BDialFirmware/` files whose hash differs;
   - one batched `resume` copy, then a plain reset;
   - add a DEVICE_VERSIONS row marked "bench retest of fix-sendhang-dial, not field firmware".
3. **Record** DRAM free, largest block and minimum after boot.
4. **Repeat A1 (3 trials), A2 and A3** exactly as in v3, with the same game.
5. **Expected with the fixes:**
   - **H2a:** the first distribute after a fresh boot succeeds 3 of 3 times, with no `nohost` from NO_MEM (any NO_MEM line now shows the retry working);
   - **H4a:** the longest heartbeat gap during distribute is under 15 s;
   - **H2b:** A1 and A3 give the same result.

## R5: end to end (no user, if the tab can reconnect without the picker)

1. **Reopen** `http://localhost:8000/` in a controllable tab. Chrome has already granted the port to that origin, so the app should reconnect by itself. If it shows the picker, record "needs user" and stop R5.
2. **Send** the silent game to both wands 3 times.
3. **Expected:**
   - no "Lost" toast;
   - every row matches its wand's `pull` line;
   - the overlay closes on X every time.

## End

- **Leave the bench Dial on the fix firmware,** recorded in DEVICE_VERSIONS. Leave the stub on the stub wand.
- **Write `## Retest final report` and push it.** It has:
  - a table with one row per fix: hypothesis, expected result, measured result, pass, fail or not tested, and the evidence;
  - a summary of at most 8 lines.
- **Then poll the coordinator channel** every 10 minutes for up to 2 hours for further entries.
