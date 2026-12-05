# Memory diagnostic: first send after a Dial boot (hardware agent prompt)

You are a hardware TEST agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md. On branch `hw-send-hang-1205`, read `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/PROGRESS.md` (sections M1 and R4) and `DETERMINATION.md`. Reuse their terminal methods:
- `drive_hb.py`, `m1.sh` and `d1_verify_mem` if they are still on disk;
- otherwise rebuild the same steps: reset, first heartbeat, scan, 7 s, distribute glow_shake to both wands, then read memory with `mpremote resume exec`.

**Run everything yourself, with no user steps.** The user is away.
- **If `/dev/cu.usbmodem3101` is held:**
  - **By the earlier agent's tab A** (`http://localhost:8000/Live_Page/ChatBroadcast/`, left connected to the Dial), you may close it.
  - **By a Chrome tab in your own tab group,** close it.
  - **By anything else,** stop and report `needs user`.
  - **After closing a tab,** check that `lsof` shows the port free before you go on.
- **No browser is needed,** so there's no magic code.

**Reset method (changed 19:05 UTC):**
- **Don't use `mpremote ... reset` on the Dial.** It left the Dial silent at 14:27, 18:24 and 18:54.
- **Reboot over the JSON link instead:** open 3101 at 115200 and send the line `{"cmd":"reboot","hard":true,"id":1}` (the Dial answers `{"type":"bye","reboot":"hard"}`), the same reboot C-R and D2 used. Then wait for the port to come back and for the first heartbeat.
- **Readings and temporary-file copies** may still use `mpremote ... resume exec` and `resume fs cp`. After any of them, hard-reboot over the JSON link before the trial.
- **If a JSON-link reboot leaves the Dial silent** for 40 s, stop and report `needs user`.

**Devices:**
- **Dial:** 10:51:DB:56:00:4C on 3101. It runs `code_sender.py` 7d456803 (R4).
- **Wands:** 96:94 on 1101, and 36:F4 on 101 (NFC reader skipped by a temporary test-only change).

**Rules:**
- **Allowed:** temporary test-only edits on the Dial, as in V1 and V2 below.
  - Keep the edited copies in a scratch folder outside the repo.
  - Never commit them.
  - Restore the original files afterwards and check their hashes.
- **Not allowed:** any other code change. Retry a step at most once. Stop on anything unexpected.

**Readings at each point:**
- `micropython.mem_info()`, giving the full text, including any "max new split" line;
- `esp32.idf_heap_info(esp32.HEAP_DATA)`;
- `gc.mem_free()`.

Take them at two points: (r1) after boot, just before the distribute; (r2) right after `dist_done`.

**Variants** (3 trials each). Each trial is a fresh hard reboot over the JSON link (see Reset method), then the distribute. Record the re-run only in V0.
1. **V0, baseline:** the Dial as it is.
2. **V1, collect first:** a temporary `fleet.py` with `import gc; gc.collect()` as the first statement of the distribute entry point, before any push.
3. **V2, wait and retry:** a temporary `code_sender.py` (from 7d456803) where a frame send that raises an `OSError` containing `ESP_ERR_ESPNOW_NO_MEM` waits `time.sleep_ms(5)` and retries, up to 3 times, before it counts `send_fail`.
4. **V3, precompiled (optional):** run it only if `mpy-cross` matching the Dial's `sys.implementation._mpy` is available. Put the Dial's own modules on flash as `.mpy`, with the `.py` files moved aside, then run as V0. Otherwise record `V3 not run` and the reason.

**Restore:**
- put back the original `fleet.py`, the 7d456803 `code_sender.py`, and any `.py` files moved for V3;
- check the hashes against the R4 values;
- confirm one clean heartbeat.

**For every trial, record:**
- **time** (UTC);
- **count** of `ESP_ERR_ESPNOW_NO_MEM`;
- the `dist_done` ok count;
- **per wand:** its `pull` result and `why`;
- **the largest heartbeat gap;**
- **the readings** at r1 and r2.

**Report:**
- **Where:** `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/MEMDIAG.md`, committed with the raw logs on `hw-send-hang-1205`. Push, and reply with the hash.
- **Content:** raw results only: a table per variant and one line per variant (first-send ok in N of 3). No hypotheses or fixes.
- **Leave out:** the magic code and the user's email.
