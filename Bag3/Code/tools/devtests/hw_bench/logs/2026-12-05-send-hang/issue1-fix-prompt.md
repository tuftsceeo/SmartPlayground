# Issue 1 fix test (hardware agent prompt; runs after R)

> **Extended session only.** The 20-minute quick test is `issue1-quick-prompt.md`. **Its failure rule applies here in full:** every problem a teacher would meet is a failure, recorded verbatim, including first-time-only, self-recovering, known-issue and baseline failures. Never call one expected or acceptable.

Same agent and rules as `issue1-repro-prompt.md` (R). Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly. Never reset a Dial or Box with mpremote; reboot it over its JSON link. You don't edit code, debug or propose fixes.

**Devices: the same as in R, identified only by port.** `HUB` is the teacher hub's port (the one the user named in R); `W1` and `W2` are the test wands' ports, whichever wands are plugged in. Never pick or name a device by MAC address. If the user has moved anything since R, ask once which port the teacher hub is on.

**Gate (decide this yourself; don't ask):**
- **Run this right after R, in the same sitting.** Leave the teacher hub on R's Step 2 `.py` firmware, and do R's Step 4 (reinstall the `.mpy`) where this prompt says.
- **Which fix build to use:**
  - **R shows B in any trial** (Chrome still holds the port after the refresh while the refreshed tab's port is `readable: false`, or Connect fails with `NetworkError`): use the F8 build, `fix-hub-state` 3cc36250, for every test. Also run 2 H3 trials and 2 S trials on a20d7e2c for comparison.
  - **Otherwise:** use a20d7e2c for every test.
  - Record which rule applied.

**Sources (detached worktrees):**
- **Fix:** `git fetch origin fix-hub-state`, then `git worktree add --detach ../sp-fix <commit>`, with the commit chosen by the gate. For the 2-trial comparisons, add `../sp-fix2` at a20d7e2c.
- **Baseline:** `git worktree add --detach ../sp-base origin/test-sendhang-1205`.
- **Serving:** serve one worktree at a time, as in R, at `http://localhost:8000/Bag3/Code/ChatBroadcast/`, with dev mode on. Install R's `open()` hook after every load.
- **Report:** `ISSUE1_FIX.md` in the same log folder on `hw-send-hang-1205`.

**A trial FAILS when any of these happens:**
- after a 10 s settle, the serial view shows a hub message while the badge isn't "ready";
- Connect errors while the teacher hub (or, in S, the stand-in) is plugged in;
- a reload is needed to recover.

**Record per trial:**
- the build (base, fix, or the comparison commit);
- badge text at 5 s, 15 s and 30 s;
- toasts and overlay text, verbatim;
- the serial view tail;
- console lines with `adopted`, `still open`, `keeping it`, `no-answer`, `HOOK` or `error`;
- `lsof /dev/cu.<port>` for the port under test;
- time to "ready".

## H3: the demo path (main test), on R's `.py` teacher hub firmware
- **Trials:** 10 on the fix (plus the 2 comparison trials if the gate says so). R is the baseline for this test.
- **Each trial:** exactly R's Step 3 trial steps 1–6 (send, save the evidence, Cmd-Shift-R during Sending, unlock if asked, read the state at 1 s, 5 s and 30 s, Connect if not "ready").
- **Expected:** "ready" within 15 s with no clicks, or the first real Connect works.
- **Then:** do R's Step 4 (reinstall the `.mpy`, verify the hashes, record the `DEVICE_VERSIONS.md` row) before S.

## S: the forced stall, on the fix — ON HOLD, skip it (see R's Step 1)
- **Setup:** exactly R's Step 1 setup, on whichever wand is on `W1` (back up `/main.py`, install `fixtures/stall_hub.py` as `/main.py`, plain reset, check, `lsof` empty).
- **Trials:** 10 on the fix (plus the 2 comparison trials if the gate says so).
- **Each trial:** exactly R's Step 1 trial steps 1–5 (Connect picking `W1`, send until it stalls, save the evidence, Cmd-Shift-R, read the state, Connect if not "ready"). Do R's step 7 recovery steps only if the trial fails.
- **Expected:** after the refresh, "ready" within 15 s with no clicks, or the first real Connect works; `lsof` shows no holder other than the refreshed tab's Chrome.
- **After S:** restore the wand's own `/main.py` from the backup, verify its hash, reset, and check for its normal idle heartbeat.

## H1: the reboot wait runs out with the port still open
- **Trials:** 2 on the baseline first, then 10 on the fix.
- **Each trial:**
  1. **Get ready:** the app shows "ready" with the teacher hub. Don't use the chat during this test (the hook touches every stream reader).
  2. **Run in the page:** it feeds the app one `bye` and then drops all serial data for 25 s, while the real port stays open.
     ```js
     (() => { const R = ReadableStreamDefaultReader.prototype, orig = R.read; let sent = false; const until = Date.now() + 25000;
       R.read = async function () {
         if (!sent) { sent = true; return { value: new TextEncoder().encode('{"type":"bye","reboot":"soft"}\n'), done: false }; }
         for (;;) { const r = await orig.call(this); if (r.done) return r; if (Date.now() > until) { R.read = orig; return r; } }
       }; })();
     ```
  3. **Watch:** the badge at 20 s, 25 s and 35 s.
  4. **Connect:** if the badge isn't "ready" at 35 s, one real Connect that picks `HUB`. Record the overlay text and the `HOOK` line.
- **Expected:**
  - **baseline:** "lost" while heartbeats show from 25 s, then Connect fails (issue 1's signature);
  - **fix:** "isn't answering" at about 20 s, then "ready" within 6 s of the drop ending, with no click.

## H7: closing the send overlay during an unplug (issue 3, app side), 10 trials on the fix
- **Each trial:**
  1. start a send of this trial's game;
  2. the user unplugs the teacher hub while the overlay shows Sending;
  3. close the overlay by X, Esc and backdrop click, in rotation;
  4. the user replugs it into `HUB`.
- **Expected:**
  - the overlay closes on the first try;
  - no uncaught error;
  - "ready" again with no click, or with the first Connect.
- **If the send finishes before the unplug,** mark it "missed" and redo it once.

## U: unplug regression (not issue 1's trigger), on the fix
- **Same-port replug from "ready":** 3 trials. **Expected:** "ready" within 15 s with no clicks.
- **Same-port replug from "lost":** 2 trials. Unplug, wait for "lost", then plug the wand from `W1` in and out of `HUB` twice before replugging the teacher hub. **Expected:** "ready" within 15 s with no clicks.
- **Another device unplugged:** 2 trials. First connect the wand on `W1` once with the app's Wand button so the page has access to its port, then reconnect the teacher hub. With the teacher hub "ready", unplug and replug that wand. **Expected:** the teacher hub stays "ready".
- **The teacher's own Disconnect:** 2 trials. Disconnect in the app, then unplug and replug the teacher hub. **Expected:** it stays disconnected, and the first Connect works.

## Report (`ISSUE1_FIX.md`)
- **Tables:** one per test, one row per trial.
- **Tallies:** pass, fail and missed per test, with each failure's trial number and log excerpt.
- **Commits:** `../sp-fix` (and `../sp-fix2` if used), `../sp-base`, and the teacher hub firmware during each test.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Finish:**
  - leave the teacher hub on the `.mpy` install and the wand on its own `/main.py`;
  - commit, push to `hw-send-hang-1205`, and reply with the hash.
