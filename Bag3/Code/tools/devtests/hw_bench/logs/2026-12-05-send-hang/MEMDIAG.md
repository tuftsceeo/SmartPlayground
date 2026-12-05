# Memory diagnostic: first send after a Dial boot

Prompt: `mem-diag-prompt.md` (origin/Chat_to_Tap_Doggle 3b8d6d10). Times UTC, 2026-12-05. "The log shows" = what I read; nothing here was seen on hardware.

Devices:
- Dial 10:51:DB:56:00:4C on 3101, `code_sender.py` 7d456803, MicroPython 1.27.0, `_mpy` 11014;
- wand 96:94 on 1101;
- wand 36:F4 on 101 (NFC reader skipped by the temporary test-only change).

Raw files (this folder):
- `MD_trials.txt` (every step);
- `MD_<V>_t<n>.jsonl` (every Dial line, host epoch `ta`);
- `MD_<V>_t<n>_r1.txt`, `MD_<V>_t<n>_r2*.txt` (full `mem_info()`, `idf_heap_info(HEAP_DATA)`, `gc.mem_free()`);
- `MD_wand_1101.txt`, `MD_wand_101.txt` (wand captures, 19:12:33–19:36);
- `MD_flash_*.txt` (device hash listings);
- `MD_V3_*.txt` (V3 install, boot, restore, listings and hashes);
- `MD_setup_hash.txt`;
- `MD_final_heartbeat.txt`.

## Summary

- **V0** (baseline): first-send ok in 0 of 3. The re-run was ok=2 in 3 of 3.
- **V1** (`gc.collect()` at the start of `distribute`): first-send ok in 0 of 3. Dial `dist_done` ok=1 in trial 1 and ok=0 in trials 2–3; no trial reached ok=2.
- **V2** (retry NO_MEM up to 3× with `sleep_ms(5)`): first-send ok in 0 of 3.
- **V3** (the Dial's 23 own modules as `.mpy`; `boot.py` and `main.py` kept as `.py`): first-send ok in 3 of 3.

"First-send ok" means `dist_done` ok=2.

## Method as run, and deviations from the prompt

**Trial boots:**
- **r1 is taken on a separate boot:** reset, first heartbeat, +10 s, `exec` read. An `exec` stops the Dial's program, so r1 cannot be read on the trial boot itself.
- **Trial boot:** reset, first heartbeat, `identify`, 2 s, `fleet.scan`, 7 s, `fleet.distribute` glow_shake to [96:94, 36:F4], then wait for `dist_done` (120 s max).

**r2 timing:**
- V1 and V2: r2 is read right after the first `dist_done`.
- V0: r2 is read after the re-run, as `r2_after_rerun`. The V0 re-run is a second identify/scan/distribute on the same boot, starting about 3 s after the first `dist_done`.

**Resets:**
- Every reset is a plain `mpremote connect … reset` (no `resume`), followed by 20 s with the port untouched (Dial README; the UIFlow load).
- `exec` and `fs` calls use `resume`.
- The earlier stops (`resume reset`, port opened about 4 s later) are recorded in the "Earlier stops" section below.

**Temporary files:**
- Each temporary file was copied with `resume fs cp` while the program was running. Every file on the device was then hashed, and the Dial was reset.
- The edited copies were kept in a scratch folder outside the repo and are not committed.

**V2 implementation:** V2 calls `mgr.enow.send` directly from `code_sender`, because `code_link._send` catches the OSError and returns False.
- Every failed attempt prints `# code_link send failed: …`, so V2's NO_MEM count includes the retries.

**V1 flash retry:**
- The first flash attempt at 19:22:50 copied nothing: `flash_one.py` waits for a heartbeat, and the r2 `exec` at 19:21:14 had stopped the program.
- One retry, at 19:22:58: a plain reset and 20 s, then the flash.
- The same reset was done before each restore copy.

**Extra devices on air from V1 onward:**
- In V0, the log shows 2 devices in every scan (`status_done` n=2).
- In every V1, V2 and V3 trial it shows 4: the two target wands plus wand B4:3A:45:8A:95:AC and icon display A0:F2:62:86:87:48.
- Neither extra device was a distribute target.

## Columns

| Column | Meaning |
|---|---|
| Time | UTC time the distribute was sent. |
| NO_MEM | Dial lines containing `ESP_ERR_ESPNOW_NO_MEM`, from the distribute until 2 s after `dist_done`. |
| ok | `ok` from `dist_done`. |
| Wand pull | The wand's own `pull` line: `result`, `why`, `total_ms`. |
| Dial per wand | The Dial's final `dist_progress` per wand (`ok` `why`). |
| HB gap | The largest gap between Dial heartbeats, in seconds, from the last heartbeat before the distribute to `dist_done`. The Dial sends a heartbeat about every 5 s. |

## V0: the Dial as it is

| Trial | Round | Time | NO_MEM | ok | 96:94 pull | 36:F4 pull | Dial per wand | HB gap |
|---|---|---|---|---|---|---|---|---|
| t1 | first | 19:16:31 | 12 | 0 | False, stalled at chunk 0/8, 5710 | nohost | 96:94 False stalled at chunk 0/8; 36:F4 False timeout | 6.5 |
| t1 | rerun | 19:17:16 | 0 | 2 | True, 941 | True, 1123 | both True | 5.0 |
| t2 | first | 19:18:27 | 12 | 0 | False, stalled at chunk 0/8, 5663 | nohost | 96:94 False stalled at chunk 0/8; 36:F4 False timeout | 6.6 |
| t2 | rerun | 19:19:13 | 0 | 2 | True, 1047 | True, 1564 | both True | 5.0 |
| t3 | first | 19:20:22 | 12 | 0 | False, stalled at chunk 0/8, 5666 | nohost | 96:94 False stalled at chunk 0/8; 36:F4 False timeout | 6.5 |
| t3 | rerun | 19:21:07 | 0 | 2 | True, 1107 | True, 817 | both True | 5.0 |

First-send ok in 0 of 3.

## V1: temporary fleet.py with `import gc; gc.collect()` first in `distribute`

On the device: sha256 621649e16330.

| Trial | Time | NO_MEM | ok | 96:94 pull | 36:F4 pull | Dial per wand | HB gap |
|---|---|---|---|---|---|---|---|
| t1 | 19:24:58 | 0 | 1 | True, 2679 | True, 794 | 36:F4 True; 96:94 False timeout | 5.0 |
| t2 | 19:26:32 | 8 | 0 | False, stalled at chunk 0/8, 6719 | nohost | 96:94 False stalled at chunk 0/8; 36:F4 False timeout | 6.3 |
| t3 | 19:28:10 | 12 | 0 | False, stalled at chunk 0/8, 5193 | nohost | 96:94 False stalled at chunk 0/8; 36:F4 False timeout | 6.9 |

V1 t1: what the two logs show for 96:94 differs, so here is each log in turn.

- **96:94's capture:**
  - 19:24:59.142: `send err to 10:51:DB:56:00:4C: [Errno 116] ETIMEDOUT`.
  - 19:25:00.506: receiving 8 chunks; two more `ETIMEDOUT` send errors follow.
  - 19:25:02.670: `pull` result True, 2679 ms, `gets=1 frames=8`.
- **The Dial's log:**
  - 19:25:00.531: `[ENX] offer … -> 96:94`.
  - It shows no DONE or FAILED line for 96:94.
  - 19:25:15.736: `[ENX] session B4:3A:45:8A:96:94 idle 15000 ms, dropped`.
  - 19:25:28.982: `dist_progress` 96:94 ok=false, why `timeout`.

First-send ok in 0 of 3.

## V2: temporary code_sender.py (from 7d456803) retrying NO_MEM up to 3× with `sleep_ms(5)`

On the device: sha256 5d6f616607ee.

| Trial | Time | NO_MEM | ok | 96:94 pull | 36:F4 pull | Dial per wand | HB gap |
|---|---|---|---|---|---|---|---|
| t1 | 19:31:31 | 16 | 0 | False, stalled at chunk 0/8, 5174 | nohost | 96:94 False timeout; 36:F4 False timeout | 9.0 |
| t2 | 19:33:13 | 16 | 0 | False, stalled at chunk 0/8, 5198 | nohost | 96:94 False timeout; 36:F4 False timeout | 8.7 |
| t3 | 19:34:56 | 16 | 0 | False, stalled at chunk 0/8, 5181 | nohost | 96:94 False timeout; 36:F4 False timeout | 8.7 |

First-send ok in 0 of 3.

## Readings r1 and r2

**Recorded in the r1/r2 table** (the full text of each reading is in the raw files):

| Column | Source |
|---|---|
| GC used / free / split | The `GC:` line of `mem_info()` (`max new split` = split). |
| max free sz | `max free sz` from `mem_info()`, in 16-byte blocks. |
| IDF free/largest | `idf_heap_info(HEAP_DATA)` for each of the 4 regions, in the order returned. |
| mem_free | `gc.mem_free()`, taken after `gc.collect()`. |

**The same in every V0–V2 reading** (all 18):
- GC total 183936;
- max new split 7680;
- IDF regions 1–3 are 7716/7680, 4/0 and 284/272.

So the V0–V2 table shows only GC used, GC free, max free sz, IDF region 4 (free/largest) and `gc.mem_free()`. V3 differs in GC total and max new split, so it has its own table below.

| Trial | r1 GC used | r1 GC free | r1 max free sz | r1 IDF4 | r1 mem_free | r2 GC used | r2 GC free | r2 max free sz | r2 IDF4 | r2 mem_free |
|---|---|---|---|---|---|---|---|---|---|---|
| V0 t1 (r2 after rerun) | 138640 | 45296 | 901 | 2220/1536 | 53280 | 143328 | 40608 | 968 | 3520/2048 | 60624 |
| V0 t2 (r2 after rerun) | 138640 | 45296 | 976 | 2228/1536 | 64544 | 143248 | 40688 | 962 | 3520/2048 | 60832 |
| V0 t3 (r2 after rerun) | 138704 | 45232 | 988 | 2236/1536 | 64544 | 143296 | 40640 | 990 | 3532/2048 | 60784 |
| V1 t1 | 138592 | 45344 | 970 | 2220/1536 | 64656 | 143312 | 40624 | 972 | 3528/2048 | 60672 |
| V1 t2 | 138688 | 45248 | 945 | 2220/1536 | 64560 | 143376 | 40560 | 995 | 3520/2048 | 60560 |
| V1 t3 | 138704 | 45232 | 991 | 2228/1536 | 64544 | 143872 | 40064 | 989 | 3520/2048 | 60432 |
| V2 t1 | 138960 | 44976 | 897 | 2236/1536 | 64288 | 144048 | 39888 | 800 | 3536/2048 | 60384 |
| V2 t2 | 138976 | 44960 | 924 | 2236/1536 | 64272 | 144080 | 39856 | 819 | 3536/2048 | 60320 |
| V2 t3 | 138928 | 45008 | 895 | 2220/1536 | 64320 | 144048 | 39888 | 915 | 3536/2048 | 60352 |

## V3: the Dial's own modules as .mpy

Setup (`MD_trials.txt`, lines marked V3):

1. **Pulled from the Dial:** the 25 `.py` files in `/flash` were copied to a scratch folder outside the repo, and each sha256 matched `MD_flash_code_sender.py_193606.txt`.
   - The first pull attempt passed one malformed name, a zsh word-splitting error on my side; it copied nothing and nothing on the Dial changed.
   - Retried once.
2. **Compiled:** the 23 modules other than `boot.py` and `main.py`, with `mpy-cross` 1.28.0.post2 (`-march=xtensawin`, emitting mpy v6.3).
   - No source was edited.
   - Every output header is `4d 06 00 1f`.
3. **Baseline:** `os.listdir('/flash')` saved to `MD_V3_listdir_baseline.txt`.
4. **Installed:**
   - the 23 `.mpy` files were copied in one `resume fs cp` call;
   - one `exec` renamed the 23 `.py` files into `/flash/v3_py_aside/` (`MD_V3_install.txt`);
   - plain reset and 20 s settle;
   - first line after the boot: `{"mem": 43536, "up": 19067, "type": "heartbeat"}` (`MD_V3_boot.txt`).
5. **Trials:** run like V1 and V2, with no re-run.

| Trial | Time | NO_MEM | ok | 96:94 pull | 36:F4 pull | Dial per wand | HB gap |
|---|---|---|---|---|---|---|---|
| t1 | 19:43:24 | 0 | 2 | True, 794 | True, 969 | both True | 5.0 |
| t2 | 19:44:31 | 0 | 2 | True, 1366 | True, 992 | both True | 5.1 |
| t3 | 19:45:39 | 0 | 2 | True, 938 | True, 988 | both True | 5.7 |

First-send ok in 3 of 3.

**V3 readings.** IDF regions 1–3 are the same as in V0–V2 (7716/7680, 4/0, 284/272).

| Trial | r1 GC total | r1 GC used | r1 GC free | r1 split | r1 max free sz | r1 IDF4 | r1 mem_free | r2 GC total | r2 GC used | r2 GC free | r2 split | r2 max free sz | r2 IDF4 | r2 mem_free |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V3 t1 | 158976 | 139600 | 19376 | 26624 | 441 | 27840/26624 | 57664 | 158912 | 144544 | 14368 | 27648 | 261 | 29132/27648 | 54592 |
| V3 t2 | 158912 | 139504 | 19408 | 26624 | 436 | 27824/26624 | 57696 | 158912 | 144400 | 14512 | 27648 | 256 | 29124/27648 | 54736 |
| V3 t3 | 158912 | 139488 | 19424 | 24576 | 563 | 27832/24576 | 55664 | 158912 | 144544 | 14368 | 26624 | 256 | 29132/26624 | 53568 |

## Restore

| Time | Step | Device hash |
|---|---|---|
| 19:29:17 | `fleet.py` restored | c343ce7762f6 |
| 19:36:06 | `code_sender.py` restored | 7d4568030613 |

- The listing in `MD_flash_code_sender.py_193606.txt` matches `MD_setup_hash.txt` for all 27 files.
- 19:36:42: one heartbeat, `{"mem": 50608, "up": 35228, "type": "heartbeat"}` (`MD_final_heartbeat.txt`).

**After V3:** one `exec` did three things (`MD_V3_restore.txt`):
- renamed the 23 `.py` files back;
- removed the 23 `.mpy` files;
- removed `/flash/v3_py_aside`.

Checks:
- `MD_V3_listdir_after.txt` is identical to the baseline.
- The hash listing in `MD_V3_hash_after.txt` is identical to `MD_setup_hash.txt`.
- 19:46:10: plain reset; at 19:46:32 one heartbeat, `{"mem": 50432, "up": 19964, "type": "heartbeat"}` (`MD_V3_final_heartbeat.txt`).

The wand captures stopped at 19:46:33.

## Earlier stops (before RESTART 3)

**V0 trial 1, first attempt:**
- 18:24:26: `resume reset`; port opened about 4 s later.
- From then until 18:26:40 the Dial's serial sent 0 bytes.
- 18:25:40: a retry `resume reset` failed with `could not enter raw repl` (the `rc=0` in `MD_trials.txt` is `tee`'s, not mpremote's).

**After the user's replug:**
- 18:54:08: the same reset sequence, and the serial was again silent.
- 19:08: a probe also read 0 bytes.

**Resolved:**
- After the user reported unplugging the Dial again: at 19:12:33, `resume reset`, then 20 s with the port untouched. The Dial's heartbeat returned (`up` 155776 at 19:15:10).
- RESTART 3 (19:15:27) used a plain reset with the 20 s settle for every boot, and no silent serial was seen after that.

Commits for the earlier stops: 6cf67e86, 0489dd0e, 8a7a03ec, e31f51d3.
