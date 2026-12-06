# Issue 1 reproduction: reload after a hung send (hardware agent prompt, R)

You are a hardware TEST agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly.
- **Rebooting:** never use `mpremote ... reset` or `resume reset` on the Dial. Reboot it with `{"cmd":"reboot","hard":true,"id":1}` over its JSON link. The two XIAO wands may take a plain `mpremote connect <port> reset`.
- **You don't:** edit repo code, debug, or propose fixes. You write only logs and the report.

**Context (read `issue1-plan.md` in this folder on `Chat_to_Tap_Doggle`):**
- **The trigger:** issue 1 was seen only after a refresh (Cmd-Shift-R) or navigating away from a page hung on a send. Unplugging never caused it.
- **The signature:**
  - the badge says disconnected while the dev-mode serial view shows Dial heartbeats;
  - Connect then fails with "Couldn't find a Broadcast Device — check the cable.";
  - a same-port replug doesn't help;
  - a different port does.
- **The goal:** reproduce it under demo conditions and record which of two states the tab is in after its refresh (there is only ever one tab). Record facts only.

**Sources (detached worktrees; don't change the user's checkout):**
- **The app as at the demo:** `git worktree add --detach ../sp-demo 5383fe01`. Serve it with `python3 -m http.server 8000` from `../sp-demo`, and open `http://localhost:8000/Live_Page/ChatBroadcast/` in your own Claude-in-Chrome tab group. Turn on dev mode so the serial view shows.
- **Logs and report:** branch `hw-send-hang-1205`, folder `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/`, report `ISSUE1_REPRO.md`.

**Devices:**
- **Dial:** 10:51:DB:56:00:4C on 3101.
- **Wands:**
  - 96:94 on 1101;
  - 36:F4 on 101.
- **Games:** the three silent games in `fixtures/`, in rotation A, B, C.

**Ask the user once, at the start, all together:**
1. **Confirm** the ports.
2. **Plan for about 60 min nearby.** They type the magic code whenever the page asks for it (you never type it). They make about 20 real Connect clicks, about 5 replugs and one port move.
3. **Read out the chooser:** the first time the port chooser is open, they read out (or screenshot) every entry exactly as shown. This is for a separate question about filtering the list.

## Step 1: the Dial back on its demo firmware
1. **Restore** the 23 `.py` files from the Part 1 backup (the scratch folder outside the repo) to `/flash/` in one batched `mpremote resume` call.
2. **Remove** each matching `.mpy`.
3. **Verify:** hash every restored file against the backup's listing (`MP_dial_pre_listing.txt`).
4. **Reboot** over the JSON link and wait for a heartbeat.
5. **Record** a `DEVICE_VERSIONS.md` row ("backup restored for issue 1 reproduction").

## Step 2: 2 control refreshes, 10 stalled-send refreshes, then 3 navigate-away trials
- **Controls first:** 2 trials of Cmd-Shift-R with the Dial "ready" and no send running. Record step 5. Expected (the user's report): the right state comes back.
Before each trial:
- **Clean start:**
  - reset both wands;
  - reboot the Dial over a terminal JSON link;
  - close the terminal link, then check that `lsof /dev/cu.usbmodem3101` is empty.
- **Open the app fresh,** unlocked.
- **Install the open() hook** in the page, and again after every reload:
  `const o=SerialPort.prototype.open; SerialPort.prototype.open=async function(...a){try{return await o.apply(this,a)}catch(e){console.warn('HOOK open failed', e.name, e.message); throw e}}`

**Each trial:**
1. **Connect** in the app (a real Connect if the chooser appears), wait for "ready", scan, then send this trial's game to both wands.
2. **Save the evidence the refresh wipes,** just before the refresh: the full serial view text (the last 60 s at least, including any TX lines and whether the last write finished), the console, and `lsof /dev/cu.usbmodem3101`.
3. **Reload during Sending.** If the overlay hangs (still on Sending after 30 s, or X doesn't close it), press Cmd-Shift-R. If it hasn't hung by 10 s, press Cmd-Shift-R at 10 s anyway. Record which case it was.
   - **Navigate-away trials (3):** go to `about:blank` instead, then back to the app URL.
4. **Unlock:** if the lock screen shows, ask the user for the code. Record whether the unlock survived.
5. **Read the state, at 5 s and at 30 s after the page shows** (and `lsof` once more at 1 s, before unlocking):
   - the badge text;
   - the last 10 lines of the serial view (are there heartbeats?);
   - in the page: `(await navigator.serial.getPorts()).map(p => ({...p.getInfo(), readable: p.readable !== null, writable: p.writable !== null}))`;
   - `lsof /dev/cu.usbmodem3101`: which processes, and how many entries;
   - console lines with `restoreLinkAfterReload`, `reopenLastPort`, `HOOK`, `connect()` or `error`.
6. **Connect:** if the badge isn't "ready", one real Connect that picks the Dial. Record:
   - the overlay text, verbatim;
   - the `HOOK` line (error name and message);
   - the badge after 15 s.
7. **Only if step 6 failed (the bad state):**
   0. **Wait and look:** with no clicks, record `lsof` and the badge every 15 s for 90 s (does the hold time out by itself?), then one Connect.
   1. **Same port:** the user unplugs the Dial and plugs it back into 3101. Wait 15 s, then one Connect. Record as in step 6, plus `lsof`.
   2. **Different port, on the first bad trial only:** the user unplugs wand 96:94 from 1101 and plugs the Dial in there. One Connect; record. Then move the Dial back to 3101 and the wand to 1101.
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
- the Dial is silent 40 s after a reboot;
- or a port stays held (`lsof`) after the user replugs **and** a clean reload;
- or the user says stop.

## Step 3: put the Dial back
- **Reinstall** the `.mpy` files from `origin/fix-dial-mpy` exactly as in Part 1.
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
- **Commits:** `../sp-demo` and the Dial firmware state in each step.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Finish:** commit, push to `hw-send-hang-1205`, and reply with the hash.
