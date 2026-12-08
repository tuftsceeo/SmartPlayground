---
title: Send check blocks a saved game ("Hot Potato") with a confusing one-decider message
date: 2026-12-05
status: open (parked; not investigated)
devices: [BroadcastDial]
components: [ChatBroadcast send checks, Live_Page]
code:
  - Live_Page/ChatBroadcast/js/upload.js
  - Bag3/Code/ChatBroadcast/js/upload.js
open:
  - Whether the check is right about this game (a real two-decider bug) or a false positive
  - Whether saved games made before the check (added a6925438, 2026-12-04) should be warned rather than blocked
  - The message is written for the model but shown to a teacher (toast and subtitle on Send to device); it gives no next step and no hint to pass it to the chat
keywords: [send check, oneFileProblems, src, one decider, random, saved game, Hot Potato, Live_Page]
---

# Send check blocks a saved game — 2026-12-05

**What the user reported:**
1. On the **live page**, loaded a saved game file titled "Hot Potato".
2. Connected to a Dial with clean firmware and clicked Send to the Dial.
3. Got this error, which the user called "very confusing":
   > The display file picks with random and broadcasts, but its messages carry no "src". Two of them would each pick. Every deciding device sends "src" and the lowest src decides.

**Where it comes from (read, not run):** `oneFileProblems()` in `js/upload.js` (about line 167). The same code is in both `Live_Page/ChatBroadcast` and `Bag3/Code/ChatBroadcast`. It was added in a6925438 ("Room test rules, send checks...", 2026-12-04) and promoted to `Live_Page` in c950b19d (12_3_fixes).
- **What it does:** it flags a display, Splat or caller-wand file when all three hold:
  - the file uses `random`;
  - it calls `.broadcast`, `.send` or `.send_to`;
  - no `"src":` key appears anywhere in its code.
- **Why it matters:** it is a pattern test on the source text. It does not check whether more than one such device would actually run.

**Where it shows (you reported):** as a toast and a subtitle when a teacher clicks the real Send to device button on the live page.

**Concern (you reported): completely inappropriate for a teacher.** A teacher can't act on the sentence, and has no way to know it should go to the chat model.

**Also:** a game that already worked can no longer be sent from the live page. The error text gives a teacher no way forward.

**Not done:**
- the saved file has not been looked at;
- the error has not been reproduced;
- nothing has been fixed.
