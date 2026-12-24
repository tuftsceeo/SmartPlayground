# Teacher App: plan (Stage 0)

**Status:** waiting for Jenn's OK. No app code changed. Based on code reading only; no hardware run.
**Base:** `origin/design-2` at `16d69238` (not moved).
**Paths used:** `Live_Page/WebApp2/` with its hub code `Live_Page/WebApp2/hubCode2/` (the only copy in the repo), `Bag3/Code/ChatBroadcast/`, `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/`, `.../BroadcastBox/BBoxFirmware/`, `Bag3/Code/Experiments/CrowPanel5_Display/`. ChatBroadcast has no README; I used `design-2-progress.md`.
**Goal, as Jenn confirmed:** combine WebApp2 and its hub (live control) with ChatBroadcast and the Dial, Box or CrowPanel (sending games). "Hub playground" is not a separate app, so the table is complete.

## 1. Controls

"Now" = works with Box and Dial firmware already on `design-2`. The CrowPanel does less: see section 3.

| WebApp2 control | Decision | Why, and hub firmware needed |
|---|---|---|
| Connect / Disconnect, connection warning, browser and permission pop-ups | **Merge** | 2.0 has these except the blocked-permission message, which I add. Now. |
| Pick a game and send it to play | **Keep**, as Start | `fleet.start`. It takes any game name, so built-in wand games work. Now. |
| Stop | **Keep** | `fleet.stop`. Now. |
| "To: All Wands" | **Change** to "All my devices", or chosen ones | WebApp2 broadcasts to every wand in range, other classrooms included. Box and Dial send to each scanned device. Now. |
| Ask Device Status; Devices list (battery, signal, last polled) | **Merge** into Devices | `fleet.scan`. I add "last seen". Now. |
| Tap a wand to find it | **Merge** | "Find Me" is there. `fleet.find`. Now. |
| 14 main games (Color Quest, Freeze Dance, Jump In, Cooking, Melody, Shake, Shake Rainbow, Rainbow, Jump, Sound, NFC Sound, both ice cream games, Gestures) | **Keep** | Built into Bag2 and Bag3 wands. |
| 7 newer games (Echo Beat, Move Mixer, Color Says, Picture Moves, Simon Stomp, Code Breakers, Host Pattern Stomp) | **Keep** when a device reports the game | Downloaded games, not built in, so the list comes from what devices report. |
| Jump In 1–5 | **Drop** | Bench tests, on Bag2 wands only. |
| "Try New Games" switch | **Drop** | The list shows only games the devices can run. |
| Game info (i) | **Merge** | One line under the chosen game. |
| Message history, message details, Send Again | **Change** to a "Last started" line with Start again | A chat-style log does not fit 2.0. Advanced mode keeps the full serial log. |
| Setup as Hub (loads hub firmware) | **Drop** | It installs the old hub code. Flasher does this job. |
| App version | **Merge** | Into the "..." menu. |

## 2. One hub connection

- **One `HubConnection` object** owns the port, link state, reconnecting and commands. Every screen subscribes to it; no screen opens a port. Today that logic is spread through `app.js`.
- **Transport underneath:** open, reopen, close, write, and "line received" / "closed" events. USB (`SerialAdapter`) is the only one built. Bluetooth can be a second one later without changing screens.
- **Fixes ported by hand from `fix-hub-state`:** hidden tab leaves the port alone, "being used by another tab", release on refresh, another device's unplug is ignored, replug gets fresh attempts, no port left open behind "Not connected".
- **Left out:** its "Playground Coder" title change.
- **esm.sh:** today `editor.js` imports it at startup, so a block stops the whole app. I will load it afterwards and fall back to a plain text box.

## 3. What each hub can do

| Hub | What the teacher sees |
|---|---|
| Box or Dial with device commands | Everything except the firmware items in section 6 |
| CrowPanel | Sending, scan and find work today. **Start and Stop do not:** it has them on its own screen but not as app commands. Play says so instead of failing |
| Box or Dial from before device commands | Play and Devices hidden, "Needs a firmware update" shown. Found by its `unknown_cmd` reply, because the reported version is always 0.1.0 |
| Old WebApp2 hub | It speaks a different language. Today the app opens the port but never identifies it. I will recognize it and say it needs WebApp2 or an update (question 2) |

## 4. Where live controls sit

- **A fourth tile, "Play", in the Teacher hub menu,** beside Games, Devices and Make tags. It is also offered after a send ("Sent! Play it now").
- **Play page:** choose a game (on the hub, or built in), choose who (starts on "All my devices"), then large **Start** and **Stop** buttons and a result such as "Started on 11 of 12".
- **Reuse:** the 2.0 overlay, device cards, buttons, toasts and characters. At phone width, Start and Stop stay at the bottom.
- **"Not assigned" devices can be chosen.** Bag2 wands always appear there because they do not report a classroom. Today the app cannot start them after a scan.
- **Unknown device types** show as "Unknown device" with Find Me only, and are never chosen automatically.

## 5. Bringing in `ed8c249c`

- **Cherry-pick that one commit** as the first step of stage 1. A trial merge had no conflicts.
- **It changes hub firmware, not the app:** Box, Dial, Emulated Tag Dial and CrowPanel files, plus two documents. That is outside my lane, so it needs your OK (question 3).
- **It does nothing until hubs are flashed.** Hubs without it refuse a no-wand game with `unknown_slug`; the app will say the hub needs an update.

## 6. Stage 3: devices claimed by another hub

- **Sending:** port the warning from `ccr/festive-fermi-l4u5h1` (app part only), with stronger wording: "This device may be in a different classroom."
- **Start, Stop and Find:** I can build the app side, but no firmware supports it yet. Claimed devices ignore messages labeled by another hub.
- **The CrowPanel gives no warning today.** It does not pass on which classroom a device belongs to, so every device looks "Not assigned", and its messages carry no classroom label, so claimed devices accept them. Until its firmware reports the classroom, I will show the warning for every device it finds.
- **Needs from others (Box and Dial):** the festive-fermi firmware change for sending, and a new "send without classroom label" option for start, stop and find. Until then these stay off, with the reason shown. An older hub ignores the option silently, so firmware must also announce that it has it.

## 7. Questions

1. **May the CrowPanel go without Start and Stop at first?** *Recommendation:* yes. They need a firmware change from someone else; the app will be ready for it.
2. **Must WebApp2's old hubs work in the new app,** or do their controls just move to the Dial, Box and CrowPanel? *Recommendation:* move the controls, show old hubs a clear message, and keep WebApp2 live for them.
3. **May I cherry-pick `ed8c249c`,** firmware files included? *Recommendation:* yes, unchanged.
4. **Is a Play tile the right place?** *Recommendation:* yes. The Devices page stays for looking and editing.
5. **Should Start reach "Not assigned" devices by default?** *Recommendation:* no. The teacher ticks them, because they could be a neighbor's Bag2 wands. For a Bag2-only class, one "Choose all" tick covers it.
6. **Are the dropped controls OK?** Jump In 1–5, the "Try New Games" switch and Setup as Hub. *Recommendation:* yes.
