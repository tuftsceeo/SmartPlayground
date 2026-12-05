# 2026-12-05 send-hang bench: progress (v3)

Tester: local hardware agent. Times are UTC. Logs are in this folder. "The log shows" = what I read; "you reported" = what the user saw.

Read coordinator entry 1 (13:2x, "no change, run v3").
**M1 paused (14:11:06 UTC) at the coordinator's request, to run C-R while the user is here.** Runner: `m1.sh` (local), glow_shake, the d1_verify_mem method. Files: `M1_mem.txt`, `M1b.jsonl`, `trials.txt`.
- **(a) done:** fresh boot 14:08:43, no distribute, read 14:09:04. GC free 63648; IDF heap 4 (the 240264 region): free 1992, largest 1536, minfree 216. The other regions: 7716/7680, 4/0, 284/272.
- **(b) done:** fresh boot 14:09:05, A1 sequence (scan, 7 s, distribute). The first distribute failed: 21 NO_MEM, `pull` 96:94 "stalled at chunk 0/8", both `dist_progress` "timeout", `dist_done ok 0`. Longest heartbeat gap 14.8 s; no Traceback. Read 14:10:58: GC free 60352; region 4 free 3796, largest 1792, **minfree 76**. Other regions unchanged.
- **(c) to do:** the runner reset the Dial at 14:10:58 (M1c first heartbeat 14:11:09), then I stopped it before the distribute. No reading taken. CR2's hard reboot gives a fresh boot anyway. Redo (c) from a fresh reset after C-R.

**C-R: done 14:21 UTC (see `## C-R`).** Earlier, 14:08 UTC: 3101 came free at 14:07:30 UTC (lsof empty; the tab outside my group was closed). CR1: a new tab in my group at http://localhost:8000/Bag3/Code/ChatBroadcast/ showed the "Welcome! Enter the magic code" unlock, so the unlock did not carry over. The user must enter the code. I closed my tab and am running M1 in the terminal meanwhile. C-R stays pending until the user unlocks a tab in my group.

Read coordinator entry 3 (pushed 13:39:15 UTC): RETEST READY for `fix-sendhang-dial` @ 2216c9f6 (H4a), gated on entry 2. With 3101 held, gate (c) opens at 14:39:15 UTC. R0 pre-check (local, 13:40): `backup_dial_1051DB56004C/` holds the pre-Stage-S `fleet.py` (bf427359…) and `bdial_server.py` (7f654c55…), not the September_2026 ones (c343ce77…, 05379f21…). R0 must back up the Dial's current `fleet.py`, `bdial_server.py` and `code_sender.py` before R4.
Read coordinator entry 2 (13:50 UTC entry, read 13:38 UTC by my clock): C-R, then M1.

**BLOCKED: 3101 held by a Chrome tab outside my group; needs the user to close it.** lsof 13:38:11 UTC: `Google 22951` (Google Chrome) holds /dev/cu.usbmodem3101. My Claude-in-Chrome tab group is empty. C-R and M1 not started. I re-check lsof on each 10-minute coordinator poll. I won't close tabs or kill Chrome.

## Status (13:30): S, P, C done. Stage A v3 blocked (another Chrome tab holds port 3101). End written. Polling the coordinator channel for RETEST READY.

**Devices:**
- Dial 10:51:DB:56:00:4C on September_2026 (4 files, D1), last boot 12:27:29 (A3 reset); state after the 13:22:06 reset is unverified (port held by Chrome).
- NFC wand B4:3A:45:8A:96:94 (port 1101).
- Stub wand B4:3A:45:8A:36:F4 (port 101), TEMPORARY TEST-ONLY no-NFC stub, left on.

## Per-test results

| Test | Hypotheses | Verdict | Evidence |
|---|---|---|---|
| S1 Dial update | (setup) | PASS | `d1_*`, DEVICE_VERSIONS row; DRAM 1992/1536/216 vs demo 2228 |
| S3 connect | (setup) | PASS | you reported "signed in and connected"; `S3_S4.txt`: identity 004c, link waiting → live |
| S4 control reload, no send | H1c | **ruled out** | `S3_S4.txt`: "reopenLastPort: reopened without prompting", link live +339 ms, unlock kept |
| P app scan | (setup) | PASS | `P_app_scan.txt`: app Devices scan lists W-8A9694 and W-8A36F4 (stub) |
| C0 silent game | (setup) | PASS | `C0_glow_shake_from_chat.py`, slug `glow_shake` 1797 B; only `buz` is the play() parameter |
| C1 X with no hang | H3a (control) | PASS (X closes) | `C_stage.txt`: hideOverlay 13:17:45, no error |
| C2 app send to both wands | H2a, H4a, H5 | no hang | `C_stage.txt`: dist_done ok 2 at +5 s; wand logs pull True both. **Not a first send since boot:** Dial booted 12:27:29, first distribute was A3 (12:28:39, failed NO_MEM); C2 was the 2nd |
| C3 exits after "Lost" | H3a | not run | no "Lost" toast ever appeared |
| C4 sends 2, 3 | H4a, H5 | no hang in 3 app sends | `C_stage.txt`: both ok 2, rows Ready +5–6 s, 6/6 pulls True in wand logs |
| C5 Connect after drop | H1a, H1b | not run | link never dropped |
| C6 reload after hang | H1a, H1b | not run | no hang; device-log not captured |
| C7 close tab, lsof ×3 | H1b | port freed | `C_stage.txt`: lsof empty 13:21:29/34/40 |
| Stage A v3 (glow_shake) | H2a, H2b, H4a, H1b | **not run (blocked)** | `trials.txt` 13:22–13:23: after the GA1_t1 Dial reset (13:22:06) Chrome reopened 3101 within ~4 s; drive_hb/mpremote could not open it. Probe page: 1 granted port, open() → NetworkError. Earlier Part A below is used instead |
| Earlier Part A A1 ×3 (after D1) | H2a, H4a | see below | A1_t1 (tilt_tones) fail 16 NO_MEM; A1_t2 (quiet_test) fail 15 NO_MEM; A1_t3 pass |
| Earlier Part A A2 ×3 | H2a | re-runs clean 3/3 | 0 NO_MEM, ok=2 in 5–6 s |
| Earlier Part A A3 | H2b | fail like A1 | 15 NO_MEM, plus Traceback `RuntimeError: schedule queue full` (m5ui/port.py:41 timer_cb) at 12:29:14.3, Dial kept running |
| A4 | H1b (Dial side) | not run | first stopped on the A3 Traceback, then blocked by the port |

**Finding that fits no hypothesis exactly (issue 1):** closing the ChatBroadcast tab released 3101, but after the Dial reset re-enumerated the port, a Chrome page outside my tab group reopened it within ~4 s (Google pid 22951). A second open ChatBroadcast tab, probably the user's own, silently takes the Dial when it reappears. This blocked Stage A.

Stage A deviations (earlier runs): sleep 7 between scan and distribute, not 4 (4 gave `{"code":"busy"}`, `A1_t1_busy.jsonl`); slugs tilt_tones / quiet_test, not glow_shake.

## M1 (H2a memory, terminal) — done 14:25 UTC

**Method:** `d1_verify_mem` (mpremote resume exec, read after the named step); glow_shake; `mpremote resume reset` (reset, not power cycle).
**Files:** `M1_mem.txt`, `M1b.jsonl`, `M1c2.jsonl`, `M1c2_rerun.jsonl`, `trials.txt`. The (c) boot was redone as `M1c2`, because the first (c) boot was paused before its distribute.

| Reading | IDF region 4 (240264 B): free / largest / minfree | GC free | First distribute | Re-run |
|---|---|---|---|---|
| (a) after boot, no distribute (14:09:04) | 1992 / 1536 / 216 | 63648 | — | — |
| (b) after a failed first distribute (14:10:58) | 3796 / 1792 / **76** | 60352 | **21 NO_MEM**, `dist_done ok 0`, gap 14.8 s | — |
| (c) after a failed first distribute + clean re-run (14:25:01) | 3796 / 1792 / **76** | 59664 | **21 NO_MEM**, `dist_done ok 0`, gap 15.0 s | 0 NO_MEM, `dist_done ok 2`, gap 5.1 s |

- The other three IDF regions are identical in all readings: 7716/7680, 4/0, 284/272.
- **H2a, by first distributes after a reset:**
  - M1 2 of 2;
  - C-R 1 of 1 (in the app);
  - earlier A1/A3 3 of 4.
- **Every re-run was clean.**
- **What the readings show (no interpretation beyond this):**
  - The minimum free drops from 216 to 76 during the first distribute.
  - After that first distribute, region 4 has *more* free (3796 vs 1992) and a larger largest block (1792 vs 1536) than after boot.
  - (b) and (c) are identical, so the clean re-run leaves no further trace.

## C-R (14:13-14:21 UTC) — hang reproduced in the app on boot 1

Detail: `CR_stage.txt`; screenshots `CR3_b1_stuck.jpg`, `CR4_C3_after.jpg`, `CR4_C5_connect.jpg`; wand log `stageC_wand_1101.txt`.
**Deviations:**
- Extension mouse/key input to the tab timed out, so the clicks are DOM clicks from javascript_tool.
- The reboot went through the app's own BboxLink instance, reached by a capture-only wrap of `BboxLink.prototype._emit` (no source edit).
- The send used the Dial's Games list → Distribute (glow_shake was already on the Dial from C0).
- **Only W-8A9694 (96:94) was selected:** my second checkbox click was lost to a re-render.

**What happened (the log shows):**
- **Hard reset:** `bye {"reboot":"hard"}` at 14:17:13; my tab got the port back (identity at 14:17:19). First heartbeat at 14:17:24.060, `up` 9489.
- **First distribute since boot:** Send to wands at 14:17:45.0, 21 s after the first heartbeat.
- **Dial:** `code_link send failed … NO_MEM` repeated (at least 5 lines in the 80-line pane).
- **Wand 96:94:** "stalled at chunk 0/8" at 14:17:51, gets=12, frames=0; the wand's heartbeats continued.
- **App heartbeats:** the last at 14:17:44.111. The app closed the port at 14:18:00 (`disconnect() requested` → `disconnected (session totals: tx 207B, rx 25661B)`). Gap of at least 15.9 s.
- **"Lost the Device — check the cable." toast:** fired with that drop. The log shows its DOM element; I didn't catch it on screen.
- **Overlay stuck:** "Sending to wands… / W-8A9694 Getting it".

| ID | Verdict | Evidence |
|---|---|---|
| H1a | **ruled out for this hang** | After the drop lsof was empty (14:18:28, 14:19:35). Connect opened the app's dialog; its Teacher hub button logged `requestPort()` then "Couldn't find a Broadcast Device". No InvalidStateError, no heartbeats. (The real picker path wasn't exercised: a synthetic click has no gesture.) |
| H1b | **ruled out** | `disconnect() requested` has its matching `disconnected (session totals`. The port was free right after. Reload and hard reload both reopened 3101 with no picker and no unlock prompt. C7 lsof ×3 empty |
| H3a | **confirmed** | After the watchdog, X → `Uncaught Error: not connected — call connect() first`, and the overlay stays. Esc and a click on the backdrop don't close it either |
| H4a | consistent | Heartbeat gap of at least 15.9 s during NO_MEM; the drop came about 16 s after the last heartbeat (15 s watchdog) |
| H2a | consistent | The first distribute after a hard reboot failed with NO_MEM again |

- **Recovery that works today:** reload the page. The unlock survives a reload and the port reopens without the picker; the Dial recovers on its own (`up` 169 s, no reset).
- **Not done:** `chrome://device-log` (the extension can't open chrome:// pages; needs the user). The stub wand 36:F4 wasn't in the send.
- **H1a caveat:** the Connect evidence came from a synthetic click (no user gesture), so the real picker path is untested. The "Lost" toast time is only bounded (shown before 14:18:38), not measured.

## Final report

| ID | Verdict | Strongest evidence |
|---|---|---|
| H1a | inconclusive | link never dropped in the app; no Connect-after-drop test |
| H1b | inconclusive | no hang; every C7 lsof empty after the tab closed (agrees with "closing the tab frees it") |
| H1c | ruled out | S4 reload reconnected without a prompt in 339 ms (`S3_S4.txt`) |
| H2a | confirmed (by its criterion) | A1 t1/t2 and A3 first sends: 15–16 `ESP_ERR_ESPNOW_NO_MEM` each, dist_done ok=0; A1 t3 passed; every immediate re-run (A2 ×3, C2–C4) clean, 0 NO_MEM |
| H2b | ruled out | A3 (idle 60 s, no scan) failed the same way, 15 NO_MEM (`A3.jsonl`) |
| H3a | inconclusive | only the control ran: C1 X closed with no hang; "Lost" toast never appeared |
| H4a | weak/partial | longest Dial heartbeat gap 18.4 s in A1 t1 (8 KB tilt_tones, from 12:16:39.7); with quiet_test 10.8 s and ≥13.4 s (A3, lower bound) |
| H5 | ruled out by its criterion | 6/6 Ready rows matched a pull True of glow_shake in that wand's log; no failed pull occurred in the app, so the failing case was not exercised |

**Summary:**
- NO_MEM on first sends after a fresh Dial reset: A1 2 of 3 (t1 16, t2 15 lines), plus A3 (15): 3 of 4 first sends failed. Re-runs: 0 NO_MEM in 6 (A2 ×3, C2, C4 ×2).
- Longest heartbeat gap: 18.4 s (A1 t1, tilt_tones); quiet_test gaps 10.8 s and ≥13.4 s.
- The "Lost" toast never appeared in the app (3 app sends, all clean, all re-runs after the failed A3 send).
- Exits: only X with no hang tested; it closed. Esc and click-outside after "Lost" not run.
- Heartbeats while Connect showed: not observed (link never dropped).
- Reload reconnected with no hang (S4, 339 ms); with a hang: not run.
- No green row without a matching pull.
- Not run: C3, C5, C6, C6 device-log, Stage A v3 with glow_shake, A4. Cause: no hang in the app, and Chrome (another tab) re-took 3101 after the 13:22:06 Dial reset.
- New: a second ChatBroadcast tab silently reopens the Dial's port on re-enumeration (issue 1), and the A3 Traceback `schedule queue full` during a NO_MEM distribute.

## For coordinator (detail, oldest first)

**Contact:** 12:03 — couldn't reach the coordinator. `send_message` isn't available in this session, `session_014nmW9kwgyGouF7rfbCkBXr` returns "not found", and `smartplayground-f5` isn't in ListAgents. The user relayed "continue on the no-reply fallback, stop rules stand" at about 12:06.

### P0 (12:03–12:07): STOP
- **Wand on usbmodem101:** B4:3A:45:8A:36:F4 is the **stub wand**.
  - `p0_boot_101.txt` shows `[FAIL] NFC:` / `OSError: [Errno 19] ENODEV` (pn532 `_write_command`) at 12:04:00.3.
  - It then shows the MicroPython REPL prompt. No self-reset within 9.6 s (only the one `rst:`, from my reset).
- **Wand on usbmodem1101:** B4:3A:45:8A:96:94 is the **NFC wand**.
  - `p0_boot_1101.txt` shows `PN532 firmware 1.6 (IC 0x32) -- NFC ready` at 12:03:57.2, then identity (21 games).
- **Wand firmware:** both wands' `/wand_main.mpy` sha256 = `2593fece…ca30` = de3404fe `flash_bundle/wand_main.mpy` (`p0_hash_101.txt`, `p0_hash_1101.txt`). PASS.
- **Dial (usbmodem3101):** hashes are in `p0_hash_3101.txt`, the comparison in `p0_dial_compare.txt`.
  - The reference is de3404fe, the demo Dial's DEVICE_VERSIONS row.
  - At 12:05 Chrome held the port. The user said to disconnect it from Chrome; I did, and the port was free at 12:05:37.
  - **Send path — 2 DIFF (stop):**
    - `bdial_server.py`: the device has `7f654c55…`, which equals 117aa431 (2026-12-02). de3404fe is `04df98b4…`: 41 lines added and 1 removed since, across 4 commits.
    - `fleet.py`: the device has `bf427359…`, which equals 72e5752d (2026-12-02). de3404fe is `c343ce77…`: 24 added and 2 removed.
    - The 4 commits from 117aa431 to de3404fe: 85acd28b (get_unique_id for game src; fleet.stop), c51ec601 (wand built-in games with their cards), cfa2e824 (refuse slugs over 16 letters), 7c8cce8a (tags.games/tags.write/tags.cancel; fleet.set passes validated gm).
    - `boot.py`, `main.py`, `code_sender.py`, `code_link.py` and `json_link.py` MATCH.
  - **Other files (expected, listed only):**
    - DIFF: `game_upload.py` (= ed11e361), `station.py` (= 01db1beb), `games/index.json`.
    - MISSING: `builtin_games.py`, `tag_cmds.py`, goalrace game files.
    - The NFC files (nfc_detect, nt3h2111, tag_emulator, pn532) MATCH.
    - EXTRA: UIFlow files and test games (longslugsizetestgam1–6, match_or_die, playersmin, quiet_test, splatping).
  - **Dial MAC:** not recorded. The reset capture at 12:06:03 lost the port at 12:06:05 when the Dial re-enumerated (`p0_boot_3101.txt`). Chrome then re-opened the port by itself (`p0_boot_3101_b.txt`: "Resource busy").
- **Not done:** P1 (stub flash), A1–A4. The brief says wait after a P0 stop.

### D1 — bench Dial update (12:09–12:10): PASS
- **Dial:** 10:51:DB:56:00:4C, host_id 004c, nfc_kind click. Flash had 147456 B free before the copy.
- **Backup:** `fleet.py` and `bdial_server.py` (`backup_dial_1051DB56004C/`; the sha256 values match the device).
- **Copy:** at 12:09:16 a plain reset, then one batched `resume` copy (12:09:20–27, rc=0) of `fleet.py` c343ce77, `bdial_server.py` 05379f21, `builtin_games.py` ac631536 and `tag_cmds.py` 52d0af05, all from origin/September_2026. Device hashes match (`d1_verify_mem.txt`).
- **Boot:** `d1_boot.txt` shows identity, 11 games, mode WRITE, heartbeats every 5 s, and no Traceback. `identify` answers (`d1_identify.jsonl`).
- **Memory:** main DRAM after boot is 1992 B free, largest 1536, min 216 (`d1_verify_mem.txt`, the same method as H2). The demo Dial measured 2228 / 1536 / 212.
- **DEVICE_VERSIONS:** row added.

### P1 — no-NFC stub on the stub wand B4:3A:45:8A:36:F4 (12:10–12:12): PASS
- **Build:** in `~/nfcstub-TEMP/`. The old text occurred exactly once; py_compile passes on both files; mpy-cross 1.28.0.post2 gives `wand_main.mpy` 17008 B, sha 7fede798….
- **Backup:** `backup_B43A458A36F4/wand_main.mpy` (2593fece…, = de3404fe).
- **Copy:** 12:11:18–21, one batched copy, rc=0.
- **Boot:** `p1_boot_101.txt` shows `[FAIL] NFC` (ENODEV), then `NFC: TEMPORARY TEST STUB, no reader -- not field firmware` at 12:11:34.99, then identity. One `rst:` only, no loop.
- **Scan:** `fleet.scan` (`p1_scan.jsonl`) lists both wands: 96:94 (rssi -43) and 36:F4 (rssi -73).
- **NFC wand:** reset at 12:12 to restart its program, which my P0 hash exec had stopped.
- **DEVICE_VERSIONS:** row added.
- **Next:** A1 x3 with A2 re-runs. Game `tilt_tones` (8208 B); both wands report `g: []`. Wand logs: `partA_wand_101.txt` and `partA_wand_1101.txt`, continuous, read-only (opening them caused no reset).

### A1–A3 (12:13–12:30)
See the table at the top. The wand captures started at 12:13 (read-only; the logs show no reset when they opened). After A3 both wands are in programming mode (their pull failed), so nothing is playing. A4 is not run because of the A3 Traceback stop.

## Retest

Read `retest-prompt.md` (COORDINATOR entries 3 and 4). Gate (a) met: C-R and M1 pushed (0c27416f, 075322b7).

**R0 (14:26-14:27 UTC):**
- **Dial:**
  - **New backup** `backup_dial_1051DB56004C_sept/` holds `fleet.py`, `bdial_server.py`, `code_sender.py`, `game_upload.py` and `station.py` from the Dial. The old pre-Stage-S backup folder is untouched.
  - **Matches:** `fleet.py` c343ce77… and `bdial_server.py` 05379f21… match September_2026 and the fix. `code_sender.py` 0ee253f9… matches September_2026; the fix is 7d456803….
  - **Hash of every .py/.json/.bin on /flash against 2216c9f6:** besides `code_sender.py`, two more files differ, `game_upload.py` and `station.py`. The Dial has versions from before 2026-12-03, without the `cfa2e824` 16-letter slug refusal and without `7c8cce8a` tags.write; Stage S updated only 4 files.
  - **Decision:** flash only `code_sender.py`, so the retest changes one thing from the baseline Dial behind M1 and C-R. Neither of the other two files is on the `code_get` path. **Deviation** from "only code_sender.py should differ".
- **Wands:** not re-read. The captures hold their ports, and `exec` would stop them. Last known from Stage S: stub 36:F4 TEMPORARY TEST-ONLY stub, 96:94 de3404fe.

**R3:** my tab group is empty (closed 14:20:39); lsof ×3 empty (C7).

**R4: BLOCKED, the Dial is unresponsive (needs the user).**
- **14:27:43** `mpremote resume reset` rc=0, then `resume fs cp code_sender.py` → `TransportError: could not enter raw repl` (14:27:58).
- **14:28:02** lsof empty; `/dev/cu.usbmodem3101` present.
- **14:28:11** one retry of the cp, same error.
- **14:28:21–14:28:57** a passive read of 6 s and then 15 s: **0 bytes**, no heartbeats (normally every 5 s). One CRLF got no echo.
- **State:** the copy never entered the raw REPL, so nothing was written. The Dial should still hold the September_2026 `code_sender.py`. Not flashed; no DEVICE_VERSIONS row.
- **Needs the user:** press the Dial's reset, or unplug and replug it. Then I re-check heartbeats and redo R4 from the copy step.
- 14:31:41 the Dial enumerates as "Dial_UiFlow2_" (0x303A:0x81DD, serial 1051db56004c0000). That is the running firmware's USB, not the ROM bootloader, so the firmware is up but hung. No esptool or other reset tried. When it is back I will wait for its first heartbeat before the single `resume fs cp` (the failed copy ran about 4 s after the reset, before boot finished).

**R4 flash (after the user replugged the Dial, ~14:33 UTC):**
- 14:33:40 heartbeat `up` 35 s (the firmware came back after the replug).
- 14:33:46 one `resume fs cp code_sender.py` into the running program, rc=0.
- The re-hash on the Dial: `code_sender.py` 7d456803; `fleet.py` and `bdial_server.py` unchanged.
- 14:33:56 plain `mpremote reset`; first heartbeat 14:34:07 (`up` 10053).
- DEVICE_VERSIONS row added: "bench retest of fix-sendhang-dial 2216c9f6, not field firmware".

**R4 trials (14:34-14:45 UTC):** `R4_A1_t1..3.jsonl`, `R4_A2_t1..3.jsonl`, `R4_mem.txt`, `R4_run.out`; wands `stageC_wand_101.txt` (stub 36:F4), `stageC_wand_1101.txt` (96:94). Driven from the terminal (`drive_hb.py`), glow_shake to both wands. Each A1 is a plain reset, the first heartbeat, scan, 7 s, distribute. Each A2 is the re-run right after it, with no reset.
- **Memory after the fix flash (14:34:30):** GC 64128; IDF region 4 free 1984 / largest 1536 / minfree 188. That is the same as M1 (a) 1992 / 1536 / 216.

| Trial | NO_MEM | Longest hb gap | Traceback | dist_done | 96:94 pull (wand log) | 36:F4 pull (wand log) |
|---|---|---|---|---|---|---|
| A1_t1 | 12 | 6.2 s | 0 | ok 0 | FAIL stalled at chunk 0/8, gets=12 frames=0, 6390 ms (14:34:59.0) | `nohost`: no sender answered code_req (14:34:59) |
| A2_t1 | 0 | 5.1 s | 0 | ok 2 | OK 607 ms | OK 1650 ms |
| A1_t2 | 12 | 6.2 s | 0 | ok 0 | FAIL stalled at chunk 0/8, gets=12, 6069 ms (14:38:34.8) | `nohost` (14:38:35) |
| A2_t2 | 0 | 5.0 s | **1: `schedule queue full`** (m5ui/port.py:41 timer_cb, 14:40:12) | ok 2 | OK 693 ms | OK 583 ms |
| A1_t3 | 12 | 6.7 s | 0 | ok 0 | FAIL stalled at chunk 0/8, gets=12, 5548 ms (14:42:10.2) | `nohost` (14:42:10.6) |
| A2_t3 | 0 | 5.1 s | 0 | ok 2 | OK 975 ms | OK 617 ms |

**The same trials before the fix:**
- M1b: 21 NO_MEM, gap 14.8 s.
- M1c2: 21 NO_MEM, gap 15.0 s.
- C-R in the app: gap of at least 15.9 s, and the app dropped the port.

**Reading:**
- **The fix does what it was built to do.** NO_MEM drops from 21 to 12, one per wand `code_get` (the wand logs gets=12). The heartbeat gap during NO_MEM falls to the normal 5-7 s interval.
  - A 15 s watchdog would not fire on any of these trials, so the app would not have dropped the port.
- **It doesn't fix the failure itself.** The first distribute after each fresh boot still fails 3/3 (ok 0):
  - 96:94 stalls at chunk 0/8 after 12 failed gets (about 25 s on the Dial).
  - The stub wand's code_req gets no answer while the Dial is busy with 96:94.
  - The re-run right after succeeds 3/3, as before the fix (H2a: NO_MEM only on the first send after boot).
- **The Dial keeps serving gets the wand has already abandoned.**
  - The wand gives up after about 6 s, but the Dial goes on failing a send every ~2 s until 24.7 s.
    - t1: the wand FAILed at 14:34:59.0, the Dial's `[ENX] FAILED` came at 14:35:17.96.
    - t2: 14:38:34.8 → 14:38:53.7.
    - t3: 14:42:10.2 → 14:42:29.6.
    - That is about 19 s of busy time after the wand quit, in all 3 trials.
  - The stub wand's `nohost` and the 33.7 s `dist_done` fall inside that window.
  - So the `break` fixes the heartbeat but not the Dial's busy time. A likely follow-on: drop or dedupe gets for a transfer the wand has abandoned.
- **The `schedule queue full` Traceback** (A2_t2, during a successful re-run, with no NO_MEM) breaks the expected result. It isn't new: the pre-fix baseline `A3.jsonl` has one too. It is in the m5ui UI timer, not in code_sender.

**Pause:** 14:45-16:21 UTC, a usage-limit pause on my side. No bench activity; the Dial sat idle on the fix.

**R5 (end to end in the app): not run, `needs user (magic code)`.** My tab was closed at 14:20, and the user left after the replug. Per the brief, I don't get past the unlock.

**End state:**
- **Dial 10:51:DB:56:00:4C:** on the fix (`code_sender.py` 7d456803; `game_upload.py` and `station.py` still predate 2026-12-03, see R0).
- **Stub wand 36:F4:** still on the TEMPORARY TEST-ONLY stub.
- **96:94:** unchanged.
- **Ports:** all three free (16:22).
- **Wand captures:** ended at 15:44.

## Retest final report

| Item | Expected | Measured | Result | Evidence |
|---|---|---|---|---|
| H4a: blocking send stalls the Dial's loop | gap < 15 s in every trial | A1 6.2 / 6.2 / 6.7 s; A2 5.0-5.1 s (baseline 14.8 / 15.0 / ≥15.9) | **pass** (exercised: 12 NO_MEM per A1) | R4_A1_t*.jsonl, M1b, M1c2, CR_stage.txt |
| H4a mechanism: one NO_MEM per code_get | about 12, not 21 | 12 / 12 / 12 | **pass** | wand gets=12 in stageC_wand_1101.txt |
| No `schedule queue full` | none | 1 (A2_t2, m5ui timer_cb); baseline A3 also had 1 | **fail, pre-existing** | R4_A2_t2.jsonl line 18-20, A3.jsonl |
| First distribute after boot succeeds | not claimed by the fix | ok 0 in 3/3; 96:94 stalled, 36:F4 nohost | not fixed (H2a still open) | R4_A1_t*.jsonl, wand captures |
| Dial busy after the wand abandons | stops when the wand gives up | the Dial is busy about 19 s past the wand's FAIL in 3/3 | **not fixed** (follow-on) | wand FAIL vs Dial `[ENX] FAILED` times, R4_A1_t*.jsonl + stageC_wand_1101.txt |
| Re-run after a failed first send | ok 2 | ok 2 in 3/3, 0 NO_MEM | pass | R4_A2_t*.jsonl |
| Dial memory after boot (H2a) | — | region 4 1984 / 1536 / 188 (M1 a: 1992 / 1536 / 216) | unchanged by the fix | R4_mem.txt, M1_mem.txt |
| R5 end to end in the app | no drop, overlay closes | not run | **needs user** (magic code) | — |
| H3a: overlay stuck after the drop | — | C-R confirmed; the coordinator is working on fixes | not retested | C-R section |

**Summary:**
1. Fix 2216c9f6 keeps the heartbeat gap under the 15 s watchdog in terminal trials (the log shows; not shown in the app, R5 not run). On 3 fresh boots that each hit 12 NO_MEM, the longest heartbeat gap was 6.2-6.7 s, against 14.8-15.9 s before.
2. NO_MEM fell from 21 to 12 per first distribute, one per wand get, which is what the `break` should do.
3. The first distribute after boot still fails every time (ok 0): 96:94 stalls at chunk 0/8, and the stub wand gets no answer. H2a (IDF memory at boot) is the open cause. The Dial also stays busy about 19 s after the wand gives up.
4. Re-runs succeed 3/3 with no NO_MEM.
5. One `schedule queue full` Traceback (UI timer) on a re-run. It is pre-existing (also in baseline A3) and not on the send path.
6. R5 in the app was not run (needs the user for the magic code), so the watchdog drop with the fix is shown only by heartbeat timing, not in the app.
7. Only `code_sender.py` was flashed. `game_upload.py` and `station.py` on the Dial predate 2026-12-03 (R0 deviation).
