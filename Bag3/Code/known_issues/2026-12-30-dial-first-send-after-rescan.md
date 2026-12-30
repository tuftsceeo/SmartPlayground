---
title: Dial's first game send after a restart fails once the game list has been rescanned
date: 2026-12-30
status: open (trigger found; memory mechanism inferred, no fix tested)
devices: [BroadcastDial]
components: [BDialFirmware, TeacherApp]
code:
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/json_link.py
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/fleet.py
  - Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/json_link.py
  - Bag3/Code/TeacherApp/js/device/jsonGameUpload.js
open:
  - games.rescan before the first send leads to ESP_ERR_ESPNOW_NO_MEM; fix untested
  - Largest free IDF block after a rescan not read directly
  - json_link.pump() needs 8,192 bytes in one piece for a line over 1,024 characters (upload crash)
keywords: [NO_MEM, ESP_ERR_ESPNOW_NO_MEM, games.rescan, first send, distribute, stalled at chunk 0, MemoryError, heap, fragmentation, json_link]
---

# Why the Dial's first game send after a restart fails, and the 09:31 crash (Dec 30 2026)

Numbers in brackets are the bench logs of Dec 30 2026 (`hw-run-2026-12-29/logs/part2/`), which are kept on the bench Mac and not in the repo.

Asked: explain `ESP_ERR_ESPNOW_NO_MEM` on the first code send. Updated after trials T1 to T3. Done from logs and code only; no port opened, no code changed.
Grades: **[log]** shown by a log, **[code]** read in the source, **[fits]** consistent with the evidence, **[guess]** not tested.

## Answer
- **Trigger: `games.rescan`**, the command the app sends after every upload to refresh the Dial's game list. No upload is needed. With a rescan before the first send, 6 of 8 starts failed and a seventh had one refusal but got through. Without one, 3 of 3 passed with no refusals. [log] Fairly sure: T2 and T3 were run once each, and round 3 is an unexplained exception.
- **Likely mechanism:** the rescan rebuilds the whole game list while the old one is still in memory. Python then takes the last large free block, which the radio needs for full-size packets. [fits] Less sure: the block has not been read directly after a rescan.
- **Corrected:** the earlier version blamed the long upload line in `json_link.pump()`. T1 and T2 rule that out as a requirement for the failed send. It still explains the 09:31 crash.
- **Difference from December's 20 of 20:** none of those had a rescan, upload or game list request on the same boot. [log]
- Not known: why round 3 escaped, and why a retry works. The retry does not work because the memory came back: `mem` was 15,536 and 15,104 just after two good retries. [log]

## Trials (Dial firmware `03220ead`)
| Start (log) | Rescan before the first send? | First send |
|---|---|---|
| D1 (11), A2 rounds 1, 4, 5 (12, 16, 17) | yes, after uploading a new game | **failed**, 11 or 12 refusals each |
| T1 (28) | yes, after a new game with no line over 1,024 characters | **failed**, 12 |
| T2 (29) | yes, **rescan only, no upload** | **failed**, 12 |
| D6 (24), the start after the crash | yes, after replacing a held game | ok to wand 1 after **1 refusal**; wand 2's radio was off on purpose |
| A2 round 3 (15) | yes, after replacing a held game | ok, 0 refusals |
| A2 round 2 (14) | no | ok |
| D3 (20, 21) | no: the program restarted after the upload | ok (small file, stand-in display) |
| T3 (30) | no; otherwise the same steps, game and wands as T2 | ok, both wands |

- T2 against T3 is the cleanest pair, but each was run once.
- T3 also used `games.list`, `stats.get` and a scan, so those alone do not cause it (one trial).

## What `games.rescan` allocates [code, `bdial_server.py`]
1. `_boot_scan_games` (591) reads `index.json` as one string and builds a second index beside the old one.
2. It lists the folder, then opens and parses a tags file for every game (22 in T2).
3. `_save_index` (509) turns the whole index into one string to write it out.
4. `_rebuild_entries` (677) builds a new menu: a row for every tag of every game, plus the built-in games.
5. The old menu stays alive throughout. The screen code holds it (`st.groups`) until `_apply_rescan` (448) swaps it, after the rebuild.

At boot the same code runs with no old index or menu to hold, so its peak is lower.

## Why that would starve the radio
- When Python's heap is full, MicroPython takes about its current size again, or the *whole* largest free block if that is less (`gc_try_add_heap`, upstream v1.27; M5's build not checked). It gives an added area back only if that area is completely empty.
- The new index and menu outlive the rescan. If any of it lands in the added area, the area is never given back. [fits]
- December readings: about 158,900 heap with 24 to 27 KB free in one block, first send 3 of 3 ok; 183,936 heap with 7,680 free, 0 of 3. [log]
- `mem` is free heap *plus* the largest free block. A low reading therefore limits the block; a high one is not healthier.
- **Block already used up after three upload-plus-rescans:** `mem` read 19,152 (D1), 20,992 (09:30:02) and 11,296 (09:28:14) just after, all below the healthy 24 KB. [log + upstream source] For a rescan alone (T2) this is inferred.
- **The last `mem` before the first send splits cleanly:** 34,448 to 34,544 in the 3 starts without a rescan, 36,416 to 40,672 in the 8 with one. In T2 it rose from 36,896 to 45,152 across a rescan that added no game. A second growth should raise it by several KB. [log for the numbers, fits for the reason]
- Only full-size (250-byte) packets are refused. Each refusal takes 2 s inside the driver, so one failure blocks the Dial for about 24 s and starves the second wand.

## Why round 3 may have escaped
- **Not known.** Its `mem` before the send was in the failing starts' range, so its heap probably grew too. [fits]
- It may have got through narrowly, as D6 did with one refusal. December's low-memory build also passed 1 of 4 in its first set (`PROGRESS.md`, A1 trial 3). [guess]
- "The game was already in the list" does not explain it: nothing was new in T2 either, and T2 failed.

## The 09:31:24 crash (log 23): the `json_link` point stands
- `MemoryError` for 8,192 bytes at `json_link.py` line 62. `pump()` keeps each character as a 4-byte list entry and the list doubles, so character 1,025 needs 8,192 bytes in one piece. The 742-byte game's line is 1,040 characters, and the 14 left at the REPL prompt match. [log + code]
- The error also means the heap could not grow, so the largest free block was under 10,240 bytes (31,744 at boot).
- That start had already run an upload and a rescan at 09:29:59 to 09:30:02. The reserve was gone by 09:30:02 (`mem` 20,992), so the long line was then fatal. That the rescan used it, not the upload, is likely but not shown. [fits]
- **Two faults that meet:** the rescan probably sets up both; the long line is needed only for the crash.

## The app, and whether a retry is safe
- Not clear enough: "stalled at chunk 0/4" is raw text, "It did not answer in time" blames the wand, and the crash message says to check the cable.
- **A retry is safe** [code]: the wand replaces the old game only after the new file is complete and checked. Every logged retry was clean. Retry only the failed devices, after `dist_done`.

## Smallest fix to try (all untested)
1. **Dial, aimed at the cause.** In `do_games_rescan`, just before `_boot_scan_games`: set `self._index = {}`; if on a menu screen (`st.serving()`), also set `self._groups = []` and `st.groups = []`; then `gc.collect()`. This brings the rescan closer to a boot. Leave the menus alone on other screens, which still use them. If it is not enough, stream the index with `json.load(f)` and `json.dump(obj, f)`, or update only the uploaded game's entry.
2. **App only, no Dial flash:** restart the Dial after an upload instead of rescanning. D3 passed this way. Costs about 10 s and a reconnect, and a replaced game may not become the active one.
3. **Safety net:** in `fleet.py`, resend once when a pull ends with `frames=0` and `send_fail>0`.
4. **For the crash, separately:** in `json_link.pump()`, move `chars` into `self.buf` every 256 characters, or lower `CHUNK_RAW` to 512 in `jsonGameUpload.js`. `BBoxFirmware/json_link.py` has the same code; flag it, don't change it silently.

Sending before the rescan is not an option for a new game: `do_fleet_distribute` refuses a game missing from the index. `gc.collect()` before the send and short retries both failed in December.

## Tests
1. **Fix 1:** repeat T2 at least 3 times with the change. Any refusal means it is not enough.
2. **Mechanism, needs Chrome off the port:** after a rescan and before any send, read `micropython.mem_info()` and `esp32.idf_heap_info(esp32.HEAP_DATA)`. Expected: about 184,000 heap and 7,680 largest; without a rescan, about 159,000 and at least 24,000.
