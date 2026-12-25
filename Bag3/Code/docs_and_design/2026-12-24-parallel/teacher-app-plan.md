# Teacher App: plan (Stage 0)

**Status:** Jenn asked for this to be built as a new app in its own folder (2026-12-25). Stages 1 and 2 are built in `Bag3/Code/TeacherApp/`, a copy of ChatBroadcast. ChatBroadcast, WebApp2 and `Live_Page` stay unchanged, and nothing is deleted. Stage 3 and in-app updating are not built. Progress and the full control check: [teacher-app.md](teacher-app.md).
**Bag3 only:** nothing is built or worded for Bag2 devices.
**Base:** `origin/design-2` at `16d69238` (not moved).
**Paths used:** `Live_Page/WebApp2/` with its hub code `Live_Page/WebApp2/hubCode2/` (the only copy in the repo), `Bag3/Code/ChatBroadcast/`, `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/`, `.../BroadcastBox/BBoxFirmware/`. ChatBroadcast has no README; I used `design-2-progress.md`.
**Goal:** bring WebApp2's live control into ChatBroadcast, working through the Dial or Box. "Hub playground" is not a separate app, so the table is complete.
**Scope set by Jenn, 2026-12-25:** no CrowPanel work (it has other issues), and no support for WebApp2's old hubs (none in the field, being replaced). Nothing in `Live_Page/WebApp2` is changed or deleted, and what ChatBroadcast already does with a CrowPanel is left as it is.
**Firm limit set by Jenn, 2026-12-25:** all control happens in the web app on the computer. The Dial and Box only pass commands on to the devices. No change to the Dial or Box screens or on-device controls, and neither becomes a game remote.

## 1. Controls

"Now" = works with Box and Dial firmware already on `design-2`.

| WebApp2 control | Decision | Why, and hub firmware needed |
|---|---|---|
| Connect / Disconnect, connection warning, browser and permission pop-ups | **Merge** | 2.0 has these except the blocked-permission message, which I add. Now. |
| Pick a game and send it to play | **Keep**, as Start | `fleet.start`. It takes any game name, so built-in wand games work. Now. |
| Stop | **Keep** | `fleet.stop`. Now. |
| "To: All Wands" | **Change** to "All my devices", or chosen ones | WebApp2 broadcasts to every wand in range, other classrooms included. Box and Dial send to each scanned device. Now. |
| Ask Device Status; Devices list (battery, signal, last polled) | **Merge** into Devices | `fleet.scan`. I add "last seen". Now. |
| Tap a wand to find it | **Merge** | "Find Me" is there. `fleet.find`. Now. |
| 14 main games (Color Quest, Freeze Dance, Jump In, Cooking, Melody, Shake, Shake Rainbow, Rainbow, Jump, Sound, NFC Sound, both ice cream games, Gestures) | **Keep** | Built into Bag3 wands. |
| 7 newer games (Echo Beat, Move Mixer, Color Says, Picture Moves, Simon Stomp, Code Breakers, Host Pattern Stomp) | **Keep** when a device reports the game | Downloaded games, not built in, so the list comes from what devices report. |
| Jump In 1–5 | **Drop** | Bench tests, not on Bag3 wands. |
| "Try New Games" switch | **Drop** | The list shows only games the devices can run. |
| Game info (i) | **Merge** | One line under the chosen game. |
| Message history, message details, Send Again | **Change** to a "Last started" line with Start again | A chat-style log does not fit 2.0. Advanced mode keeps the full serial log. |
| Setup as Hub (loads hub firmware) | **Drop** | It installs the old hub code. Updating a Box or Dial from the app is a separate idea: section 8. |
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
| Box or Dial from before device commands | The live control page and Devices hidden, "Needs a firmware update" shown. Found by its `unknown_cmd` reply, because the reported version is always 0.1.0 |

## 4. Where live controls sit

- **A "Play" button in the web app's Teacher hub menu,** beside Games, Devices and Make tags. After a send, the send page already has its own Start and Stop for that game, so no extra button was added.
- **It opens a page in the web app:** choose a game (on the hub, or built in), choose who (starts on "All my devices"), then large **Start** and **Stop** buttons and a result such as "Started on 11 of 12".
- **Reuse:** the 2.0 overlay, device cards, buttons, toasts and characters. At phone width, Start and Stop stay at the bottom.
- **"Not assigned" devices can be chosen.** These are devices no hub has claimed yet. They are never started unless the teacher ticks them. Today the app cannot start them after a scan.
- **Unknown device types** show as "Unknown device" with Find Me only, and are never chosen automatically.

## 5. Bringing in `ed8c249c`

- **Changed 2026-12-25:** the Hub Firmware session plans to bring it in on its own branch, so I will not cherry-pick it.
- **It changes hub firmware, not the app,** plus two documents. That is outside my lane.
- **It does nothing until hubs are flashed.** Hubs without it refuse a no-wand game with `unknown_slug`; the app will say the hub needs an update.

## 6. Stage 3: devices claimed by another hub

**May be dropped.** The coordinator reports that Jenn wants the app to control only the devices in the classroom. Waiting for Jenn to confirm; nothing here is built before that.

- **Sending:** port the warning from `ccr/festive-fermi-l4u5h1` (app part only), with stronger wording: "This device may be in a different classroom."
- **Start, Stop and Find:** I can build the app side, but no firmware supports it yet. Claimed devices ignore messages labeled by another hub.
- **Needs from others (Box and Dial):** the festive-fermi firmware change for sending, and a new "send without classroom label" option for start, stop and find. Until then these stay off, with the reason shown. An older hub ignores the option silently, so firmware must also announce that it has it.

## 7. Questions

1. *Settled:* no CrowPanel work.
2. *Settled:* no support for WebApp2's old hubs.
3. *Withdrawn:* Hub Firmware plans to bring in `ed8c249c`.
4. **Where in the web app do Start and Stop go?** Not decided yet. *Recommendation:* a "Play" button in the Teacher hub menu that opens a page with Start and Stop. The Devices page stays for looking and editing.
5. *Settled:* Start never reaches "Not assigned" devices by default. The teacher ticks them.
6. *Settled:* Jump In 1–5, "Try New Games" and Setup as Hub are not carried into the new app. They stay in WebApp2.
7. **Update hubs from inside the app?** Section 8. *Recommendation:* yes, Box and Dial only, as its own stage after live controls.

## 8. Idea: update a hub from inside the app

Jenn asked to consider this. Nothing is built yet.

- **Today:** Devices marks out-of-date wands and displays "Needs update" and links to Flasher. ChatBroadcast also has code that installs Box and Dial firmware (`installFirmware()` in `bboxDeviceLink.js`), but no button uses it.
- **Recommendation: Box and Dial first.** The hub is already plugged in, so the teacher would press "Update teacher hub" and wait. Keep the Flasher link for wands and displays: each needs its own cable, and Flasher already covers them.
- **Three things must come first:**
  1. **A real version number from the hub.** Every hub reports 0.1.0, so the app cannot tell which are out of date (Hub Firmware).
  2. **Removing old files during an install.** Hub Firmware plans compiled files. If the old source files stay, the hub keeps running the old firmware with no error.
  3. **A bench test,** including pulling the cable halfway through and updating again.
- **Also to settle:** which firmware version the live site hands out. The installer reads the firmware from folders beside the app, so those must be published with it.
