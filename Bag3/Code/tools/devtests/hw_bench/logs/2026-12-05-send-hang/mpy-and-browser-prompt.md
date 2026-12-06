# Dial .mpy install, then repeated trials of issues 1–3 (hardware agent prompt, v2)

You are a hardware TEST agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly. In particular, never use `mpremote ... reset` or `resume reset` on UiFlow devices (Dial, Stick, Paper, Capsule). To reboot the Dial, send `{"cmd":"reboot","hard":true,"id":1}` over its JSON link, as in MEMDIAG.md. The two XIAO wands on USB may take a plain `mpremote connect <port> reset` (no `resume`).

> **Superseded 2026-12-06:** don't run this as written. It names devices by MAC and fixed port; test with whichever devices are plugged in, identified only by port (see `issue1-repro-prompt.md`).
>
> **Reclassified 2026-12-06:** issue 1 never involved multiple tabs. Every tab or window check here (B2, B3, the two-window trials) belongs to **issue 5**, which is low priority. See `Bag3/Code/known_issues/2026-12-06-hidden-tab-takes-hub-port.md`. This prompt has no test of the real issue 1 yet. Don't run it until the coordinator says so.

**Goal:** many trials of each failure path with a clean start each time, so the fixes are shown to hold in general, not once.
- **Counts:**
  - issue 2: 20 terminal trials, then 10 in the app;
  - issue 3: 10 unplug trials;
  - issue 5 (tabs, low priority): 10 unplug trials;
  - busy messages: 3 each.
- **A failed trial is a result, not a stop.** Record it and go on to the next trial.
- **Stop and report only** if a device stops answering (the Dial silent 40 s after a reboot), a port stays held after the user replugs, or the user says stop.
- **You don't:** edit repo code or debug. The only files you write are the test games, logs and the report under this log folder.

**Sources (detached worktrees; don't change the user's checkout):**
- **Part 1:** `git worktree add --detach ../sp-mpy origin/fix-dial-mpy`
- **Part 2:** `git worktree add --detach ../sp-test origin/test-sendhang-1205`
- **Logs and report:** branch `hw-send-hang-1205`, folder `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/`.

**Devices:**
- **Dial:** 10:51:DB:56:00:4C on 3101.
- **Wands:**
  - 96:94 on 1101;
  - 36:F4 on 101 (NFC reader skipped by a temporary test-only change);
  - B4:3A:45:8A:95:AC, no USB, Part 2 only.
- **Icon display:** A0:F2:62:86:87:48, no USB.

**Ask the user once, at the start, all together:**
1. **Confirm** the ports.
2. **Say** whether a Broadcast Box is available. If one is, do Part 1b; otherwise skip it.
3. **Plan around them:** Part 1 runs on its own (about 45 min). Part 2 needs them nearby for about 45 min: the magic code once, about 20 Dial unplug/replug cycles, and a few real Connect clicks. You never type the code.

## Part 0: three silent test games
- **Write** them to `fixtures/` in the log folder, same `play(nfc, leds, buz, accel, i2c, enow, batt=None)` shape as `C0_glow_shake_from_chat.py`:
  - **A:** `glow_shake` — copy `C0_glow_shake_from_chat.py` unchanged (about 1.8 KB);
  - **B:** `tap_color` — small: the button steps the LEDs through 4 colours;
  - **C:** `tilt_rainbow` — large: LED colour follows tilt from a 32-entry colour table. It must be at least 2× A's size in bytes, made of real code, not padding.
- **Silent:** none of them calls `buz` or anything that makes sound. Check with grep and record the result.
- **Rotation:** trials use A, B, C, A, B, C, … in order. Record which game each trial sent.

## Part 1: Dial firmware as .mpy, then 20 first-send trials (terminal)
1. **Back up** the Dial's `/flash/*.py` to a scratch folder outside the repo, and record the hashes.
2. **Install** with the branch's own Dial install path, as `../sp-mpy/Bag3/Code/TeacherTools/BroadcastDial/README.md` describes. It installs `mpy/*.mpy` to `/flash/` and deletes each matching `/flash/<name>.py`. `boot.py` and `main.py` stay as they are.
   - **Note:** three modules (`code_sender`, `game_upload`, `station`) are newer on the branch than on the Dial. Record that they change.
3. **Verify:**
   - list `/flash`: no `.py` should remain for any installed `.mpy`;
   - hash every `.mpy` against `../sp-mpy`;
   - add a row to `Bag3/Code/DEVICE_VERSIONS.md` (MAC, branch, commit).
4. **20 trials.** Each trial is a clean start:
   1. **Reset** both USB wands (plain `reset`) and wait for their idle heartbeat.
   2. **Reboot** the Dial over the JSON link; wait for the first heartbeat.
   3. **Settle** 10 s, then scan; wait 7 s.
   4. **Distribute** this trial's game (rotation) to 96:94 and 36:F4. Wait for `dist_done`, or 60 s.
   5. **Every 5th trial,** also send the next game in the rotation as a second send, and record it separately.
   6. **Pause** 20 s before the next trial.
   - **Record per trial:** game, NO_MEM count, `dist_done` ok, each wand's `pull` result, time to `dist_done`, largest heartbeat gap.
5. **Push early:** when Part 1 is done, write the Part 1 table to `MPY_BROWSER.md`, commit and push, then go on. The coordinator reviews it while Part 2 runs.

**Part 1b (only if a Box is available):** first read `sys.implementation`. If it isn't MicroPython 1.27 on an ESP32-S3, stop Part 1b and report. Otherwise back up, install the Box `.mpy` files the same way (BroadcastBox README), and run 10 trials as in step 4. Record the same fields.

## Part 2: the app fixes, repeated (browser)
- **Serve** the app: `python3 -m http.server 8000` from the root of `../sp-test`.
- **Open** `http://localhost:8000/Bag3/Code/ChatBroadcast/` in your own Claude-in-Chrome tab group, and ask the user to unlock it. Don't reload the page afterwards: the unlock doesn't survive a reload.
- **Load games** through the app's own open/load path. Setting its file input with a DataTransfer from `javascript_tool` is fine.
- **Click** with DOM clicks and read with `javascript_tool`. Ask the user for a real click only where a step says "real", or when a click opens the port chooser.
- **Before every trial:** `lsof /dev/cu.usbmodem3101` is as expected, the console is cleared, and you've paused 15 s.
- **For every trial, record:**
  - the game;
  - the visible messages and toasts, verbatim;
  - the relevant console lines, including any uncaught error;
  - `lsof` after the trial.

**B0, the first send through the app (issue 2), 10 trials, no user needed:**
- **Check once:** the page title and header read "Playground Coder".
- **Each trial:**
  1. disconnect in the app;
  2. reboot the Dial over a terminal JSON link (only once `lsof` shows 3101 free);
  3. reconnect in the app;
  4. scan, then send this trial's game (rotation) to every device that has code for it.
- **Expected:** every bar goes green on the first send.

**B1, the X during a drop (issue 3), 10 trials:**
- **Each trial:** start a send of this trial's game, then tell the user "unplug the Dial now" while the overlay shows Sending, then close the overlay.
- **Close methods:** rotate X, Esc, backdrop click.
- **Then:** the user replugs, and you reconnect.
- **Expected:** the overlay closes on the first try, with no uncaught error, and the reconnect goes live.
- **If the send finishes before the unplug,** mark it "missed" and redo that trial once.

**B2, a hidden tab doesn't take the port (issue 5, low priority; not issue 1), 10 trials:**
- **Each trial:**
  1. **Connect tab B:** tab B (unlocked once, at the start) is connected to the Dial. Use a real Connect if the chooser appears.
  2. **Hide tab B:** tab A, unconnected, is the visible tab in the same window.
  3. **Unplug:** the user unplugs the Dial. Record tab B's state.
  4. **Replug:** the user replugs. Within 10 s, record `lsof` and tab B's console.
     - **Expected:** "tab is hidden — not reopening", and no holder.
  5. **Connect tab A.** **Expected:** live.
  6. **Show tab B** and record what it does.
  7. **Reset for the next trial:** disconnect tab A.
- **Two extra trials, observation only:** the same, but tab B is in a second window that stays visible beside tab A's window. This is a known gap in the fix. Record what happens; it isn't a failure.

**B3, busy because of another tab (issue 5, low priority), 3 trials:**
- **Each trial:** with tab A live, do a real Connect in tab B.
- **Expected:** "The teacher hub is being used by another tab."

**B4, busy because of another program, 3 trials:**
1. **Free the port:** close tab B and disconnect tab A.
2. **Hold the port:** hold 3101 with the passive-read method from MEMDIAG for 60 s.
3. **Connect:** a real Connect in tab A. **Expected:** "The teacher hub's port is busy — another program may be using it."
4. **Release:** stop the reader, then Connect again. **Expected:** live.

**B5, names on screen:** list every message seen in Part 2 that names "ChatBroadcast", "Dial", "Box", "CrowPanel" or "Broadcast Device".

## Report
- **Where:** `MPY_BROWSER.md` in the log folder on `hw-send-hang-1205`, with the raw logs and `fixtures/`.
- **Content:**
  - raw results only: one table per part, one row per trial;
  - a tally per check (for example, B1: 9 pass, 1 fail, 0 missed), with each failure's trial number and log excerpt;
  - the commits of `../sp-mpy` and `../sp-test`.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Push** after Part 1, then again after Part 2.
- **Finish:** leave the Dial on the `.mpy` install, then commit, push, and reply with the hash.
