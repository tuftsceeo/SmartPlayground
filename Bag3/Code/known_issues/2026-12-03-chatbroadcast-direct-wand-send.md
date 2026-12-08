---
title: ChatBroadcast's direct-USB wand send is untested, wand-only, and drops other devices' files silently
date: 2026-12-03
status: open (code review only; decision 2026-12-03: hide the Wand connect option until verified on hardware, then bring it back)
devices: [Bag3 wand (XIAO ESP32-C6), Icon Display, Splat companion]
components: [ChatBroadcast connect overlay, wandDeviceLink.js, wandGameInstaller.js, app.js confirmSend]
code:
  - Bag3/Code/ChatBroadcast/js/device/wandDeviceLink.js
  - Bag3/Code/ChatBroadcast/js/device/wandGameInstaller.js
  - Bag3/Code/ChatBroadcast/js/app.js
  - Bag3/Code/ChatBroadcast/index.html
  - Bag3/Code/Wand Module/lib/game_store.py
  - Bag3/Code/Wand Module/lib/game_slots.py
open:
  - Hide the connect overlay's Wand option (user decision 2026-12-03); done 2026-12-03 (advanced mode only, demo-app branch).
  - Run the path on hardware before bringing it back.
  - A multi-device game sends only the wand file; the display and Splat files are dropped without a warning.
  - A direct upload is not recorded in game_slots, so a wand can hold more than 3 downloaded games.
  - No direct route exists for the Icon Display or the Splat companion.
keywords: [direct USB, wand connect, connect overlay, Wand tile, wandGameInstaller, wandDeviceLink, raw REPL, hubtype, game slots, icon display, splat companion]
---

# Direct-USB wand send in ChatBroadcast

## What it is
The connect overlay offers **Wand** beside Broadcast Box/Dial (`btn-connect-wand` in
`index.html`; `onConnect('wand')` in `app.js`). It opens the wand's USB port with
`WandDeviceLink`, which only listens: the wand's `identity` (sent once at boot) and `heartbeat`
messages. To send, `installGameOnWand()`:
1. breaks into the raw REPL;
2. checks that `hubtype.txt` says `wand` (otherwise "Not a wand");
3. writes `/games/<slug>.py` and calls `game_store.set_last_pulled(slug)` so the game starts on the
   next boot;
4. soft-resets and waits up to 25 s for any message from the wand.

## Found (code review, 2026-12-03; nothing run on hardware)
- **Wand code only.** If the game's main code isn't for the wand, `confirmSend()` refuses with
  "This game has no wand code…". If the game also has Icon Display or Splat files, only the wand
  file is sent: `extraFiles` is passed on only when the device isn't a wand, and the success toast
  says nothing about the dropped files.
- **No direct route to the Icon Display or Splat companion.** The overlay has no button for them,
  and the `hubtype.txt` check would refuse them anyway. They can be reached only through a Box or
  Dial.
- **3-game limit bypassed.** Radio downloads go through `game_slots.record()`, which keeps at most
  3 downloaded games (`MAX = 3`). A direct upload doesn't, so the wand lists every file in
  `/games`, and the next radio download trims the list back to 3.
- **Classroom claim bypassed.** Harmless for one wand on a cable.
- **Stale.** Last changed 2026-11-14 (`cb19272e`); comments still name `MockWand/` paths. Breaking
  into a running wand relies on the stdin drain fix
  ([2026-11-17-wand-ctrlc-stdin-full.md](2026-11-17-wand-ctrlc-stdin-full.md)), untested on this
  path.
- Not covered by the joint-plan hardware run
  (`docs_and_design/2026-12-joint/hardware-run-plan.md`).

## Decision (user, 2026-12-03)
Hide the Wand connect option for now. Bring it back once the path is verified on hardware; fix the
silent drop and the slot recording at that point.
