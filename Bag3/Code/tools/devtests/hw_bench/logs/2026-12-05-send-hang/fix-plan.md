# Send-hang fix plan (2026-12-05, from the v3 bench run)

**Source:** the tester's `## Final report` on `origin/hw-send-hang-1205` @ 8a7cd39c, plus the logs it cites. Code references are `origin/September_2026` @ 915e92de. A fix is planned only for a confirmed hypothesis; candidates from `fix-candidates.md` are overruled where the logs contradict them.

## Verdicts (coordinator review)

| ID | Tester verdict | Coordinator | Basis |
|---|---|---|---|
| H1a | inconclusive | **open** | the app link never dropped |
| H1b | inconclusive | **open** | no hang; the C7 lsof checks were empty, but that run had no hang |
| H1c | ruled out | **ruled out** | S4: the reload reopened the port with no prompt in 339 ms |
| H2a | confirmed | **confirmed; candidate fix overruled** | 3 of 4 first distributes after a reset failed with 15–16 NO_MEM; every re-run was clean |
| H2b | ruled out | **ruled out** | A3 (60 s idle, no scan) failed the same way |
| H3a | inconclusive | **open** | only the control ran (X with no hang closed) |
| H4a | weak/partial | **confirmed, mechanism found** | see below |
| H5 | ruled out by its criterion | **ruled out** (failing case not exercised) | 6 of 6 Ready rows matched a real pull |

### H4a mechanism (from `A1_t1.jsonl`)

- **The gap:**
  - the last heartbeat before the stall is at `ta` …982.03, and the next one at …999.68, a gap of 17.6 s;
  - in between there are exactly 8 `code_link send failed: ESP_ERR_ESPNOW_NO_MEM` lines, about 2.0 s apart, and nothing else.
- **Where it blocks:** 8 frames is one wand window (`espnow_code.py` `WINDOW = 8`). `code_sender.py` `_on_get` sends the whole window in one call. Each send blocks for 2 s inside `enow.send` before it raises NO_MEM; this is documented in `docs_and_design/2026-10-20-espnow-serving/RESULTS.md` ("each send blocks 2000 ms").
- **The result:** the main loop doesn't run for about 16 s, so no heartbeat is sent, and the app's 15 s watchdog (`SILENCE_LIMIT_MS`) fires.
- **The traceback:** the A3 `RuntimeError: schedule queue full` (m5ui `timer_cb`) fits the same stall, with timer callbacks piling up while the loop is blocked. That's a hypothesis, retested with the fix.
- **Second window:** the second wand's window repeats the stall (…004.0 to …018.0).

### Why the H2a candidate (retry once after about 20 ms) is overruled

- **The retry adds time:** each NO_MEM already costs 2 s inside MicroPython's `enow.send`, so a retry in `_send` would add another 2 s block per frame.
- **It isn't transient:** 8 consecutive failures per window show that.
- **The cause is still unmeasured:** why only the first distribute after a reset fails. The documented mechanism is that internal IDF heap is at the edge (RESULTS.md 2026-10-20, about 8.5 KB free, one of three runs passed).
- **The plan:** H2a gets no fix in this round. It's listed as open, with a measurement step for the retest.
- **Rule:** `code_link.py` stays untouched, because it's imported before the radio (BroadcastDial README rule 1).

## Fixes in this round

| Group | Hypothesis | Fix | Where | Size |
|---|---|---|---|---|
| Dial | H4a | Stop the window on the first failed send (`break` after `s.send_fail += 1`). The wand re-asks for the missing frames after `GET_WAIT_MS` (400 ms) and gives up after `MAX_STALLS` (12). With that, one NO_MEM blocks the loop for at most about 2 s per `code_get`, and heartbeats keep flowing | `BDialFirmware/code_sender.py` `_on_get` | 1 line |

- **Why it's safe:**
  - `code_sender.py` is imported in `CodeLink.radio_on()`, after the radio is up, so the change allocates nothing before the radio.
  - **Healthy link:** no change.
  - **Lossy link:** a window with a frame that isn't acked now stops early, and the wand re-asks after 400 ms, where before it sent the rest of the window.
- **What it does not fix:** the first send after a reset still fails while H2a stays open. The row shows Failed with no "Lost" toast and no hang, and a re-send works (A2 3 of 3).
- **No app group this round:** no app-side hypothesis was confirmed.
- **App-side issues:**
  - Issues 1 (port recovery) and 3 (overlay exits) need the hang to happen in the app. On hardware, the trigger is a first send after a fresh boot, which C2 to C4 never were.
  - Stage C-R (COORDINATOR entry 2) reproduces it on the September_2026 Dial, before the Dial fix is flashed.

## Open (no fix)

- **H2a:** NO_MEM on the first distribute after a reset.
  - **Next measurement:** internal IDF heap (`esp32.idf_heap_info(esp32.HEAP_DATA)`, largest free block) after boot, compared with after a failed first distribute and after a clean re-run.
  - **Rule for taking it:** read-only, from the REPL, only when the port is free and the measurement needs no reset.
- **H1a, H1b, H3a:** wait on Stage C-R.
- **New:**
  - a second ChatBroadcast tab silently reopens the Dial's port when the Dial re-enumerates;
  - this is the app's designed auto-reconnect (origin-wide permission), not yet a bug. It's recorded for issue 1.

## Held regardless

- **Overlay deadline:** the 5 s vs 10 s silent wait is the user's call.
- **Fail-fast requeue:** depends on H2a.
- **Multi-page app (issue 4):** option (a).
