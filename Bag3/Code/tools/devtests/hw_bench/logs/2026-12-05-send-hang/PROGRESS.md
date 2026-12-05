# 2026-12-05 send-hang bench: progress

Tester: local hardware agent ("Bag3 hardware agent setup"). Times are UTC. Logs are in this folder.

## Status (12:31): STOPPED after A3. The Dial log shows a Traceback (`RuntimeError: schedule queue full`), a stop condition. A4 not run.

## A1–A4 results

- **Setup:**
  - Dial 10:51:DB:56:00:4C, updated to September_2026 (D1); NFC wand B4:3A:45:8A:96:94; stub wand B4:3A:45:8A:36:F4.
  - Fresh boot = `mpremote resume reset` (**reset, not power cycle**), then wait for the first heartbeat.
  - Commands: `fleet.scan`, `sleep 7`, `fleet.distribute` to both MACs, `sleep 90`.
  - **Change 1: sleep 7 instead of 4.** With 4 s the distribute got `{"code":"busy"}`, because the scan is still running (`status_done` comes about 6.2 s after the scan; `A1_t1_busy.jsonl`).
  - **Change 2: game.** Trial 1 + A2 trial 1 used `tilt_tones` (8208 B). It played tones, and the user asked for silent games, so I sent `fleet.stop` at 12:19:31. From A1 trial 2 on: `quiet_test` (1336 B, no buzzer calls).
- **Evidence:** Dial log is `<test>.jsonl` (drive_hb, heartbeats included). Wand logs are `partA_wand_1101.txt` and `partA_wand_101.txt`; the time window of each test is in `trials.txt`.
- **Wand screens:** pending user for every row.

| Test | Result | NO_MEM | Longest hb gap | 96:94 (NFC wand), push → result | 36:F4 (stub wand), push → result |
|---|---|---|---|---|---|
| A1 t1 (tilt_tones) | **fail**, dist_done ok=0 | 16 | 18.4 s from 12:16:39.7 (then 17.6 s) | pushed +0.3 s, timeout +36.7 s; wand log: stalled at chunk 0/34 (12:16:28.5) | pushed +18.3 s, timeout +48.3 s; wand log: stalled at chunk 0/34 (12:16:46.8) |
| A2 t1 (tilt_tones) | **pass**, ok=2 at +5.7 s | 0 | 5.0 s | ok, 916 ms (+2.9 s) | ok, 1037 ms (+5.7 s) |
| A1 t2 (quiet_test) | **fail**, ok=0 | 15 | 10.8 s from 12:20:17.0 | pushed +0.1 s, timeout +31.6 s; wand log: stalled at chunk 0/6 | pushed +11.5 s, timeout +41.5 s; wand log: `nohost` (no sender answered code_req), 12:20:32 |
| A2 t2 | **pass**, ok=2 at +5.0 s | 0 | 5.0 s | ok, 343 ms | ok, 360 ms |
| A1 t3 | **pass**, ok=2 at +4.8 s | 0 | 5.1 s | ok, 533 ms | ok, 451 ms |
| A2 t3 | **pass**, ok=2 at +5.7 s | 0 | 6.1 s | ok, 498 ms | ok, 499 ms |
| A3 (idle 60 s, no scan) | **fail**, ok=0, **Traceback** | 15 | ≥13.4 s from drive start (12:28:39.8) to the first hb at 12:28:53.2, then 10.0 s gaps until 12:29:13 | pushed +0.2 s, timeout +31.5 s; wand log: stalled at chunk 0/6 | pushed +11.4 s, timeout +41.4 s; wand log: `nohost` 12:28:56.9 |
| A4 | not run (stop on Traceback) | | | | |

**Summary:**
- **First distribute after a fresh Dial reset:** failed in 3 of 4 runs (A1 t1, A1 t2, A3).
- **Immediate re-run:** worked 3 of 3.
- **Every failure looks the same in the logs:**
  - the Dial logs `code_link send failed: (-12391, 'ESP_ERR_ESPNOW_NO_MEM')` about every 2 s for about 30 s, with `send_fail=15` on the transfer;
  - heartbeats slow to every 10 s, or stop for up to 18 s;
  - the first wand gets the offer, then logs "stalled at chunk 0/N" after about 5 s;
  - the second wand gets `nohost` (A1 t2, A3) or also stalls (A1 t1);
  - the Dial reports `timeout` for both, about 30 s after each push.
- **A1 t3 differs:** it passed on a fresh reset. The only difference I can see is that both wands were running quiet_test (from A2 t2) when the push arrived. A3 also had both wands running quiet_test and still failed, so wand state does not explain it.
- **A3 Traceback (Dial, `A3.jsonl`):** at 12:29:14.3, just after the first wand's transfer failed:
  ```
  Traceback (most recent call last):
    File "m5ui/port.py", line 41, in timer_cb
  RuntimeError: schedule queue full
  ```
  - The Dial kept running: heartbeats every 5 s from 12:29:18, and it offered to the second wand.
  - The log shows no reset.

## Waiting for the user
1. **Wand screens for A1–A3:** pending, because the tests ran unattended. You reported "both wands beeping" at about 12:19, which matches tilt_tones starting on both wands after A2 t1. `fleet.stop` went out at 12:19:31, and the wand logs show `game_end` at 12:19:33.7.
2. **The A3 Traceback stop:** the coordinator or you decide whether to go on to A4.
3. **Stub wand 36:F4:** it still has the stub. Restore the backed-up `wand_main.mpy` and delete `lib/nfc_stub_TEMP.py`? (Asked at the end, per the brief.)
4. **Bench Dial 10:51:DB:56:00:4C:** now on September_2026 (4 files). The backup of the old `fleet.py` and `bdial_server.py` is in `backup_dial_1051DB56004C/`.
5. Which URL did the demo use? (Part B)
6. All of Part B (Chrome). Data point already seen: after a Dial reset at 12:06 the open ChatBroadcast tab took port 3101 again with no click.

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
