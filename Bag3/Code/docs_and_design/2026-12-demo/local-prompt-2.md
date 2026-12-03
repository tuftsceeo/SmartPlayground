# Local prompt 2: deploy the demo work and test it

Paste everything in the block into the local hardware agent (or a new local session).

```text
Oversight, demo prep part 2 (local). Pull the latest branch demo-12-2; it is the code source. Record results in joint-hw-run results.md as before (one row per step: PASS/FAIL, evidence, log). Load the bag3-hardware-protocol skill. Don't edit code. Use whatever devices the user has; don't ask for a specific one. Ask before any step that plays a sound. Copy only files that differ from the device (hash check), never tests/ or tools/.

1. Controllers (hash-diff the whole firmware folder against the device, copy what differs, reset, check boot log + identify + one scan):
   - Regular Dial and emulator Dial: Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/ (new: tag_cmds.py; changed: station.py, bdial_server.py, fleet.py, game_upload.py).
   - Box: Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/ (new: tag_cmds.py, splat_label.py; changed: bbox_server.py, bbox_ui.py, fleet.py). The menu now says "Utilities".
   - If raw REPL fails on a Dial: ask the user to replug, then copy straight after the fresh boot.
2. Paper remote (M5Paper, UIFlow2): copy main.py, ui.py, espnow_manager.py and the new remote_games.py from "Bag3/Code/TeacherTools/M5Paper Remote/" (quote the path) to /flash/. Reset; check it boots and its screen works.
3. Splat companions (XIAO): hash-diff Bag3/Code/SplatCompanions/ (main.py changed) on each one the user plugs in; copy what differs.
4. M5 Capsule companions (2). Before copying anything, ask the user to confirm: (a) nothing is wired to G3 or G14 on the Capsule (the firmware drives them low at boot); (b) the Capsule runs MicroPython v1.28.0 ESP32_GENERIC_S3; if not, stop and ask the user before flashing MicroPython. Then copy main.py, jumpin.py, stubs.py, mini_splat.py, lib/ to /lib, capsule_boot.py AS /boot.py, and a /hubtype.txt containing only "splat_capsule". Reset; check the boot log. Ask the user: does the LED (G21) show 3 colours in turn and then a dark gap? Does it stay on when unplugged from USB (power hold G46)? Pins are from docs, not checked on a device: report any that are wrong.
5. App (Claude in Chrome; the user starts `python3 -m http.server 8000` in the repo; open Bag3/Code/ChatBroadcast/index.html). On each controller:
   - Connect overlay: no Wand tile in simple mode.
   - Click the controller: 3 tiles (Games, Devices, Make tags).
   - Devices: every device listed under the right heading; companions show 3 dots and the circle icon; the Paper remote shows as R-xxxxxx.
   - Make tags: pick a game, tick 2 tags, write them (the user taps blank tags; on the emulator Dial the user taps a wand on the Dial). Read one back (Box Utilities -> Read Card or a wand).
   - Paper remote: Push games with one game plus a typed name; the remote shows the buttons; a press starts that game on a nearby wand that has it.
   - Send dialog: only Mine is pre-ticked.
6. Demo games (Bag3/Code/DemoGames/, read its README for the files and cards of each): put each game on a controller the way you put the earlier test games on, make its cards with Make tags (step 5), distribute, and play each once with the user: hotpotato (wands), twodisplays (2 Icon Displays + wand), splatgame (wand + companions; cat sound: ask first), vote (wands + 1 Icon Display). Ask the user one question per game: "Did it work?"
After each numbered step give the user a 3-line report to forward to oversight (session_014nmW9kwgyGouF7rfbCkBXr; you may also send it with send_message). End the last one with the four headings.
```
