# Bug Review: check of Knowledge Sync

**Session:** Bug Review. **Asked by:** the coordinator session, for Jenn. Report only; nothing was fixed or copied.
**Commit read:** `claude/knowledge-sync` `ac047d24`, compared with design-2 `16d69238`. TeacherApp read at `claude/teacher-app` `28d4fb57`.
**Not used:** hardware, the AI service, the API key.

Labels: **REPRODUCED** = the real file was run off-device with stand-in hardware. **MODEL** = the size or timing was worked out, not measured on a board. **READ ONLY** = read in the code.
"New" = the sentence came with this branch. "Older" = it was already in design-2.
Paths start at `Bag3/Code/`; `kn/` is `ChatBroadcast/knowledge/`.

## 1. Merges: no corrected fact was lost

- **midDecember-additions** (merge `35ef22c6`): no conflicts. It touches no knowledge file.
- **upbeat-hopper** (merge `47b2b62a`): every line it added to `icon_display.md`, `game_patterns.md` and `platform.md` is in the merge, word for word.
- **`policy.md` and `troubleshooting.md`** (the two conflicts): read side by side. Hopper's facts are all there in design-2's "teacher hub" wording. One clause was left out on purpose: a wand tapping a Splat sticker (Splat tags are retired).
- **design-2's own lines:** seven are gone, all replaced by hopper's correction, including both false sentences ("Hold a card on the device to write it", "choose Share").

## 2. Facts that do not match the code

### Icon display, teacher hub

#### K1. HIGH. A display game that crashes right after it is sent stops the display completely
- **Text:** `kn/devices/icon_display.md:209-212`, "the panel clears and the display goes back to its green ready square". `kn/troubleshooting.md:94` says much the same. New.
- **Code:** `Stations/IconDisplay/main.py:709-716`, `main()`. After a send the display restarts and launches the new game *before* the loop that catches errors. `_run_games()` passes the error on, so `main.py` ends.
- **Seen:** the display goes dark or keeps its last picture. It ignores Start, tags and the corrected game until it is switched off and on. The sentence is true only for a game started by Start or a Play tag.
- **Trigger:** send a display game that uses an icon name the display does not have.
- **Smallest fix, text (Knowledge Sync):** "Right after a send, a mistake can leave the display dark and not answering: turn it off and on, then send the corrected game." Add a dark-panel row to the table.
- **Smallest fix, code (display firmware, no owner):** wrap that launch in `try/except`, as the wand does in `Wand Module/main.py:1157-1160`, `main()`.
- **REPRODUCED.**

#### K2. MEDIUM. The Dial's radio is on, not off, on its Text screen
- **Text:** `kn/troubleshooting.md:83`, "Text (Dial) | The radio is **off** on these screens". New.
- **Code:** `TeacherTools/BroadcastDial/BDialFirmware/station.py:250`, `go_text()` turns it off once; `bdial_server.py:772`, `_serve()` turns it on again in the same pass. The Dial's README says Text "serves".
- **Seen:** a teacher with red wifi bars is told to leave Text, which cannot help.
- **Smallest fix (Knowledge Sync):** delete "; Text (Dial)". **REPRODUCED.**

#### K3. MEDIUM. "No Game" never shows on the Dial
- **Text:** `kn/troubleshooting.md:82`, ""No Game" under Tags: no game has been sent yet". New; row SG-21 in the v2 review.
- **Code:** `bdial_server.py:672`, `_rebuild_entries()` always adds the wand's built-in games, so `has_games()` (line 716) is always true.
- **Seen:** a teacher who sent nothing sees Melody, Cooking and others, and may think the game arrived.
- **Smallest fix (Knowledge Sync):** "Tags always lists the wand's built-in games. If your game's name is not there, it was not sent." **REPRODUCED.**

#### K4. MEDIUM. A wand can send about 10 pixels to a display in one message, not 64
- **Text:** `kn/devices/icon_display.md:21`, "up to 64 pixels on a dark panel". Older.
- **Code:** 64 is only the display's limit (`Stations/IconDisplay/lib/display_station.py`, `_show()`). An ESP-NOW message holds 250 bytes, and 12 ordinary pixels make 267.
- **Seen:** a generated wand game draws a small picture and the display shows nothing. No error appears.
- **Smallest fix (Knowledge Sync):** "up to 9 pixels in one message; use an icon for anything bigger". **MODEL.**

#### Smaller ones
- **K5. LOW.** `kn/troubleshooting.md:84`: on the Box menu, "Sending 2/5" is replaced by "Pulled by N" as each wand finishes (`bbox_server.py`, `_on_menu_share_event()`), so the final count is often not seen. True on the Dial. Older. REPRODUCED.
- **K6. LOW.** `kn/troubleshooting.md:28-29`: after a send the app says "Sent!" and "Send it to devices now?" (`ChatBroadcast/index.html:457-464`), not "is on the teacher hub". New. READ ONLY.
- **K7. LOW.** `kn/devices/icon_display.md:210-211`: a running game that calls something with the wrong number of values also shows a red X (`Stations/IconDisplay/main.py`, `_run_games()`), not only one that cannot load. New. REPRODUCED.

**Checked and true:** all other Box and Dial screen names, menu names, beeps and battery colors; the app's button names; both complete display games and the Splat template (they pass the send checks and run on the real library); the drawing functions; the list of seven shapes the display lacks.

### Wand

*Being checked; added in the next push.*

## 3. Tests

*Running; added in the next push.*

## 4. Is it safe to copy into TeacherApp?

*Added in the next push.*
