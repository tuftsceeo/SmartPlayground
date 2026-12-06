# Issue 1: the app's link state doesn't match the teacher hub — fix and test plan (2026-12-06)

**Priority: highest. Status: no fix yet.** Issue 1 never involved multiple tabs; tab problems are issue 5.

## The report (the user's words, summarised)
- **After the issue 3 hang and a reload:** the dev-mode serial view showed Dial heartbeats while the UI said "disconnected".
- **Picking the Dial in the port chooser** gave a false error on the connect overlay ("not a teacher hub").
- **Replugging into the same port** didn't help. A different port helped until all 3 ports were in this state. Only Cmd-Shift-R recovered.
- **Seen 2 of 2 times at the demo** (12-05, Live_Page build from c950b19d); the third time there were no ports left.
- **Requirement:** the app detects a connected device and matches its state, after an unplug and replug, or when plugged in from a bad state.

## Causes found in the code (`Bag3/Code/ChatBroadcast/js`, test-sendhang-1205)
**The signature needs two things: the page holds the port open while the UI says idle or lost, and nothing promotes it back.**

- **M1 — messages don't promote from idle or lost.** `app.js` `onTyped` (~963) only repaints in idle or lost, so heartbeats arrive and the badge stays "disconnected".
- **M2 — Connect into a port the page already holds fails.** `requestPort()` returns the same SerialPort; `open()` throws `InvalidStateError`; `serialAdapter.js` `openPort` calls `closeQuietly(port, null, null)`, which can't close a port whose stream our own read loop has locked; the second `open()` throws; `onConnect`'s catch shows "Couldn't find the teacher hub — check the cable." and sets idle. The read loop keeps running. Every later Connect fails the same way.
- **How the page ends up holding the port while the UI says idle or lost:**
  - **O1 — the reboot timer.** `_armRebootTimer` (~1361) sets lost after 20 s of silence in rebooting **without closing the port**. This fits the demo: after a send the Dial reboots and serves pulls, and before the Dial fix its heartbeat gaps were long.
  - **O2 — reload restore racing a Connect.** `restoreLinkAfterReload` opens the port while the teacher clicks Connect. Reproduced twice headless; never on hardware.
  - **O3 — a device-kind swap.** `onConnect` replaces `this.device` without disconnecting the old link.
- **M3 — any device's unplug drops the hub.** The global `navigator.serial` 'disconnect' listener (~1124) never checks `e.target`.
- **M4 — the reconnect cap isn't reset on lost.** After 2 failed 'connect' events, a replug never reopens.
- **Unexplained: same port fails, a different port works.** The tests below record it rather than guess.

## Fix (branch `fix-hub-state` from `origin/test-sendhang-1205`; `Bag3/Code/ChatBroadcast` only; minimal diffs)
- **F1 — no hidden open port.** Entering idle or lost closes the port through `device.disconnect()` when it is still open.
- **F2 — reboot timer.** On expiry, if the port is still open (the device never re-enumerated), go to `no-answer` (which any message promotes to live), not lost. Lost only when the port is gone.
- **F3 — Connect reuses or truly closes.** In `SerialAdapter.connect()` and `reopenLastPort()`: if the picked port is `this.port` and still open, keep it (no reopen, so no DTR/RTS toggle) and re-attach. If `this.port` is a different open port, `disconnect()` it first. `openPort`'s `InvalidStateError` fallback uses the adapter's own `disconnect()` when the port is ours.
- **F4 — adopt.** An identity or heartbeat in idle or lost, while the port is open and the read loop active, goes to live with a `dbgWarn` ("adopted an open port"). Guard against the last chunk of a user Disconnect.
- **F5 — our port only.** The global 'disconnect' listener acts only when `e.target` is `adapter.port`.
- **F6 — plugging in.** A 'connect' event after our port dropped resets the attempt counter. `tryAutoReconnect` also runs from idle unless the teacher chose idle (Disconnect, Cancel, `released`); after a chosen Disconnect, plugging in does nothing.
- **F7 — kind swap.** `onConnect` awaits the old link's `disconnect()` before replacing it.
- **Not changed:** Live_Page (promoted after the hardware test), Dial/Box firmware, the wand link, issue 5 code.

**Off-device tests:**
- node tests per fix, with a fake SerialPort that throws `InvalidStateError` on a second `open()` and refuses `close()` while its stream is locked, as Chrome does;
- the existing node suite;
- the headless restore/Connect race repro, which must now end live with no error.

## Hardware test (prompt to be written when `fix-hub-state` is pushed)
- **A/B design:** each forced state runs **2 trials on the baseline** (`test-sendhang-1205`) first, to show the test reaches issue 1's signature, then **10 trials on `fix-hub-state`**. If the baseline doesn't reproduce a path, that path's cause is rejected and recorded as such.
- **Signature (a FAIL):** after a 10 s settle, the serial monitor shows a hub message while the badge isn't live; or "Couldn't find the teacher hub" with the Dial plugged in; or a reload is needed to recover.
- **Record per trial:** badge text, toasts verbatim, serial monitor tail, console errors, `lsof` on the Dial's port, time to live.

| Test | Forces | How | Expected on the fix |
|---|---|---|---|
| H1 | O1 | Dial live; in the page, swallow the hub's heartbeat/identity events for 25 s and enter rebooting (the real port and serial log keep running). | `no-answer`, then live within 6 s of the swallow ending; no clicks. |
| H2a | M1 | Dial live; set the link state to idle without closing (emulates any unknown orphan path). | Adopted to live within 6 s. |
| H2b | M2 | As H2a plus the swallow; a **real** Connect click picks the Dial. | No error; live once the swallow ends. |
| H3 | the demo path | Send a game; during Sending, reload (Cmd-Shift-R); unlock if asked. 5 trials. | Live within 15 s with no clicks, or the first Connect works. Record whether the unlock survived. |
| H4 | M3 | A wand granted to the page on another port; Dial live; unplug and replug the wand. | Dial stays live. |
| H5 | F6, M4 | Unplug and replug the Dial **on the same port** from: live (10), lost (5), idle after an error (5), idle after the teacher's Disconnect (3). Before the lost trials, plug a wand in and out twice to use up the attempt cap. | Live within 15 s with no clicks; after a chosen Disconnect, stays idle and the first Connect works. |
| H6 | same vs different port | Move the Dial across all three ports and back, with the app live. 3 trials. | Live after each move with no clicks, or the first Connect works. |
| H7 | issue 3 app side (was B1) | Unplug the Dial during Sending; close the overlay by X, Esc and backdrop in rotation. 10 trials. | Closes on the first try; no uncaught error; replug goes live. |

- **User time:** about 45 unplugs or moves, about 10 real Connect clicks, the magic code once (plus any reload that loses the unlock).
- **Test games stay silent.**
- **After it passes:** promote to Live_Page, then the issue 1–3 and 5 PRs.
