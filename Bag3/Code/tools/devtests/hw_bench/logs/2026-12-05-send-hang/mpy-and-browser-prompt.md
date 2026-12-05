# Dial .mpy install, then a browser check of the app fixes (hardware agent prompt)

You are a hardware TEST agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly. In particular, never use `mpremote ... reset` or `resume reset` on UiFlow devices (Dial, Stick, Paper, Capsule). To reboot the Dial, send `{"cmd":"reboot","hard":true,"id":1}` over its JSON link, as in MEMDIAG.md.

**Goal:** run Part 1, then Part 2, then write one report.
- **You don't:** edit repo code, debug, or retry a step more than once.
- **On anything unexpected:** stop and report.

**Sources (detached worktrees; don't change the user's checkout):**
- **Part 1:** `git worktree add --detach ../sp-mpy origin/fix-dial-mpy`
- **Part 2:** `git worktree add --detach ../sp-test origin/test-sendhang-1205`

**Devices:**
- **Dial:** 10:51:DB:56:00:4C on 3101.
- **Wands:**
  - 96:94 on 1101;
  - 36:F4 on 101 (NFC reader skipped by a temporary test-only change);
  - also B4:3A:45:8A:95:AC (no USB needed).
- **Icon display:** A0:F2:62:86:87:48 (no USB needed).

**Ask the user once, at the start, all together:**
1. **Confirm** the ports.
2. **Say** whether a Broadcast Box is available. If one is, do Part 1b; otherwise skip it.
3. **Be nearby for Part 2:**
   - entering the magic code;
   - three Dial unplug/replug cycles;
   - three real Connect clicks.
   You never type the code.

## Part 1: Dial firmware as .mpy (terminal)
1. **Back up** the Dial's `/flash/*.py` to a scratch folder outside the repo, and record the hashes.
2. **Install** with the branch's own Dial install path, as `../sp-mpy/Bag3/Code/TeacherTools/BroadcastDial/README.md` describes. It installs `mpy/*.mpy` to `/flash/` and deletes each matching `/flash/<name>.py`. `boot.py` and `main.py` stay as they are.
   - **Note:** three modules (`code_sender`, `game_upload`, `station`) are newer on the branch than on the Dial. Record that they change.
3. **Verify:**
   - list `/flash`: no `.py` should remain for any installed `.mpy`;
   - hash every `.mpy` against `../sp-mpy`;
   - add a row to `Bag3/Code/DEVICE_VERSIONS.md` (MAC, branch, commit).
4. **First-send test,** 3 trials, as in MEMDIAG V3: a JSON-link hard reboot, the first heartbeat, a scan, 7 s, then distribute glow_shake to wands 96:94 and 36:F4.
   - **Record:**
     - NO_MEM count;
     - `dist_done` ok;
     - each wand's `pull` result;
     - largest heartbeat gap.
   - **Then:** one re-run.

**Part 1b (only if a Box is available):** first read `sys.implementation`. If it isn't MicroPython 1.27 on an ESP32-S3, stop Part 1b and report. Otherwise back up, install the Box `.mpy` files the same way (BroadcastBox README), and run 3 first-send trials. Record the same fields.

## Part 2: browser check of `test-sendhang-1205`
- **Serve** the app: `python3 -m http.server 8000` from the root of `../sp-test`.
- **Open** `http://localhost:8000/Bag3/Code/ChatBroadcast/` in your own Claude-in-Chrome tab group, and ask the user to unlock it.
- **Click** with DOM clicks and read with `javascript_tool`.
- **Ask the user** for a real click only where a step says "real".
- **For each step, record:**
  - the visible messages and toasts, verbatim;
  - the relevant console lines;
  - `lsof /dev/cu.usbmodem3101`.

**The checks:**
- **B0, normal send:**
  - the page title and header read "Playground Coder";
  - connect, scan, and send glow_shake to every device that has code for it.
  - **Expected:** every bar goes green on the first send after the Part 1 boot.
- **B1, the X during a drop (issue 3):**
  - start a send, then tell the user "unplug the Dial now" while the overlay shows Sending;
  - click the X.
  - **Expected:** the overlay closes, with no uncaught error.
  - **Then:** replug, reconnect, and repeat twice, closing with Esc and then with a click on the backdrop.
  - **If a send finishes before the unplug,** retry that one once.
- **B2, a hidden tab doesn't take the port (issue 1):**
  1. **Set up tab B:** open tab B in your group, unlock it, and connect it to the Dial with a real Connect.
  2. **Hide tab B:** make tab A the visible tab, so tab B is hidden. Tab A stays unconnected.
  3. **Unplug:** the user unplugs the Dial. Record tab B's state.
  4. **Replug:** the user replugs. Within 10 s, record:
     - `lsof`;
     - tab B's console;
     - **expected:** "tab is hidden — not reopening", and no holder.
  5. **Connect tab A:** a real Connect in tab A. **Expected:** live.
  6. **Show tab B** and record what it does.
- **B3, busy because of another tab:**
  - with tab A live, do a real Connect in tab B.
  - **Expected:** "The teacher hub is being used by another tab."
- **B4, busy because of another program:**
  1. **Free the port:** close tab B and disconnect tab A.
  2. **Hold the port:** hold 3101 with the passive-read method from MEMDIAG for 60 s.
  3. **Connect:** a real Connect in tab A. **Expected:** "The teacher hub's port is busy — another program may be using it."
  4. **Release:** stop the reader, then Connect again. **Expected:** live.
- **B5, names on screen:** list every message seen in Part 2 that names "ChatBroadcast", "Dial", "Box", "CrowPanel" or "Broadcast Device".

## Report
- **Where:** `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/MPY_BROWSER.md` on `hw-send-hang-1205`, with the raw logs.
- **Content:**
  - raw results only: a table per part;
  - one line per check (pass, fail, or not run, with the reason);
  - the commits of `../sp-mpy` and `../sp-test`.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Finish:** leave the Dial on the `.mpy` install, then commit, push, and reply with the hash.
