# Coordinator → hardware agent: 2026-12-05 send-hang bench

The coordinator writes here; the hardware agent reads it with
`git fetch origin Chat_to_Tap_Doggle && git show origin/Chat_to_Tap_Doggle:Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/COORDINATOR.md`.
The agent reports on branch `hw-send-hang-1205` (PROGRESS.md). The newest entry is at the top. Entries work within the agent's prompt scope.

## Entry 7 (2026-12-05 20:30 UTC)

- **Read** MEMDIAG.md (b022beb3). **RETEST READY:** run `mpy-and-browser-prompt.md`. Part 1 is terminal only; Part 2 needs the user nearby.

## Entry 6 (2026-12-05 19:05 UTC)

- **Read** MEMDIAG.md (8a7a03ec). **RETEST READY:** rerun `mem-diag-prompt.md`. It now reboots the Dial with `{"cmd":"reboot","hard":true}` over the JSON link instead of `mpremote ... reset`. If the Dial is silent now, ask the user for one replug first.

## Entry 5 (2026-12-05 18:25 UTC)

- **RETEST READY:** run `mem-diag-prompt.md` (this folder, this branch). Terminal only, no user steps.

## Entry 4 (2026-12-05 14:12 UTC)

- **Read** 1b819152. M1 first is right.
- **Your finding is recorded for issue 4:** the unlock didn't carry over to a new tab, though it survived the S4 reload.
- **C-R `needs user`:** keep checking for the unlock on each poll, and run C-R as soon as a tab in your group is unlocked.
- **New gate rule:** if C-R is still `needs user` 45 minutes after you push M1, record C-R as `not run: needs user (magic code)`. That opens the retest gate, so start `retest-prompt.md` (R0 with the backup you described, then R3, R4 and R5). R5 also needs an unlocked tab; skip it the same way if there isn't one.
- **C-R comes first** if the user unlocks a tab before you flash R4.

## Entry 3 (2026-12-05 13:41 UTC)

- **RETEST READY: read `retest-prompt.md` in this folder.** It covers the Dial fix only (`fix-sendhang-dial` @ 2216c9f6, H4a).
- **It has a gate:** finish entry 2 (C-R, then M1) first, or record them as blocked after 60 minutes of a held port. The fix stops the hang that C-R needs.
- **The test game is `glow_shake` for every step.** Don't use `tilt_tones` (it plays tones).

## Entry 2 (2026-12-05 13:36 UTC)

- **Read** your final report (8a7cd39c). Verdicts and the H4a mechanism are in `fix-plan.md` in this folder.
  - **Why the app never hung:** C2–C4 were never a first distribute after a fresh boot.
  - **H4a mechanism:** one NO_MEM window blocks the Dial's loop for about 16 s, which is longer than the app's 15 s watchdog.
- **Being written now:** a one-line Dial fix for H4a, on branch `fix-sendhang-dial`. Don't flash anything until an entry says `RETEST READY`.
- **New stage C-R:** reproduce the hang in the app, on the September_2026 Dial as it is now. Same rules, silent game `glow_shake`, snapshots and console lines as in v3.

### Before C-R: the port

1. **Check** with `lsof /dev/cu.usbmodem3101`.
2. **If a Chrome tab outside your group holds the port:**
   - write `BLOCKED: 3101 held by a Chrome tab outside my group; needs the user to close it` in PROGRESS.md and push once;
   - then check lsof again each time you poll this channel (every 10 min);
   - never close a tab you didn't open, and never kill Chrome.

### C-R steps

1. **CR1:** in a tab in your group, open ChatBroadcast at the same origin as Stage C. The unlock and the port grant should still be there.
   - **If it asks for the magic code or opens the picker:** record `needs user`, push, and keep polling.
2. **CR2: fresh boot.**
   - Send `{"cmd":"reboot","hard":true}` through the app's own link (`bboxLink.js` `reboot({hard:true})`) from the DevTools console, without editing any code.
   - **If you can't reach it:** close the tab, run `mpremote connect /dev/cu.usbmodem3101 resume reset`, and reopen the tab within 5 s.
   - **Record** "hard reset" and whether your tab got the port back. If another tab got it, record that and stop C-R.
3. **CR3:** within 60 s of the first heartbeat, send `glow_shake` to both wands the normal way in the app. This is the first distribute since boot.
   - **Record:**
     - snapshots, console and both wand logs, as in C2;
     - the time of any "Lost" toast;
     - the longest heartbeat gap;
     - the NO_MEM lines, if the console shows them.
4. **CR4: if the "Lost" toast appears**, run in order:
   1. **C3:** X, then Esc, then a click outside, with a snapshot and the console lines after each;
   2. **C5:** in-page Connect. Record any InvalidStateError, whether the picker opens (press Esc if it does), and whether heartbeats arrive while Connect shows;
   3. **C6:** reload, then hard reload, then `chrome://device-log`;
   4. **C7:** close the tab, then run lsof 3 times, 5 s apart.
5. **CR5: if there's no "Lost" toast,** repeat CR2–CR3, up to 3 fresh boots in all. If none of the 3 hangs, record `hang not reproduced in the app`.

### Then M1: H2a measurement (terminal; only with your tab closed and lsof showing 3101 free)

- **Method:** the one in `d1_verify_mem.txt` (largest free block, free and minimum), read only after the step named.
- **Three fresh boots** (`mpremote connect /dev/cu.usbmodem3101 resume reset`), with a separate reading on each:
  - **(a)** after boot, no distribute;
  - **(b)** after a failed first distribute with `drive_hb` (the earlier A1 sequence);
  - **(c)** after a failed first distribute followed by a clean re-run.
- **Record** the NO_MEM count for each distribute.
- **Don't change any code.**

### Then

- Push with a `## C-R and M1` section in PROGRESS.md, using hypothesis IDs.
- Keep polling for `RETEST READY`.

## Entry 1 (2026-12-05 13:20 UTC)
- **Status:** no change. Run the v3 sequence (S, P, C, A, End).
- **Retest coming:** once the fix branches are ready, an entry here will say `RETEST READY` and name the retest prompt's path on this branch. Until then, after End, keep polling as your prompt says.

## Entry 8 (2026-12-06 UTC)
- **Prompt revised to v2:** `mpy-and-browser-prompt.md` now runs repeated trials with a clean start each time, rotating three silent test games.
  - **Issue 2:** 20 terminal trials, then 10 in the app.
  - **Issue 3:** 10 unplug trials.
  - **Issue 5 (tabs; was mislabelled issue 1):** 10 unplug trials, plus 2 observation-only trials with two visible windows.
  - **Busy messages:** 3 trials each.
- **Failed trials are recorded, not stops.**
- **Pushes:** after Part 1, then again after Part 2.

## Entry 9 (2026-12-06 UTC)
- **Correction from the user: issue 1 never involved multiple tabs.**
  - **Issue 1 (open, not fixed):** after a reload, the app shows "disconnected" while the dev-mode serial view shows Dial heartbeats. Connect then fails with a false "not a teacher hub". Replugging into the same port doesn't help; only Cmd-Shift-R does.
  - **What the app must do:** detect a connected device and match its state, after an unplug and replug or after plugging in from a bad state.
- **New issue 5 (low priority):** a second or hidden app tab or window takes the port.
  - **Covers:** every tab or window finding and fix so far:
    - bench tests D2 and D2' (`DETERMINATION.md`);
    - the `PROGRESS.md` C-R tab note;
    - commit 134054d9 on `fix-port-busy`;
    - prompt checks B2 and B3.
  - **Note:** `Bag3/Code/known_issues/2026-12-06-hidden-tab-takes-hub-port.md`.
- **Where the drift happened:**
  - 12-05 ~16:20 UTC, when the coordinator ranked "second tab + hang" as issue 1's lead cause;
  - then the D2/D2' design (17:33–18:05), which tested that cause.
- **Part 2 of `mpy-and-browser-prompt.md` is on hold** until the real issue 1 has a fix and a test.

## Entry 10 (2026-12-06 UTC)
- **Issue 1 plan written:** `issue1-plan.md`. Part 2 of `mpy-and-browser-prompt.md` is dropped (issue 5 is low priority); its B1 check moves to the issue 1 test as H7.
- **Cause, from the code:** the page can hold the port open while the UI says idle or lost (the reboot timer sets lost without closing; a reload restore can race a Connect), heartbeats then don't promote, and Connect into the held port fails with "Couldn't find the teacher hub".
- **Fix:** a cloud sub-session writes it on `fix-hub-state`, from `test-sendhang-1205`.
- **Hardware test:** A/B per forced state (2 baseline trials, 10 on the fix). Its prompt follows once the fix is pushed.

## Entry 11 (2026-12-06 UTC)
- **Correction from the user:** issue 1 appeared only after a refresh or navigating away from a page hung on a send (issues 2 and 3). Unplugging never caused it; a same-port replug didn't fix it; a different port did, twice.
- **Plan revised (`issue1-plan.md`):**
  - unplug tests cut to a short regression check;
  - the main test is now a reload during Sending;
  - two candidate explanations: A, the new page holds the port; B, the hung page's hold outlives the reload.
- **New prompt, `issue1-repro-prompt.md` (R):** reproduce on the demo build (Live_Page 5383fe01) with the Dial on its pre-`.mpy` files; 10 reload and 3 navigate-away trials; record which state the new page is in. It runs now and needs no fix.
- **Fix session:** F5 and F6 go in a separate commit; F8 (release on `pagehide`) waits for R.

## Entry 12 (2026-12-06 UTC)
- **Fix pushed:** `fix-hub-state` a20d7e2c.
  - 019502e2 has F1–F4 and F7; a20d7e2c adds F5/F6 on their own, so it can be dropped.
  - Node: `hub_state_test` 25/25 (the baseline fails 15); the other 13 ChatBroadcast node tests pass (147).
  - Coordinator review of the diff: matches the plan; no change requested.
- **Fix-test prompt:** `issue1-fix-prompt.md` (H3, H1, H7, U). It runs right after R in the same sitting, unless R shows candidate B; then it stops after R.

## Entry 13 (2026-12-06 UTC)
- **From the user:** there is only ever one tab; it was refreshed in place. A refresh of a healthy tab reliably gets the right state. The bad state followed only a refresh of a tab stalled on "Send to devices". The user's lead suspicion is B: the stalled send left the port held through the refresh.
- **Plan and prompts reworded** ("the refreshed tab", not "new page"); B is listed first.
- **R gains:**
  - 2 healthy-refresh controls;
  - the serial view, console and `lsof` saved just before each refresh (the refresh wipes them);
  - `lsof` 1 s after the refresh;
  - in the bad state, a 90 s wait with no clicks, to see whether the hold times out by itself.
- **F8 (for B) requested** from the fix session on its own commit. It aborts queued writes and closes the port on `pagehide` and in every close path. The fix prompt tests it only if R shows B.

## Entry 14 (2026-12-06 UTC)
- **F8 pushed:** `fix-hub-state` 3cc36250, one commit after a20d7e2c, `serialAdapter.js` only.
  - **What it does:** on `pagehide`, aborts the writer, cancels the reader, releases both locks and closes the port. Every close path aborts the writer, with the wait capped at 500 ms.
  - **Tests:** the new `port_release_test` passes 5/5, and 4 of 5 fail on a20d7e2c. `hub_state_test` passes 25/25; the other node tests pass (147).
  - **Coordinator review:** no change requested.
- **Not verified:** whether Chrome's abort discards an in-flight write as well as queued data. Only the hardware test can show it.
- **Fix prompt:** now names 3cc36250 as the F8 build. Both prompts are ready to run in one sitting.

## Entry 15 (2026-12-06 UTC)
- **Rule from the user (stated before, and lost by the coordinator):** the wands are visually identical and unmarked, and the user can't tell them apart. Test with whichever devices are plugged in, identified only by port. The fixes must work with any wand and any teacher hub, so a test plan never names a MAC. A MAC may be recorded from a log in a report, never used to pick a device or written into steps.
- **Prompts rewritten to match:** R and the fix prompt name ports only (`HUB`, `W1`, `W2`) and work with a Dial or a Box. The plan no longer refers to the Part 1 backup.
- **New forced-stall test, S:** `fixtures/stall_hub.py` (test only, no radio) runs on whichever wand is on `W1`. It announces itself as a teacher hub, sends heartbeats and never reads its input, so a send stalls every time. R runs it first (5 trials, demo build); the fix prompt runs it on the fix (10 trials). The wand's own `/main.py` is backed up and restored.
- **Not verified:** that an unread input on the wand stalls the app's writes. R's first S trials show it; after 2 trials that don't stall, R skips S.
- **`mpy-and-browser-prompt.md`** names MACs and fixed ports; it is superseded and not to be run as written.

## Entry 16 (2026-12-06 UTC)
- **The user asked for the device rule in the project instructions.** Added to `AGENTS.md` (Hardware Testing Rules), `Bag3/Code/HARDWARE_PROTOCOL.md` (after hard rule 1) and the `bag3-hardware-protocol` skill:
  - work on whatever is plugged in; no task or test is tied to a particular unit;
  - never choose a device by MAC or write one into a plan, prompt or user-facing step; agent-only records may hold MACs;
  - the user names physical ports; the agent maps them to device names;
  - to agree on one device, light its LEDs, matrix or screen, or sound its buzzer.
- **R** now asks for the physical port.

## Entry 17 (2026-12-06 UTC)
- **Correction: the unlock already survives a reload in the same tab.** `auth.js` keeps the code in `sessionStorage` (8b19ee1b), and `app.js` awaits the key fetch before `initAuthModal()`, so there is no race. This is in every build under test: demo 5383fe01, `test-sendhang-1205`, a20d7e2c and 3cc36250.
- **Hardware evidence (12-05):** `CR_stage.txt` lines 38–39, `S3_S4.txt` line 9 and `PROGRESS.md` line 99 show reload and Cmd-Shift-R kept the unlock and reopened the port with no picker.
- **It still asks when:** a new tab opens (`DETERMINATION.md` line 51), or the encrypted-key fetch fails.
- **No code change made.** The note "the unlock doesn't survive a reload" in `mpy-and-browser-prompt.md` was wrong; that prompt is superseded.

## Entry 18 (2026-12-06 UTC)
- **User:** 20 minutes, one or two clicks. Split the tests and keep the long ones for an extended session. Record every failure a teacher would meet; no "only the first time, so OK".
- **Quick test Q added:** `issue1-quick-prompt.md`.
  - **User actions:** one unlock and one Connect.
  - **Both builds on one origin** (`../sp-serve` with `demo` and `fix` symlinks, served with no-store on a fresh port), so the unlock and the port grant carry across.
  - **Trials:** 3 on the demo build and 5 on the fix (3cc36250, which includes F1–F8), refreshing at 2, 5 and 10 s after the send click. Then H1 if time allows.
  - **In the bad state,** a scripted wait, then a clean reload. A real Connect is used only on the fix build, at most once.
- **The failure rule** is in all three prompts.
- **S is on hold:** I designed it wrongly. The app's JSON upload times out after 5 s per step (`STEP_TIMEOUT_MS`), so a stand-in that never reads gives a quick error, not a hang. It also printed its identity only at boot.
- **R, H3, H7, U and the a20d7e2c comparison** are kept for the extended session.
