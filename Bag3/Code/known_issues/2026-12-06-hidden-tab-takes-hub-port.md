---
title: A second app tab or window can reopen the teacher hub's port on replug (send-hang issue 5)
date: 2026-12-06
status: open (low priority; fix written, not merged, not tested on hardware)
devices: [BroadcastDial, BroadcastBox]
components: [ChatBroadcast serial link, auto-reconnect]
code:
  - Bag3/Code/ChatBroadcast/js/app.js
  - Bag3/Code/ChatBroadcast/js/device/portBusy.js
  - Bag3/Code/ChatBroadcast/js/device/serialAdapter.js
open:
  - Fix 134054d9 (fix-port-busy) is tested only in node
  - Two visible windows side by side can still race for the port; not expected teacher use
keywords: [tab, hidden tab, second tab, window, auto-reconnect, tryAutoReconnect, reopenLastPort, BroadcastChannel, port busy, issue 5]
---

# A second app tab can take the teacher hub's port — 2026-12-06

**This is issue 5 of the 2026-12-05 send-hang work. It is NOT issue 1.**
- **Issue 1 never involved multiple tabs.** The user reported it with one tab: after a reload, the app showed "disconnected" while the dev-mode serial view showed Dial heartbeats.
- **How this got mixed in:** from 12-05 ~16:20 UTC the coordinator treated "another tab" as issue 1's cause. Its own two-tab bench setup produced this behaviour.
- **Every tab or window finding and fix is issue 5:**
  - the bench tests D2 and D2';
  - the hidden-tab change and the busy messages in `fix-port-busy`;
  - the B2 and B3 browser checks.
- **Priority:** low.

## What was seen (hardware, 12-05)
- **Branch:** `hw-send-hang-1205`, `DETERMINATION.md` D2', 17:58–18:05 UTC.
- **Setup:**
  - tab B was connected to the Dial, then the Dial was unplugged;
  - tab B was hidden, and tab A was visible and not connected.
- **On replug:**
  - tab B reopened the port by itself (`reopenLastPort: reopened without prompting`);
  - a real Connect in tab A then failed with "Couldn't find a Broadcast Device".
  - The log shows this.
- **Same log, `PROGRESS.md` (C-R):** the bench was blocked by a tab outside the tester's group.

## Fix written (not merged)
- **Commit:** `fix-port-busy` 134054d9, also in `test-sendhang-1205`.
- **Hidden tabs:** a hidden tab doesn't auto-reconnect; it tries again when shown.
- **Busy messages:** when the port is busy, the app says "The teacher hub is being used by another tab." only if another app tab confirms it over BroadcastChannel. Otherwise it says "The teacher hub's port is busy — another program may be using it."
- **Not issue 5:** 40aba20f (the "Playground Coder" title) on the same branch.

## Not covered
- **Two windows side by side:** neither is hidden, so they can still race for the port. This isn't expected teacher use.
