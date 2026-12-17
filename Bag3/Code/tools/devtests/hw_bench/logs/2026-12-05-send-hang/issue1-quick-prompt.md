# Issue 1 quick test: refresh during "Send to devices", demo build vs fix (hardware agent prompt, Q)

**Budget: 20 minutes. The user types the magic code once and makes one Connect click (a second only where this prompt says). Everything else is yours.** The longer tests (`issue1-repro-prompt.md`, `issue1-fix-prompt.md`) are reserved for an extended session; don't run them.

You are a hardware TEST agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Read AGENTS.md, load the bag3-hardware-protocol skill, and follow Bag3/Code/HARDWARE_PROTOCOL.md exactly.
- **Rebooting:** never use `mpremote ... reset` or `resume reset` on a Dial or Box.
- **Devices:** use whatever is plugged in, identified by physical port only. Never pick a device by MAC.
- **You don't:** edit repo code, debug, or propose fixes. You write only logs and the report.

## The failure rule (applies to every trial, both builds)
**These are non-technical teachers. Every problem a teacher would meet is a failure and goes in the report.**
- **There is no acceptable failure.** These are still failures, recorded in full:
  - one that happens only the first time, or only once;
  - one that recovers by itself;
  - one that matches a known issue;
  - one on the demo (baseline) build.
- **Never write** "expected", "acceptable", "benign", "flaky", "only the first time" or "known" about one, and never leave one out.
- **Record each one** with the build, trial, time and the text on screen, verbatim.
- **A user-path issue is any of these:**
  - **Text:** any error, warning, toast or overlay text the page shows.
  - **Badge:** not "ready" within 15 s while the teacher hub is plugged in and on.
  - **Interruptions:** the lock screen or the port chooser appears when the teacher didn't ask for it.
  - **Send:** the overlay sticks, or doesn't close on the first X or Esc.
  - **Recovery:** anything that needs a reload, replug, extra click or a wait over 15 s.
  - **Wording:** a word a teacher shouldn't see ("Dial", "Box", "Broadcast Device", "ChatBroadcast", "CrowPanel", "USB", "JTAG", "port", a raw error name).
  - **Console:** an uncaught error. List it too, marked "console only".

## Setup (yours, about 4 min; no user action)
1. **Worktrees** (detached; don't change the user's checkout):
   - `git fetch origin fix-hub-state`;
   - `git worktree add --detach ../sp-demo 5383fe01` (the demo build);
   - `git worktree add --detach ../sp-fix 3cc36250` (the fix, F1–F8).
2. **One origin for both builds,** so one unlock and one port grant carry across:
   - make `../sp-serve` holding the symlinks `demo -> ../sp-demo` and `fix -> ../sp-fix`;
   - from `../sp-serve`, serve with no caching on a port this Chrome has never used (8123 unless taken):
     ```bash
     python3 -c "import http.server as h
     class H(h.SimpleHTTPRequestHandler):
         def end_headers(s): s.send_header('Cache-Control','no-store'); super().end_headers()
     h.ThreadingHTTPServer(('127.0.0.1',8123),H).serve_forever()"
     ```
   - **The demo build:** `http://localhost:8123/demo/Live_Page/ChatBroadcast/`.
   - **The fix:** `http://localhost:8123/fix/Bag3/Code/ChatBroadcast/`.
3. **Ports:** ask the user one question, which physical port has the teacher hub.
   - **Map the ports yourself:** list `/dev/cu.usbmodem*`, and with the user's OK do a short passive read of each one. The teacher hub prints JSON heartbeat lines. Don't reset it. Call its port `HUB`.
   - **Wands:** the other ports hold wands. Leave them running; they are the send targets.
   - **Record** the teacher hub's identity line (device, version) as it is. Don't reflash anything.
   - **Before Chrome opens it:** `lsof` on `HUB` must be empty.
4. **The page:** open the demo build in one tab of your own Claude-in-Chrome group, and turn on dev mode.

## The user's part (about 1 min, at the start only)
**Ask in one message,** then wait for "go":
1. Type the magic code in the tab (you never type it).
2. Click **Connect** once, and in the chooser pick the entry you name for `HUB`. If the chooser entries' names don't tell `HUB` apart, ask them to read the entries out.
3. **Optional:** read out or screenshot every chooser entry exactly as shown (for the separate port-chooser question).

**After that,** they can leave, unless a trial on the fix build hits the bad state (step 5 below).

## Trials
**Before each trial:**
- the badge reads "ready";
- install the open() hook:
  `const o=SerialPort.prototype.open; SerialPort.prototype.open=async function(...a){try{return await o.apply(this,a)}catch(e){console.warn('HOOK open failed', e.name, e.message); throw e}}`;
- clear the console;
- load this trial's game from `fixtures/` (rotation A, B, C; all silent).

**Each trial:**
1. **Send to devices:** scan, choose every wand found, and send. Note the time of the click.
2. **Save the evidence the refresh wipes:** the serial view text, the console, and `lsof` on `HUB`.
3. **Refresh (Cmd-Shift-R) at this trial's offset after the send click,** while the overlay still shows Sending. If it has finished already, record that, and still refresh.
4. **Read the state, 1 s, 5 s, 15 s and 30 s after the page shows:**
   - the badge;
   - the overlay or toast text, verbatim;
   - whether the lock screen or chooser appeared;
   - the serial view's last 10 lines (heartbeats or not);
   - `(await navigator.serial.getPorts()).map(p => ({...p.getInfo(), readable: p.readable !== null, writable: p.writable !== null}))`;
   - `lsof` on `HUB` (process and entry count);
   - console lines with `restoreLinkAfterReload`, `reopenLastPort`, `adopted`, `still open`, `no-answer`, `HOOK` or `error`.
5. **If the badge isn't "ready" at 30 s (the bad state):**
   - **Wait and look:** `lsof` and the badge every 15 s for 60 s, with no clicks.
   - **Fix build only:** if the user is still nearby, ask for one real Connect click and record what they see, verbatim. That's their second click; use it at most once.
   - **Clean reload:** with no send running, Cmd-Shift-R, and record step 4 again.
   - **Still bad:** if it's still bad after the clean reload, stop the trials and report.

**Order and offsets:**
| # | Build | Refresh offset after the send click |
|---|---|---|
| Q1 | demo | 2 s |
| Q2 | demo | 5 s |
| Q3 | demo | 10 s |
| — | switch: go to the fix URL in the same tab, then read step 4 once (no lock screen or chooser expected) | |
| Q4 | fix | 2 s |
| Q5 | fix | 5 s |
| Q6 | fix | 10 s |
| Q7 | fix | 5 s |
| Q8 | fix | 10 s |

**If time remains (H1 on the fix, 2 trials, hands-free):** with the badge "ready", run the H1 hook from `issue1-fix-prompt.md` (one injected `bye`, then 25 s of dropped data), and read the badge at 20 s, 25 s and 35 s. Expected: "isn't answering" at about 20 s, then "ready" within 6 s of the drop ending, with no click.

## Report (`ISSUE1_QUICK.md`, branch `hw-send-hang-1205`, folder `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/`)
1. **Every user-path issue first,** one line each: build, trial, time, verbatim text. If there were none, say "none seen" and list what was checked.
2. **A table,** one row per trial, with every reading from step 4 and step 5.
3. **Tallies per build:**
   - trials that reached "ready" within 15 s with no clicks;
   - trials that reached the bad state;
   - trials with `readable: true` after the refresh;
   - trials where `lsof` showed a holder that wasn't the refreshed tab's Chrome;
   - `HOOK` errors, by name.
4. **Commits** (`../sp-demo`, `../sp-fix`), and the teacher hub's identity line.
5. **The chooser entries,** verbatim, if the user read them out.
6. **Not run,** with the reason.
- **Leave out:** hypotheses, fixes, the magic code, the user's email.
- **Finish:**
  - stop the server and remove `../sp-serve`;
  - commit, push, and reply with the hash.
