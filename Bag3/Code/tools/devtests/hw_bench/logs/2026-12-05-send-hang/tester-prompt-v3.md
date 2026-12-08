**Coordinator: new test sequence (2026-12-05, v3). This replaces the order in every earlier message.** P0 is done. Keep everything from your original prompt that this doesn't change:
- the device and port table;
- the P1 stub spec, marked TEMPORARY TEST-ONLY;
- the mpremote rules;
- the stop conditions;
- "the log shows" / "you reported".

**Purpose.** Each test confirms or rules out a named hypothesis about one of the issues, so each issue gets the right minimal fix. You don't fix anything, and you don't try changes to see whether a symptom goes away. If a result fits no hypothesis, record it exactly; don't invent a new test.

**The user is present only for Stage S.** After that, run to the end with no questions and no waiting on approval. The user is away for about two hours.

## Hypotheses (quote their IDs in every result)

| ID | Issue | Hypothesis | Confirmed if | Ruled out if |
|---|---|---|---|---|
| H1a | 1 reload/port | The app still holds the open port while the link is idle or lost. Connect gets the same port, `open()` throws InvalidStateError, and the app shows "Couldn't find a Teacher hub" while heartbeats keep arriving | console `device.connect() rejected: InvalidStateError` or `port already open from an earlier session`, and heartbeats arrive while Connect is visible | Connect after a hang gives another error, or heartbeats stop when the link drops |
| H1b | 1 reload/port | Half-close: `disconnect()` → `port.close()` hangs on a pending write (`fleet.cancel`) to a Dial that isn't reading, so the port stays busy even after a reload | `disconnect() requested` with no matching `disconnected (session totals`; the reload still can't open the port, and closing the tab frees it | every `disconnect() requested` has its `disconnected (…)` line |
| H1c | 1 reload/port | Reload recovery fails even with no send or hang | the S3 control reload doesn't reconnect | the S3 control reload reconnects |
| H2a | 2 first send | The Dial's first code send after boot fails `ESP_ERR_ESPNOW_NO_MEM` (DRAM fragmentation), so the wand gets no answer (`nohost`) | NO_MEM lines on the first distribute after a fresh boot; the immediate re-run is clean | no NO_MEM on a first send that fails, or the first send works 3 of 3 times |
| H2b | 2 first send | The scan just before the send keeps the Dial busy, so the first push loses | A1 (scan then send) fails but A3 (idle, no scan) succeeds | A3 fails the same way |
| H3a | 3 overlay exits | After the 15 s watchdog the app drops the JSON link; X's `close()` sends `fleet.cancel`, which throws "not connected" before the overlay hides | X after the "Lost" toast throws that error and the overlay stays; X with no hang closes it (C1) | X after the toast closes the overlay, or the error is different |
| H4a | 3 (cause of hang) | Distribute blocks the Dial's main loop (NO_MEM handling, about 2 s per try) for more than 15 s, so heartbeats stop and the watchdog fires | the Dial's heartbeat gap during distribute is over 15 s (Part A, from a terminal) | gaps stay under 15 s in Part A while the app still shows "Lost" (then the app's read loop is the suspect, H4b) |
| H5 | false "done" | A row turns green from any pull by that MAC, whatever the game | a row is green while that wand's log shows no successful pull of this game | every green row matches a successful pull in that wand's log |

Issue 4 (multi-page app) has no hardware test.

## Stage S: setup with the user (about 10 minutes, the user is present)

1. **Dial update, direct serial, before Chrome opens the port** (the user waits):
   - lsof port 3101;
   - back up the Dial's `fleet.py` and `bdial_server.py` to `backup_dial_<mac>/`, and check free flash space;
   - from `origin/September_2026` `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/`, one batched `resume` copy to `/flash` of `fleet.py` (sha c343ce77…), `bdial_server.py` (05379f21…), `builtin_games.py` (ac631536…) and `tag_cmds.py` (52d0af05…), then a plain reset;
   - check: clean boot, heartbeats arriving, `identify` answers;
   - record main DRAM free, largest block and minimum after boot, against the demo Dial's 2228 B;
   - add a DEVICE_VERSIONS row.
   - **Why:** the bench Dial ran older, smaller code, which probably leaves more memory free and could hide H2a and H4a.
   - **If the update fails,** restore the backup, reset, note "old Dial firmware" on every result, and go on.
2. **Release the Dial port:** confirm nothing of yours holds port 3101 (lsof).
3. **Give the user these steps and wait for "done":**
   1. Open ChatBroadcast (the demo URL) in a Chrome tab you can control with Claude in Chrome.
   2. Enter the magic code.
   3. Turn on dev mode.
   4. Open DevTools → Console, turn on Preserve log, and set the level to Verbose.
   5. Press Connect, pick the Dial (port 3101) in Chrome's dialog, and wait for the link badge to show live.
4. **S3 control reload (H1c), while the user is still here:**
   - take a snapshot (see below);
   - reload the tab;
   - record whether the app reconnects to the Dial by itself, with any `device.connect() rejected` line.
   - **If it doesn't reconnect,** H1c is confirmed. Ask the user to press Connect and pick the Dial once more.
5. **Tell the user they can go.** From here on, run without them.

## Snapshot (whenever a step asks for one)

Using Claude in Chrome:
- **Connect button and badge:** is the Connect button visible, and what does the link badge say?
- **Heartbeats:** count the new `heartbeat` lines in the dev-mode serial view over 10 s (one every 5 s is normal).
- **Port lines:** quote the newest port open, close and read-loop lines.
- **Console lines:** quote these with times:
  - `watchdog silence`
  - `disconnect() requested`
  - `disconnected (session totals`
  - `port already open from an earlier session`
  - `device.connect() rejected:` (with the error name)
  - `link state`
  - any red error
- **Log copy:** "Copy log" into `<step>-serial.txt`. Do this before any reload; a reload clears it.
- **Screenshot:** save it as `<step>.png`.
- **Pairs:** a `disconnect() requested` with no matching `disconnected (…)` is H1b evidence; say so.

**All through Stage C,** capture both wand serial logs (mpremote `resume`, read-only) with host times, so every pull's result (`pull` line: `result`, `why`) can be matched to the app's rows (H5).

## Stage P: P1 stub (wand port only; Chrome keeps the Dial)

Run P1 exactly as in your original prompt, on the stub wand only, marked TEMPORARY TEST-ONLY.
- **Pass check:** the boot log shows the stub line, and the stub wand appears in the app's wand scan, instead of the `fleet.scan` from a terminal.

## Stage C: Chrome, with the Dial connected by the user

**C0 — silent game.**
- In ChatBroadcast, ask the chat for a wand game with no sound at all (lights only) and a short name, 16 letters or fewer.
- Before sending, read its code in the app. It must not call `buz`, `beep`, `play_note`, `melody`, `signals`, `sound(`, `note(`, `.play(`, `tone`, `Speaker` or `PWM`. If it does, ask the chat to remove the sound once. If it still has sound, use any Dial game whose code you can read in the app and that passes the same check.
- Write it to the Dial through the app. Record the slug; Part A reuses it.
- Pull sounds from the wand firmware are fine. If the launched game makes sound, end that test and record it.

**C1 — X with no hang (control for H3a).**
- Open the send overlay for the game and cancel at once, or let it finish.
- Click X, and record whether the overlay closes.

**C2 — first app send since the Dial's boot (H2a, H4a, H5).**
- Send the game to both wands. Start a timer at Send.
- Record, in seconds from Send:
  - each row's status;
  - each wand's `pull` line;
  - any toast, especially "Lost the Dial — check the cable.";
  - when the overlay stops changing.
- Take a snapshot when the overlay stops, and another if the "Lost" toast appears.

**C3 — exits, if the "Lost" toast appeared (H3a).**
- After the toast, in this order:
  1. click X;
  2. press Esc;
  3. click outside the overlay.
- Record whether each one closes the overlay, and quote the console error each one gives.
- Then copy the log and save the console (right-click → Save as) to `C3-console.log`.

**C4 — if there was no hang:**
- send again at once and record it as in C2;
- repeat up to 3 sends in all, stopping at the first hang (then do C3).
- If none hangs, record "no hang in 3 app sends" and skip C3.

**C5 — after the link drops (H1a, H1b).**
- Take a snapshot.
- Press the in-page Connect and record what happens.
- If Chrome's port dialog opens, you can't use it: press Esc, record "picker opened", and go on.

**C6 — reload recovery after a hang (H1a, H1b).**
1. **Reload:** take a snapshot, reload, and record whether the app reconnects by itself, with the error name.
2. **Hard reload:** if the app didn't reconnect, do a hard reload (Cmd-Shift-R) and record the same.
3. **Device log:** open `chrome://device-log` if Claude in Chrome can, filter for Serial/USB, and save the last 15 minutes to `C6-device-log.txt`. Otherwise mark it "not run".

**C7 — release the Dial for Stage A.**
1. Close the ChatBroadcast tab.
2. Run lsof on port 3101 three times, 5 s apart.
3. **If Chrome still holds the port after the tab closes,** that is H1b evidence. Record it, skip Stage A, and go to End. Don't quit Chrome and don't ask the user.

## Stage A: terminal, no browser (after C7 frees the port)

Use `drive_hb.py`, from your original prompt, so heartbeats are logged with host times. Use the C0 slug.
- **Fresh Dial boot:** `mpremote connect /dev/cu.usbmodem3101 resume reset`, recorded as "reset, not power cycle".
- **Every test records:**
  - NO_MEM / `code_link send failed` lines, with count and times;
  - the longest heartbeat gap and when it started;
  - `dist_progress` and `dist_done`;
  - each wand's `pull` line.

**A1 (H2a, H4a):** 3 trials of: fresh boot → `fleet.scan` → `sleep 4` → `fleet.distribute` to both MACs → `sleep 90`.

**A2 (H2a):** straight after each A1 trial, run the same distribute again with no reboot.

**A3 (H2b):** fresh boot, 60 s idle, then distribute with no scan first. One trial.

**A4 (H1b, Dial side):**
1. Fresh boot, start a distribute, and kill drive_hb.py after 2 s.
2. Capture the wand logs for 60 s.
3. Run drive_hb.py with only `identify`, then `sleep 10`.
4. Record whether the Dial answers and whether the wands got the game with no host reading.

## Reporting (git push; session messaging doesn't connect)

- **Worktree:** `git fetch origin`, then `git worktree add ~/hw-send-hang-wt -b hw-send-hang-1205 origin/September_2026`. Don't change the user's checkout.
- **Logs:** move the `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/` folder into the worktree and keep all logs there.
- **After each stage** (S, P, C, A, End):
  - commit only that logs folder plus your DEVICE_VERSIONS rows;
  - `git push -u origin hw-send-hang-1205`, retrying up to 4 times on network errors;
  - then read the coordinator channel (below) and go on at once.
- **Coordinator channel (git, two-way):** after every push, run `git fetch origin Chat_to_Tap_Doggle` and read `git show origin/Chat_to_Tap_Doggle:Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/COORDINATOR.md`.
  - Follow the newest entry, within this prompt's scope. If it hasn't changed, carry on; never wait for it.
  - Write `Read coordinator entry N` in PROGRESS.md, so the coordinator knows you saw it.
- **Never commit:**
  - `~/nfcstub-TEMP/`;
  - `nfc_stub_TEMP.py`;
  - the stubbed `main.py`;
  - `drive_hb.py`;
  - the magic code, or anything that shows it.
- **PROGRESS.md:** for every test, give the hypothesis IDs and the verdict (confirmed, ruled out, or inconclusive), with the evidence: file and line, or "you reported".

## End (no questions)

- **Leave the stub on the stub wand and the bench Dial on the updated files,** both recorded in DEVICE_VERSIONS.
- **Retest is coming.** After you push the final report, poll the coordinator channel every 10 min for up to 3 h. When an entry says `RETEST READY`, read the retest prompt it names (on `origin/Chat_to_Tap_Doggle`) and run it under the same rules and the same reporting branch. Leave every device as it is until then.
- **Final report:** write `## Final report` in PROGRESS.md and push it. It has:
  - **Hypothesis table:** one row per hypothesis ID, with the verdict and the strongest single piece of evidence;
  - **Summary,** at most 10 lines:
    - NO_MEM count on first sends (n of 3) and on re-runs;
    - the longest heartbeat gap;
    - whether the "Lost" toast appeared in the app, and when;
    - which exits worked;
    - whether heartbeats arrived while Connect showed;
    - whether a reload reconnected, with and without a hang;
    - any green row that had no matching pull;
    - anything not run, and why.
