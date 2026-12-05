# Send-hang: candidate minimal fixes, by hypothesis (not a plan yet)

**Status:** a fix goes into the plan only when the hardware run confirms its hypothesis. A ruled-out hypothesis's fix is dropped. Nothing here is implemented.

**Code references:** `origin/September_2026` at 915e92de. App paths are under `Bag3/Code/ChatBroadcast/js/`; Dial paths are under `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/`.

| Hypothesis | Minimal fix if confirmed | Where | Size |
|---|---|---|---|
| H3a: X throws after the watchdog | In `close()`, send `fleet.cancel` only while the link is live, and catch its error; always call `hideOverlay` (in `finally`) | `distribute.js` `close()` (572-580) | about 5 lines |
| H1a: app holds the open port while idle or lost | (1) Make the `onConnect` catch call `device.disconnect()` (awaited) before it sets idle. (2) In `openPort`, if the port is already open from this session, reuse it instead of re-opening. (3) Let `onTyped` promote from `lost` and `idle` when heartbeats arrive, so the link recovers by itself | `app.js` 2970-2981 and 962-980, `serialAdapter.js` 28-45 | about 15 lines |
| H1b: half-close, `close()` hangs on a pending write | In `disconnect()`, abort the writer (`writer.abort()`) and cancel the reader before `port.close()`, with a time limit. Don't send `fleet.cancel` when the link is already lost | `bboxDeviceLink.js` 343-357, `serialAdapter.js` | about 10 lines |
| H1c: reload fails with no hang | Look into the fcbf54ce reconnect path (getPorts plus a single retry). Its own fix, scoped after the evidence | `app.js` reconnect on load | TBD |
| H2a: first send NO_MEM | Retry a NO_MEM send once after about 20 ms (ISSUES #7 proposal), in place of the 2 s block | Dial `code_link.py` `_send` | about 5 lines, Dial flash |
| H2b: a scan just before blocks the first push | Have distribute wait for the scan to finish, or skip the stagger's first slot while a scan runs | Dial `fleet.py` `step` | about 5 lines |
| H4a: distribute blocks heartbeats >15 s | Send a heartbeat from inside the distribute step loop, or between NO_MEM retries; no change to the app watchdog | Dial `bdial_server.py`/`fleet.py` | about 5 lines, Dial flash |
| H4b: Dial heartbeats fine, app read loop stalls | App-side: find the read-loop stall (await chain during send). Scope after the evidence | `bboxDeviceLink.js` read loop | TBD |
| H5: green from any pull by that MAC | Dial `on_pull` checks the slug (and host) before it marks a MAC done. The app's `applyProgress` takes a final result only for queued or pulling rows | Dial `fleet.py` 156-161, app `distribute.js` `applyProgress` | about 6 lines total |

## Held regardless of the verdicts

- **Overlay deadline:** a hard limit on the send overlay, about 107 s for 25 wands. Only if the user still wants a maximum silent wait (5 s or 10 s is still undecided).
- **Fail fast:** with no `code_req` after about 5 s, requeue once. This depends on H2a/H2b.
- **Multi-page app (issue 4):** option (a), hash routes plus a sessionStorage draft. A design item, not part of this fix set.

## Rules for the fix plan

- **One fix per confirmed hypothesis,** smallest first.
- **App fixes in the Bag3 ChatBroadcast tree.** Live_Page is promoted verbatim later.
- **Dial fixes** are a firmware flash, done only on the bench Dial.
- **Each fix is re-tested by the test that confirmed its hypothesis,** and only by that test.
