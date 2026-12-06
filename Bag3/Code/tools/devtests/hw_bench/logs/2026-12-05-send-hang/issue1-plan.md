# Issue 1: the app's link state doesn't match the teacher hub — fix and test plan (2026-12-06)

**Priority: highest. Status: no fix yet.** Issue 1 never involved multiple tabs; tab problems are issue 5.

## The report (the user's words, summarised; corrected 2026-12-06)
- **Trigger, the only one seen:** a refresh (Cmd-Shift-R) or navigating away from a page hung by issues 2 and 3 (a send stuck on Sending).
- **Then:** the dev-mode serial view showed Dial heartbeats while the UI said "disconnected". Picking the Dial in the port chooser gave a false error on the connect overlay ("not a teacher hub"; the demo build's text is "Couldn't find a Broadcast Device — check the cable.").
- **Unplugging did not cause it and replugging into the same port did not fix it.** The replugs were attempts to power-cycle the Dial.
- **A different port worked, twice,** until all 3 ports were in this state. Then only Cmd-Shift-R recovered. The user reads this as an app-side fault, not a Dial-side one.
- **Seen 2 of 2 times at the demo** (12-05, Live_Page build, last changed 5383fe01); the third time there were no ports left.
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

**Two candidate explanations.** "The tab" below always means the same tab, after its own refresh; there is only ever one tab. Both start only from a refresh of a tab stalled on a send; a refresh of a healthy tab reliably gets the right state (the user's report). The reproduction test (R) tells them apart:
- **B — the stalled send's hold on the port survives the refresh (the user's lead suspicion).** The stalled "Send to devices" left a write or the port open, the busy Dial wasn't draining it, and Chrome or macOS keeps the port held after the refresh. A different port path escapes the hold, which fits "a different port works". Signs: `lsof` shows Chrome still holding the port after the refresh; Connect fails with `NetworkError` ("Failed to open serial port").
  - **F8** (below) targets B. It is written but used only if R shows B.
- **A — after the refresh, the tab reopens the port itself, but its display never catches up.** This also needs a stalled send first: the Dial is still busy distributing, so it stays quiet just after the refresh, and the reboot wait expires (O1). Signs: in the refreshed tab, `getPorts()` shows the port with `readable` true; Connect fails with `InvalidStateError`. F1–F4 fix this.
- **The one fact that fits A better than B:** the heartbeats in the serial view after the refresh. That view lives in memory and is cleared by a refresh, so the refreshed tab itself was reading the port. R checks this directly. Both may also be true at once: B holding the port first, then A once it frees.

## Fix (branch `fix-hub-state` from `origin/test-sendhang-1205`; `Bag3/Code/ChatBroadcast` only; minimal diffs)
- **F1 — no hidden open port.** Entering idle or lost closes the port through `device.disconnect()` when it is still open.
- **F2 — reboot timer.** On expiry, if the port is still open (the device never re-enumerated), go to `no-answer` (which any message promotes to live), not lost. Lost only when the port is gone.
- **F3 — Connect reuses or truly closes.** In `SerialAdapter.connect()` and `reopenLastPort()`: if the picked port is `this.port` and still open, keep it (no reopen, so no DTR/RTS toggle) and re-attach. If `this.port` is a different open port, `disconnect()` it first. `openPort`'s `InvalidStateError` fallback uses the adapter's own `disconnect()` when the port is ours.
- **F4 — adopt.** An identity or heartbeat in idle or lost, while the port is open and the read loop active, goes to live with a `dbgWarn` ("adopted an open port"). Guard against the last chunk of a user Disconnect.
- **F5 — our port only.** The global 'disconnect' listener acts only when `e.target` is `adapter.port`.
- **F6 — plugging in.** A 'connect' event after our port dropped resets the attempt counter. `tryAutoReconnect` also runs from idle unless the teacher chose idle (Disconnect, Cancel, `released`); after a chosen Disconnect, plugging in does nothing.
- **F7 — kind swap.** `onConnect` awaits the old link's `disconnect()` before replacing it.
- **F5 and F6 are not issue 1's cause** (unplugs never triggered it). They serve the requirement about replugging and go in a separate commit so they can be dropped.
- **F8 (for B; used only if R shows B):**
  - on `pagehide` (a refresh or navigating away), abort the writer, cancel the reader and close the port, rather than leaving Chrome to close a port with queued data;
  - `disconnect()` and the close after a drop abort the writer before closing, so queued data never holds the close open;
  - on its own commit after a20d7e2c.
- **Not changed:** Live_Page (promoted after the hardware test), Dial/Box firmware, the wand link, issue 5 code.

**Off-device tests:**
- node tests per fix, with a fake SerialPort that throws `InvalidStateError` on a second `open()` and refuses `close()` while its stream is locked, as Chrome does;
- the existing node suite;
- the headless restore/Connect race repro, which must now end live with no error.

## Hardware tests
**Split (2026-12-06):**
- **Quick test Q** (`issue1-quick-prompt.md`): 20 min; one unlock and one Connect click. It refreshes during a real "Send to devices" at 2, 5 and 10 s, 3 trials on the demo build and 5 on the fix (3cc36250), then H1 if time allows.
- **Extended session:** everything below (R, H3, H7, U, the a20d7e2c comparison, replugs and the port move).
- **Failure rule for all of them:** every problem a teacher would meet is a failure and is recorded, including first-time-only, self-recovering, known-issue and baseline failures.
- **S is on hold:** the stand-in gets a 5 s upload timeout, not a hang.

**Order:** R first (reproduce on the demo build and tell A from B). Then the fix tests. Unplugs are not issue 1's trigger, so they are only a short regression check.

**R — reproduce and discriminate (prompt: `issue1-repro-prompt.md`; runs now, needs no fix):**
- **Devices:** whatever is plugged in, identified only by port; any wand and any teacher hub. No test step names a MAC.
- **S first (forced stall, 5 trials):** a test wand runs `fixtures/stall_hub.py`, which announces itself as a teacher hub and never reads its input, so a send stalls every time; then Cmd-Shift-R and the readings below. This forces B's precondition without relying on issue 2.
- **Conditions as at the demo:** the app from `Live_Page/ChatBroadcast` at 5383fe01, and the teacher hub back on `.py` files from `origin/fix-dial-mpy`, so issues 2 and 3 can occur.
- **Each of 10 trials:**
  1. send a game;
  2. Cmd-Shift-R while the overlay shows Sending (when it hangs, or at 10 s if it doesn't);
  3. read the state of the refreshed tab: badge, serial view, `getPorts()` with `readable`, `lsof`;
  4. one real Connect, recording the error name and message.
- **When a trial hits the bad state:** one same-port replug, then (on the first such trial only) a different port, then a clean Cmd-Shift-R, each followed by one Connect.
- **Plus 3 trials** that navigate away and back instead of reloading.

**Fix tests (prompt: `issue1-fix-prompt.md`; runs right after R; `fix-hub-state` a20d7e2c, or 3cc36250 with F8 if R shows B):**
- **H2a/H2b dropped from hardware:** the page doesn't expose the app, so they can't be forced. H1 plus a Connect reaches M1 and M2 on the baseline, and the node test covers the restore/Connect race (O2).
- **A/B design:** 2 trials on the baseline (`test-sendhang-1205`) to show the forced state reaches the signature, then 10 on the fix.
- **Signature (a FAIL):**
  - after a 10 s settle, the serial view shows a hub message while the badge isn't live;
  - or Connect errors with the teacher hub plugged in;
  - or a reload is needed to recover.

| Test | Forces | How | Expected on the fix |
|---|---|---|---|
| H3 (main) | the demo path | As R: send, reload during Sending, unlock if asked, on the teacher hub firmware R used. 10 trials. | Live within 15 s with no clicks, or the first Connect works. |
| S | B's precondition | As R's S: the stall stub on a test wand, send until it stalls, reload. 10 trials. | Live within 15 s with no clicks, or the first Connect works; no stale holder in `lsof`. |
| H1 | O1 | Teacher hub live; in the page, swallow the hub's heartbeat/identity events for 25 s and enter rebooting. | `no-answer`, then live within 6 s of the swallow ending. |
| H2a | M1 | Teacher hub live; set the link state to idle without closing. | Adopted to live within 6 s. |
| H2b | M2 | As H2a plus the swallow; a **real** Connect click picks the teacher hub. | No error; live once the swallow ends. |
| H7 | issue 3 app side (was B1) | Unplug the teacher hub during Sending; close the overlay by X, Esc and backdrop in rotation. 10 trials. | Closes on the first try; no uncaught error; replug goes live. |
| U (regression only) | F5, F6 | Same-port replug from live (3) and from lost (2); another granted device unplugged (2). | Live with no clicks; the hub stays live when another device is unplugged. |

- **User time:** about 15 unplugs, about 20 real Connect clicks, the magic code once per reload that loses the unlock.
- **Test games stay silent.**
- **After it passes:** promote to Live_Page, then the issue 1–3 and 5 PRs.
