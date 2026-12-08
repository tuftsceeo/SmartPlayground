# Issue 1 reproduction: reload after a hung send (hardware agent prompt, R)

> **Extended session only.** The 20-minute quick test is `issue1-quick-prompt.md`. **Its failure rule applies here in full:** every problem a teacher would meet is a failure, recorded verbatim, including first-time-only, self-recovering, known-issue and baseline failures. Never call one expected or acceptable.

You are a hardware TEST agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly.
- **Rebooting:** never use `mpremote ... reset` or `resume reset` on a Dial or Box. Reboot the teacher hub with `{"cmd":"reboot","hard":true,"id":1}` over its JSON link. XIAO wands may take a plain `mpremote connect <port> reset`.
- **You don't:** edit repo code, debug, or propose fixes. You write only logs and the report.

**Context (read `issue1-plan.md` in this folder on `Chat_to_Tap_Doggle`):**
- **The trigger:** issue 1 was seen only after a refresh (Cmd-Shift-R) or navigating away from a page hung on a send. Unplugging never caused it.
- **The signature:**
  - the badge says disconnected while the dev-mode serial view shows teacher hub heartbeats;
  - Connect then fails with "Couldn't find a Broadcast Device — check the cable.";
  - a same-port replug doesn't help;
  - a different port does.
- **The goal:** reproduce it under demo conditions and record which of two states the tab is in after its refresh (there is only ever one tab). Record facts only.

**Sources (detached worktrees; don't change the user's checkout):**
- **The app as at the demo:** `git worktree add --detach ../sp-demo 5383fe01`. Serve it with `python3 -m http.server 8000` from `../sp-demo`, and open `http://localhost:8000/Live_Page/ChatBroadcast/` in your own Claude-in-Chrome tab group. Turn on dev mode so the serial view shows.
- **Logs and report:** branch `hw-send-hang-1205`, folder `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/`, report `ISSUE1_REPRO.md`.

**Devices: whatever is plugged in, identified only by port.**
- **Never pick or name a device by MAC address.** The wands are visually identical and unmarked, and the fixes must work with any wand and any teacher hub. Read a MAC from a log only to record it in the report, never to choose a device or to write steps.
- **The teacher hub:** the Dial or Box on the physical port the user names. Map that port to its current device name yourself (HARDWARE_PROTOCOL.md) and call it `HUB` below.
- **Test wands:** every wand on the other ports, whichever ones they are. Call their ports `W1` and `W2`.
- **Games:** the three silent games in `fixtures/`, in rotation A, B, C.

**Ask the user once, at the start, all together:**
1. **Say** which physical port the teacher hub is on, and whether it is a Dial or a Box. The wands on the other ports are the test wands.
2. **Plan for about 60 min nearby.** They type the magic code whenever the page asks for it (you never type it). They make about 20 real Connect clicks, about 5 replugs and one port move.
3. **Read out the chooser:** the first time the port chooser is open, they read out (or screenshot) every entry exactly as shown. This is for a separate question about filtering the list.

## Step 1: S, a forced stall (5 trials, demo build) — ON HOLD, skip it
> **Skip S until the stand-in is redesigned.** The app waits at most 5 s for each upload reply (`STEP_TIMEOUT_MS`), so a stand-in that never reads gives a quick timeout, not a hang. It also prints its identity only at boot.

**Purpose:** force B's precondition every time, as follows. The app has data queued to a "teacher hub" that has stopped reading, and the tab is refreshed.
- **The stand-in:** one test wand (the one on `W1`, whichever it is) runs `fixtures/stall_hub.py`. It announces itself as a teacher hub and sends heartbeats, but never reads its USB input, so the app's upload stalls.
- **Setup, once:**
  1. **Back up** the wand's `/main.py` (a XIAO keeps its files at `/`, not `/flash`) and record its hash.
  2. **Install** `stall_hub.py` as `/main.py` in one `mpremote resume` call.
  3. **Reset** with a plain `mpremote connect <W1> reset`.
  4. **Check** that the log shows the identity line and a heartbeat, then close the terminal and confirm `lsof` on `W1` is empty.
- **Each trial:**
  1. **Open** the demo-build app fresh and unlocked, and install the `open()` hook.
  2. **Connect** with a real click, picking the `W1` port. Wait for "ready" (the stand-in's heartbeat should bring it).
  3. **Send** this trial's game. **Expected:** the overlay stays on Sending.
     - If it doesn't stall within 30 s, record that, and record whether the serial view shows the upload's TX lines completing.
     - After 2 trials that don't stall, skip the rest of S and say so.
  4. **Save the evidence the refresh wipes,** then Cmd-Shift-R. Read the state as in Step 3, steps 5–7 (including the 90 s wait), with `W1` in place of `HUB`.
     - **Different-port step:** move the wand to another free port.
  5. **Clean start:** plain-reset the wand on `W1` (or wherever it is now), and wait for its heartbeat in a terminal. Close the terminal and check that `lsof` is empty.
- **After S:** restore the wand's own `/main.py` from the backup, verify its hash, reset, and check for its normal idle heartbeat.

## Step 2: the teacher hub back on its pre-`.mpy` files (for the natural trials)
- **If it's a Dial on the `.mpy` install:**
  1. copy every `.py` from `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/` at `origin/fix-dial-mpy` that has an `.mpy` on the device, to `/flash/`, in one batched `mpremote resume` call;
  2. remove each matching `.mpy`;
  3. hash-check;
  4. reboot over the JSON link.
- **If it's a Box,** do the same from `BroadcastBox/BBoxFirmware/`.
- **Record** a `DEVICE_VERSIONS.md` row (the port's device MAC from its log, branch, commit, "`.py` for issue 1 reproduction").
- **Why:** compiling `.py` at boot is what brought back issue 2, so this restores demo-like conditions with the same code.

## Step 3: 2 control refreshes, 10 stalled-send refreshes, then 3 navigate-away trials
- **Controls first:** 2 trials of Cmd-Shift-R with the teacher hub "ready" and no send running. Record step 5. Expected (the user's report): the right state comes back.
Before each trial:
- **Clean start:**
  - plain-reset the test wands;
  - reboot the teacher hub over a terminal JSON link;
  - close the terminal link, then check that `lsof /dev/cu.<HUB>` is empty.
- **Open the app fresh,** unlocked.
- **Install the open() hook** in the page, and again after every reload:
  `const o=SerialPort.prototype.open; SerialPort.prototype.open=async function(...a){try{return await o.apply(this,a)}catch(e){console.warn('HOOK open failed', e.name, e.message); throw e}}`

**Each trial:**
1. **Connect** in the app (a real Connect if the chooser appears), wait for "ready", scan, then send this trial's game to the test wands.
2. **Save the evidence the refresh wipes,** just before the refresh: the full serial view text (the last 60 s at least, including any TX lines and whether the last write finished), the console, and `lsof /dev/cu.<HUB>`.
3. **Reload during Sending.** If the overlay hangs (still on Sending after 30 s, or X doesn't close it), press Cmd-Shift-R. If it hasn't hung by 10 s, press Cmd-Shift-R at 10 s anyway. Record which case it was.
   - **Navigate-away trials (3):** go to `about:blank` instead, then back to the app URL.
4. **Unlock:** if the lock screen shows, ask the user for the code. Record whether the unlock survived.
5. **Read the state, at 5 s and at 30 s after the page shows** (and `lsof` once more at 1 s, before unlocking):
   - the badge text;
   - the last 10 lines of the serial view (are there heartbeats?);
   - in the page: `(await navigator.serial.getPorts()).map(p => ({...p.getInfo(), readable: p.readable !== null, writable: p.writable !== null}))`;
   - `lsof /dev/cu.<HUB>`: which processes, and how many entries;
   - console lines with `restoreLinkAfterReload`, `reopenLastPort`, `HOOK`, `connect()` or `error`.
6. **Connect:** if the badge isn't "ready", one real Connect that picks the teacher hub. Record:
   - the overlay text, verbatim;
   - the `HOOK` line (error name and message);
   - the badge after 15 s.
7. **Only if step 6 failed (the bad state):**
   0. **Wait and look:** with no clicks, record `lsof` and the badge every 15 s for 90 s (does the hold time out by itself?), then one Connect.
   1. **Same port:** the user unplugs the teacher hub and plugs it back into `HUB`. Wait 15 s, then one Connect. Record as in step 6, plus `lsof`.
   2. **Different port, on the first bad trial only:** the user unplugs the wand on `W2` and plugs the teacher hub in there. One Connect; record. Then put both back.
   3. **Clean reload:** with no send running, Cmd-Shift-R, unlock, one Connect. Record.
8. **Pause** 20 s.

**Per trial, record:**
- the game;
- whether it hung;
- reload or navigate;
- whether the unlock survived;
- the saved pre-refresh evidence (step 2);
- the step 5 readings at 1 s, 5 s and 30 s;
- the step 6 result;
- each step 7 result.

**Stop and report only** if:
- the teacher hub is silent 40 s after a reboot;
- or a port stays held (`lsof`) after the user replugs **and** a clean reload;
- or the user says stop.

## Step 4: put the teacher hub back
- **Reinstall** the `.mpy` files from `origin/fix-dial-mpy` (the Dial or Box README, whichever it is), as that README describes (the `.py` of each installed `.mpy` is removed).
- **Verify** the hashes.
- **Record** a `DEVICE_VERSIONS.md` row.

## Report (`ISSUE1_REPRO.md`)
- **A table per step,** one row per trial, with the fields above.
- **Tallies:**
  - trials that reached the signature;
  - trials where the refreshed tab's port showed `readable: true`;
  - trials where `lsof` showed the port held before the refresh tab had opened it, and how long the hold lasted;
  - trials where Connect failed, by error name;
  - same-port replug: recovered or not;
  - different port: recovered or not;
  - clean reload: recovered or not.
- **The chooser entries,** verbatim.
- **Commits:** `../sp-demo` and the teacher hub firmware state in each step.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Finish:** commit, push to `hw-send-hang-1205`, and reply with the hash.
