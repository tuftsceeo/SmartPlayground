# Bug Review: check of Knowledge Sync

**Session:** Bug Review. **Asked by:** the coordinator session, for Jenn. Report only; nothing was fixed or copied.
**Commit read:** `claude/knowledge-sync` `ac047d24`, compared with design-2 `16d69238`. TeacherApp read at `claude/teacher-app` `25816c12` (it moved three times during the check).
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

### Send check

#### K12. MEDIUM. A wand file marked as a display file is no longer refused
- **Code:** `ChatBroadcast/js/upload.js:82`, `validateGameSignature()`, with the new `altSignature` in `js/roles.js:66`. A display game may now take the wand's arguments, which is right for a display that reads the game's own tags. But every wand game has those arguments too. New.
- **Seen:** when the assistant puts the wrong device name on a wand file, the app now accepts it as the display game. It replaces the display file in the editor (`js/app.js:4155`) and can be sent. The display has no `leds` or `game_tags` module, so by reading it shows a red X and the game never starts. Before this branch the app refused the file.
- **Smallest fix (Knowledge Sync):** with the wand's arguments, refuse a display file that imports `leds` or `game_tags`. `codebreakers.py` imports neither, so it still passes.
- **REPRODUCED** for the check, by the repo's own `tools/devtests/chatbroadcast_flow.mjs` ("wand file is REJECTED as an icon file" passes on design-2 and fails here). READ ONLY for the display.

### Wand

#### K8. MEDIUM. The wand template puts tags on the teacher's list that the game does not use
- **Text:** `kn/devices/wand.md:67`, the comment `# add this game's own tags: _EXIT_TAGS | {"red", "blue"}` on the `COMMANDS` line. Older.
- **Code:** `ChatBroadcast/js/gameTags.js:48`, `topLevelAssignment()` does not skip comments, so `extractGameTags()` reads "red" and "blue" as tags. The apostrophe in "game's" also makes it read on into the lines below.
- **Seen:** a game whose only tag is "go" lists go, red, blue, stop, start_game and a whole sentence of code. From reading, that list feeds the tag count and the tags the hub offers to write. The game itself runs normally.
- **Trigger:** any generated game that keeps the template's comment.
- **Smallest fix (Knowledge Sync):** move the comment to its own line above `COMMANDS`. Safer as well (Teacher App): skip comments in `topLevelAssignment()`.
- **REPRODUCED** for the list; READ ONLY for the hub and the count.

#### K9. MEDIUM. Nothing warns against using a built-in game's name as a tag
- **Text:** `kn/platform.md:187-190`, "Tag values are short, lowercase, plain words". Older.
- **Code:** `Wand Module/lib/game_tags.py:22-56`, `EXIT_TAGS` holds plain words such as `jump`, `shake`, `rainbow`, `sound`, `melody` and `cooking`. The template leaves the game on any of them.
- **Seen:** in a "do the move on the tag" game, the Spin tag works and the Jump tag ends the game. From reading, the built-in Jump game then starts. The send checks let the game through.
- **Smallest fix (Knowledge Sync):** "Never use `stop` or a built-in game's name as a game's own tag: it ends the game. Add a prefix, such as `move_jump`." A send check would be safer.
- **REPRODUCED** for the game ending.

#### Smaller ones
- **K10. LOW.** `kn/platform.md`, "What the app refuses to send": a wand file with a variable named `splats` is also refused (`ChatBroadcast/js/splat/splatGameCheck.js:44`, `splatGameProblems()`), and the list does not say so. REPRODUCED.
- **K11. LOW.** `kn/platform.md:203-215`: the list of start pictures already taken leaves out five: STAR BLUE, PLAY CYAN, DANCER2 PINK, DANCER1 TEAL, MUSIC YELLOW. Also, Splat Piano does have a `GAME_ICON`, so "the examples' own code has no `GAME_ICON`" is not quite true. READ ONLY.

**Worth one check, not proven:** `kn/platform.md:68` offers `random` with no warning. As far as I know, MicroPython's `random` has no `shuffle`, `sample` or `choices`, but the practice window's Python does. If so, a game that shuffles turns works in practice and crashes on the wand. Check on a wand: `import random; print(hasattr(random, "shuffle"))`.

**Checked and true:** the wand template and the `game_patterns.md` loops I ran work on the real wand library with three pretend wands, including one that joins late. So do the lights calls that were run, the exit rules, the reserved message types, the 32,000-byte limit and the motion numbers.

**Their snippet test is kinder than a wand:** its pretend tag reader never fails and never returns an exit tag, its pretend radio does not check message length, and nothing checks the tag list. That is why K4, K8 and K9 pass it.

## 3. Tests

Same scripts on both commits, on copies outside the repo. All simulated.

| | design-2 `16d69238` | Knowledge Sync `ac047d24` |
|---|---|---|
| Pass | 32 | 35 (three new checks) |
| Fail | 5 | the same 5 |

- **Failed before the branch started:** `check_game_tags.py`, `sync_sources.py --check` (`cooking.py`, `game_tags.py`), and the old developer tests `icon_panel.mjs`, `chatbroadcast_flow.mjs` and `role_state.mjs`.
- **The branch's note says these five fail "with the same output". That is true for four.** `chatbroadcast_flow.mjs` has one more failing step than before: K12.
- **New checks:** `knowledge_snippets_test`, `pending_test` and `check_folder_notes.py` all pass. PENDING.md does not reach the prompt or CoderKit.
- **Not run:** `prompt_eval` (needs the API key), the screenshot tools, and the older device tests in `tools/devtests`.

## 4. Is it safe to copy into TeacherApp?

**Yes, once Knowledge Sync is merged. I tried it on a scratch copy; nothing was copied in the repo.** TeacherApp's `knowledge/`, `js/prompt/`, `js/roles.js` and `js/upload.js` are still identical to design-2's, so no edits would be lost. The merge has no conflicts, and TeacherApp's own `tools/copy_knowledge.py` copies 17 files. At `25816c12`, all 28 TeacherApp test scripts I ran pass with the copy applied.

**What needs a small change with it:**

1. **Simple mode's summary loses devices.** The brief now has its own Splats and Displays lines, but `briefSummary()` in `TeacherApp/js/app.js` reads only Wands and Extras. A game with only Splats and a display shows no "Devices" line. REPRODUCED. Fix (Teacher App): add `field.splats` and `field.displays` to that list. The branch's note has this as FR-06.
2. **`check_folder_notes.py` fails** with "TeacherApp: no CLAUDE.md". Fix: add a note, or a line in the script's `WAITING` list. The new `RuleBoard` and `SplatControlBar` folders will need the same.
3. **The tests do not come along.** `copy_knowledge.py` leaves out the new `pending_test.mjs`, `knowledge_snippets_test.mjs` and the new cases in `send_checks_test.mjs`. PENDING.md itself is copied, so TeacherApp would hold it with no test guarding it. It does not reach the prompt today.
4. **K12 comes along** with `js/upload.js` and `js/roles.js`. Fix it first.
5. **A display game that reads its own tags can now be sent, but fails in the practice window** (`Simulator/py/icon_host.py:317`). Already on the branch's list as DS-04.

**Order that avoids work twice:** fix K12 and the text errors on `claude/knowledge-sync`, merge it, run the copy step, then change `briefSummary()`.

## 5. Not checked

- Hardware, real chat replies, and a real MicroPython interpreter. The library ran in ordinary Python with stand-in hardware.
- One command by a helper was refused by this session's permission check, and was not retried. It would have downloaded MicroPython and run some extra test games through the send checks. That is why the `random` question is open.
- The Splat rows held for the new driver, the 79 files that mention Splat tags, and the built CoderKit files beyond their own tests.
- `claude/hub-firmware` got firmware commits during this check (tip `7f749e86`). I did not review them. They change the Dial's `bdial_server.py`, but not the functions behind K2 and K3.

## For Jenn

1. **Safe to merge after small fixes.** The merges lost nothing, and the branch's own tests pass.
2. **Fix first: K1.** If a new display game crashes right after it is sent, the display stops until it is switched off and on. The text says otherwise, and the real cure is a small display firmware fix that nobody owns.
3. **Fix first: K12.** The app no longer refuses a wand game marked as a display game.
4. **Copying into TeacherApp works**, with one small change so Simple mode still lists Splats and displays.
5. **One 10-second wand check:** does `random.shuffle` exist? If not, games that shuffle turns will crash on wands.
