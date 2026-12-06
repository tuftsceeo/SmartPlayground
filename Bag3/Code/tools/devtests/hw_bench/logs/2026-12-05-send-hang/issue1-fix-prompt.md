# Issue 1 fix test (hardware agent prompt; runs after R)

Same agent and rules as `issue1-repro-prompt.md` (R). Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly. Never reset the Dial with mpremote; reboot it over its JSON link. You don't edit code, debug or propose fixes.

**Gate (decide this yourself; don't ask):**
- **Run this right after R, in the same sitting.** Leave the Dial on R's restored `.py` firmware, and do R's Step 3 (reinstall the `.mpy`) where this prompt says.
- **Which fix build to test for H3:**
  - **R shows B in any trial** (the port is held by Chrome after the refresh while the refreshed tab's port is `readable: false`, or Connect fails with `NetworkError`): run H3 on the F8 build, `fix-hub-state` head (the commit after a20d7e2c), and also run 2 H3 trials on a20d7e2c for comparison.
  - **Otherwise:** run H3 on a20d7e2c.
  - Record which rule applied.

**Sources (detached worktrees):**
- **Fix:** `git fetch origin fix-hub-state`, then `git worktree add --detach ../sp-fix <commit>`, with the commit chosen by the gate above (a20d7e2c, or the F8 head). Use a20d7e2c for H1, H7 and U unless R showed B; if R showed B, use the F8 head for those too.
- **Baseline:** `git worktree add --detach ../sp-base origin/test-sendhang-1205`.
- **Serving:** serve one worktree at a time, as in R, at `http://localhost:8000/Bag3/Code/ChatBroadcast/`, with dev mode on. Install R's `open()` hook after every load.
- **Report:** `ISSUE1_FIX.md` in the same log folder on `hw-send-hang-1205`.

**A trial FAILS when any of these happens:**
- after a 10 s settle, the serial view shows a hub message while the badge isn't "ready";
- Connect errors with the Dial plugged in;
- a reload is needed to recover.

**Record per trial:**
- the build (base or fix);
- badge text at 5 s, 15 s and 30 s;
- toasts and overlay text, verbatim;
- the serial view tail;
- console lines with `adopted`, `still open`, `keeping it`, `no-answer`, `HOOK` or `error`;
- `lsof /dev/cu.usbmodem3101`;
- time to "ready".

## H3: the demo path (main test), on R's `.py` Dial firmware
- **Trials:** 10 on the fix only. R is the baseline for this test.
- **Each trial:** exactly R's step 2 (send, Cmd-Shift-R during Sending, unlock if asked, read the state at 5 s and 30 s).
- **Expected:** "ready" within 15 s with no clicks, or the first real Connect works.
- **Then:** do R's Step 3 (reinstall the `.mpy`, verify the hashes, record the `DEVICE_VERSIONS.md` row) before H1.

## H1: the reboot wait runs out with the port still open
- **Trials:** 2 on the baseline first, then 10 on the fix.
- **Each trial:**
  1. **Get ready:** the app shows "ready" with the Dial. Don't use the chat during this test (the hook touches every stream reader).
  2. **Run in the page:** it feeds the app one `bye` and then drops all serial data for 25 s, while the real port stays open.
     ```js
     (() => { const R = ReadableStreamDefaultReader.prototype, orig = R.read; let sent = false; const until = Date.now() + 25000;
       R.read = async function () {
         if (!sent) { sent = true; return { value: new TextEncoder().encode('{"type":"bye","reboot":"soft"}\n'), done: false }; }
         for (;;) { const r = await orig.call(this); if (r.done) return r; if (Date.now() > until) { R.read = orig; return r; } }
       }; })();
     ```
  3. **Watch:** the badge at 20 s, 25 s and 35 s.
  4. **Connect:** if the badge isn't "ready" at 35 s, one real Connect that picks the Dial. Record the overlay text and the `HOOK` line.
- **Expected:**
  - **baseline:** "lost" while heartbeats show from 25 s, then Connect fails (issue 1's signature);
  - **fix:** "isn't answering" at about 20 s, then "ready" within 6 s of the drop ending, with no click.

## H7: closing the send overlay during an unplug (issue 3, app side), 10 trials on the fix
- **Each trial:**
  1. start a send of this trial's game;
  2. the user unplugs the Dial while the overlay shows Sending;
  3. close the overlay by X, Esc and backdrop click, in rotation;
  4. the user replugs.
- **Expected:**
  - the overlay closes on the first try;
  - no uncaught error;
  - "ready" again with no click, or with the first Connect.
- **If the send finishes before the unplug,** mark it "missed" and redo it once.

## U: unplug regression (not issue 1's trigger), on the fix
- **Same-port replug from "ready":** 3 trials. **Expected:** "ready" within 15 s with no clicks.
- **Same-port replug from "lost":** 2 trials. Unplug, wait for "lost", then plug a wand in and out twice before replugging the Dial. **Expected:** "ready" within 15 s with no clicks.
- **Another device unplugged:** 2 trials. First connect a wand once with the app's Wand button so the page has access to its port, then reconnect the Dial. With the Dial "ready", unplug and replug the wand. **Expected:** the Dial stays "ready".
- **The teacher's own Disconnect:** 2 trials. Disconnect in the app, then unplug and replug the Dial. **Expected:** it stays disconnected, and the first Connect works.

## Report (`ISSUE1_FIX.md`)
- **Tables:** one per test, one row per trial.
- **Tallies:** pass, fail and missed per test, with each failure's trial number and log excerpt.
- **Commits:** `../sp-fix`, `../sp-base`, and the Dial firmware during each test.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Finish:**
  - leave the Dial on the `.mpy` install;
  - commit, push to `hw-send-hang-1205`, and reply with the hash.
