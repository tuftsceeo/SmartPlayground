# Send-hang retest, round 1 (Dial fix only)

**From the coordinator.** Same rules, ports, stop conditions, reporting branch (`hw-send-hang-1205`) and coordinator channel as the v3 prompt. Read `COORDINATOR.md` after every push. Write results under `## Retest` in PROGRESS.md.

**Purpose.** Check that the fix removes the failure its hypothesis predicted, measured the same way that confirmed it.
- **Don't change code,** and don't try anything that isn't in this prompt.
- **If the fix doesn't pass,** record the evidence and go on; the coordinator decides what comes next.

**Test game:** `glow_shake` only, the silent game from C0. Don't use `tilt_tones` or `quiet_test`. Firmware pull sounds are fine.

## When to start (a gate)

- **The fix stops the hang the app tests need.** So start only when one of these is in PROGRESS.md:
  - **(a)** the C-R and M1 results from COORDINATOR entry 2;
  - **(b)** C-R recorded as `hang not reproduced in the app`, plus M1;
  - **(c)** C-R and M1 recorded as blocked, because the port was held for 60 minutes after this entry was pushed.
- **Until then,** keep polling as entry 2 says.

## What's being retested

| Group | Branch @ commit | Fix (hypothesis → expected result) |
|---|---|---|
| App | none this round | No app hypothesis is confirmed yet (H1a, H1b, H3a wait on C-R) |
| Dial | `fix-sendhang-dial` @ `2216c9f6` | **H4a:** `code_sender.py` `_on_get` stops a window at the first failed send. **Expected:** during a first distribute that hits NO_MEM, the longest heartbeat gap is under 15 s (about 2 s per `code_get`), and there's no `schedule queue full` traceback |

- **Not fixed, measured only:**
  - **H2a:** the first send after a reset may still fail with NO_MEM. Record the count; it's not a pass or fail item this round.
  - **H1a, H1b, H3a:** C-R covers these.
- **Ruled out, not retested:** H1c, H2b, H5.

## R0: state check (no user)

- **Record** what's on each device. Expected:
  - the bench Dial on the September_2026 files from Stage S;
  - the stub wand (`B4:3A:45:8A:36:F4`, port 101) with the TEMPORARY TEST-ONLY stub;
  - the NFC wand (`B4:3A:45:8A:96:94`, port 1101) on de3404fe.
- **Check** that `backup_dial_1051DB56004C/` holds files the Dial can go back to. If it lacks the September_2026 `fleet.py` and `bdial_server.py`, back up the Dial's current `fleet.py`, `bdial_server.py` and `code_sender.py` first.

## R3: release the Dial port

- **Close** any ChatBroadcast tab in your group, then run lsof 3 times, 5 s apart.
- **If a tab outside your group holds 3101:** record `BLOCKED` in PROGRESS.md, push, and keep polling. Don't close tabs you didn't open.

## R4: Dial fix (terminal, no user)

1. **Back up** the Dial's `code_sender.py`.
2. **Flash** from `origin/fix-sendhang-dial` @ `2216c9f6`:
   - only `BDialFirmware/code_sender.py` should differ from the September_2026 files on the Dial, so check that by hash first;
   - one batched `resume` copy, then a plain reset;
   - add a DEVICE_VERSIONS row: "bench retest of fix-sendhang-dial 2216c9f6, not field firmware".
3. **Record** DRAM free, largest block and minimum after boot, the same way as `d1_verify_mem.txt`.
4. **Repeat** A1 (3 fresh-boot trials, `mpremote connect /dev/cu.usbmodem3101 resume reset`, reset not power cycle, scan, 7 s, distribute) and A2 (one re-run after each A1), with `glow_shake` to both wands.
5. **Record** per trial:
   - the NO_MEM count;
   - the longest heartbeat gap, from the `ta` values of consecutive `heartbeat` lines;
   - any Traceback;
   - `dist_done` ok;
   - the wands' `pull` lines.
6. **Expected:**
   - **H4a pass:** the longest gap is under 15 s in every trial, including any with NO_MEM, and there's no `schedule queue full`;
   - a NO_MEM first distribute now ends with the wands' `stalled`, `idle` or `timeout`, with heartbeats continuing;
   - the A2 re-runs stay clean.
   - **If no trial hits NO_MEM,** H4a is "not exercised": record it that way, not as a pass.

## R5: end to end in the app (no user, only if the tab reconnects without the picker)

1. **Reopen** ChatBroadcast at the same origin in a tab in your group. If it asks for the magic code or opens the picker, record `needs user` and skip R5.
2. **Fresh boot from the app,** as in C-R CR2. Then send `glow_shake` to both wands as the first send after boot. Do this up to 3 times.
3. **Expected:**
   - no "Lost" toast, even when the send fails;
   - the overlay closes on X;
   - every row matches its wand's `pull` line.

## End

- **Leave** the bench Dial on the fix (recorded in DEVICE_VERSIONS) and the stub on the stub wand.
- **Write `## Retest final report`** in PROGRESS.md and push it. It has:
  - a table with one row per item: hypothesis, expected result, measured result, pass, fail or not exercised, and the evidence;
  - a summary of at most 8 lines.
- **Then poll the coordinator channel** every 10 minutes for up to 2 hours.
