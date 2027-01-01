# ChatBroadcast 2.0: design-2 progress

Resume point for the build. Plan: "ChatBroadcast 2.0 build plan" (held by Jenn, not in the repo).
Boards: private canvas. This repo is public, so board files and side-by-side pairs are never committed.

## Steps

| # | Step | Lane | Status | Hardware |
| --- | --- | --- | --- | --- |
| 1 | Base and screenshot tool | alone | done, merged | n/a |
| 2 | Home | A | done, merged | n/a |
| 3 | Workspace and chat | A | done, merged | not tested on hardware |
| 4 | Simulator | B | done, merged | n/a |
| 5 | Games | A | done, merged | n/a |
| 6 | Pop-ups without a device, no-code entry | A | done, merged | n/a |
| 7 | Send to hub | A | done, merged | not tested on hardware |
| 8 | Send to devices | A | done, merged | not tested on hardware |
| 9 | Teacher hub and Devices page | A | done, merged | not tested on hardware |
| 10 | Icons tab | C | done, merged | n/a |
| 11 | Code drawer, Advanced, Developer | after lanes | done, merged | logs not tested on hardware |
| 12 | Full check, no publishing | last | done, merged. Not tested on hardware | not tested on hardware |

## Decisions

- Board files and picture pairs stay out of git: the repo is public and the canvas is private. Character pictures do go in `assets/characters/`, because the app needs them.
- Lane branches stay local; only `design-2` is pushed.

- Character pictures become public with the first push of step 1. Jenn was told on Dec 23 and has not objected.
- When something is unclear: follow the artboard, then the plan, then today's behavior, and log the choice here. The plan's decided exceptions still beat the board.

Settled on Dec 22 (planning session):

- Home is "Home (splash), 2.0"; HomeAppText is not built.
- Start from scratch opens "New game, 2.0" ("Interview me") as a clean start. Example games button opens Example games; saved games opens My games.
- The Connected pill disconnects when clicked. The simulator/chat bar drags, with only a cursor change as marker.
- Teachers see "teacher hub", never Box or Dial. The button says "Send to teacher hub" for both.
- People can enter without the magic code, over the home page, with chat off.
- The Devices page combines "Send to devices: pick" with "Teacher hub games and usage". Make tags opens on the game just sent.
- Low priority, in the look that fits: code drawer, Advanced and Developer mode, full-wand slots.

Planning defaults, not picked by Jenn (she may change them):

- Text link under Unlock: "Continue without a code".
- "See the games" on the example games button.
- Start and Stop, status line, removing a display, all-devices button and paper remote sending work as today.

Step 1 choices:

- `css/tokens.css` is imported by `app.css`, not linked in `index.html`, because two test pages link only `app.css`.
- The logo's pixel face turns into a back arrow on hover, which keeps today's "way home" hint.
- One Connect pill size everywhere (16px side padding). Only the New game board draws 18px.
- "Open Saved" always shows in the workspace header, as on the board. It used to show only on a new game.
- Developer mode sits level with Advanced mode in the More menu, as drawn.
- The unused pictures (4 of 25) are kept in `assets/characters/`. Files are the originals, 5.9 MB in total, not shrunk.
- Steps 4 and 10 stay inside their own folders. Their additions to the comparison tool are applied by the orchestrator.

Step 2 choices:

- The device scene is drawn in CSS and inline SVG, as on the board, and is hidden from screen readers.
- Bug fixed so "Start from scratch" really opens fresh: a chat or interview answer still on its way is dropped when another game is opened or started (`js/app.js`, `cancelReply`). Before, the late answer landed in the new game.
- Narrow windows (not drawn): scene goes below the cards under 1044px, one column at 520px.

Step 10 choices (Icon Maker folder):

- The crayon tray always holds at least 12: the icon's own colors, then default crayons, then black (off). Each crayon is named by its color ("Use orange"); the off crayon says "Use black", as on the board.
- In the Icons tab, "Pixelation & segment colours" has a plain title and the More menu is its only switch, as drawn. On the Maker's own page the header still opens and closes it.
- "snaps to <color>" stays in the brush color pop-up though the board leaves it out, because it tells people the color will change.
- Bugs fixed: "Reset crop" failed in simple mode; Enter in the crop pop-up now applies once.
- On the Maker's own page the LED preview moves under the drawing below 860px wide. Its top bar is crowded below about 800px, as before.
- Drawing by touch-drag was not tested; that code is unchanged.

Step 3 choices:

- "Restart the teacher hub" shows only when the hub is stuck or silent (plan), though some boards draw it while connected.
- "Send to teacher hub" stays dashed and disabled until a hub is connected and there is a game (today's rule). Boards draw it both ways.
- The Simulation / Icons switch always shows, as drawn. Before, only for games with a display.
- Simple and Advanced mode now share one look for chat and title bar.
- Developer mode still shows in the More menu only in Advanced mode; the board shows it always. Decide in step 11.
- When a wand or other test device is connected directly, the send button keeps that device's name.
- Follow-up chips with "longer" or "more" get a plus icon, to match the More menu board.
- Chat now stays scrolled to its end when chips or the simulator load. Before, chips and last lines could be hidden.
- Narrow windows: chat minimum height 36% of the window; the "wand preview" placeholder is hidden there until there is a game.

Step 4 choices:

- "Click to Add Display" now shows for wand-only games in simple mode, as five Simulator boards draw it (the Workspace board does not). Before, only for display games.
- The sound button shows in simple mode, as drawn.
- Flip, Jump and Shake show only when the game uses them, as today. Boards always draw them.
- LED colors and tag order come from the running game, as today (see questions).
- All-devices view: each wand keeps its own tags and motion buttons, so cards are taller than drawn.
- Wand 4 has no drawn color; pink was used.
- A fully tilted wand slightly overlaps its neighbor; the boards' spacing was kept.
- Bug fixed: dragging to reorder wands got stuck.
- The Simulator loads pictures from `../ChatBroadcast/assets/characters/`, so the two folders must stay side by side.

Step 5 choices:

- "Send games to NFC Station" stays Advanced only, as today, though the My games board draws it.
- Card tints keep today's rule: a pale wash of the game's own LED color. A game with no icon gets the sky wash.
- Game detail keeps the NFC tags note, tag tray and sound button the board leaves out. Flip, Jump and Shake show only when the game uses them.
- The header stays put; title, search and filters scroll with the cards, as the boards are structured. Before, search and filters stayed too.
- Splat Piano's device line reads "Wand · Splat", as drawn.
- Wording left as it was: "Connect to the Device first" tooltip, "No saved games yet" when a search finds nothing, "needs 8 NFC tags — 8 nfc tags".

Step 6 choices:

- Without a code, the pop-up opens again for chat, Interview me, starter ideas, Fix it and the chat part of a remix. Typed text stays; nothing is sent by itself after unlocking.
- A game check that fails without a code shows the problem and "Fix it", and opens no pop-up.
- "Enter the magic code first." shows inside the magic code pop-up, not as a toast that would cover the link.
- Pop-ups now take the keyboard focus when they open and give it back when they close.
- All three "Are you sure?" questions use the drawn picture and side-by-side buttons, and hide the list behind them.
- "Unsaved changes" names the game, as today.
- Toast colors as drawn: mint for done, white for saved, light blue for busy, light orange for errors.
- "Sent! Hold a card on the device to write it." is styled but never shown, as today (see questions).
- Bugs fixed: the Icons tab closed itself when the simulator loaded late; a simulator pop-up could take the cursor from the magic code box.

Step 7 choices:

- Problems that stop a send show once, inside the pop-up, instead of also as a message at the bottom.
- Titles are "Sending…" and "Sent!", as drawn, so the game's name is no longer in them.
- Sending keeps today's close X, which the board leaves out. Closing does not stop the send (see questions).
- Connection messages say "teacher hub" where they said "Device".
- The game picture on Sending is the game's own; a game without one shows a dark tile.
- In small windows the pictures shrink so the buttons stay in view.

Step 8 choices:

- The device list keeps the status line and "Start on N / Stop on N", which the board leaves out, so it is 54px taller.
- "Find Me" stays on wands that need an update; the board leaves it out (see questions).
- "Needs a firmware update" is new. It opens from the "Needs update" mark on any device.
- That pop-up tells people what to pick in Flasher instead of saying it is already picked, because Flasher cannot do that until step 12. The link already carries `version` and `device`.
- Version and device names come from Flasher's own list (`Live_Page/Flasher/js/devices.js`). If it cannot load, that panel is left out. "Matches your Box" is left out because the app cannot know it.
- Which devices are too old to get games has not changed.
- Failure codes show as short sentences.
- Small windows: messages move beside or above the pop-up so they do not cover Send.

Step 9 choices:

- Refresh, Usage and Reset stats now show for everyone, as drawn. They were Advanced only (see questions).
- A written tag shows the drawn tick. How many times it was written is in the tooltip.
- The Devices page has no board. It uses the look of "games and usage" with step 8's device rows, a "Devices" title, and Refresh at the bottom.
- Make tags shows the freeze dance picture only for freeze dance. Other games get the wand-with-tags picture.
- If the teacher hub is unplugged while a page is open, the page says so and reloads when it is back. A waiting tag shows "Didn't work." with Try again.
- The open game row's arrow points up, as today; the board draws it down.
- On phones the menu tiles wrap and the tag choices use one column.
- The X in every pop-up's close button moved 1.5px to sit in the middle.

Step 10 page choices:

- The card fits the window. The board's content runs about 25px past its own window, so the bottom edge of the crayon box is cut off at 1440x900.
- The icon list follows the order in the game, with missing icons last.
- A game with no icons opens an empty grid. A drawing saved there is called `my_icon`, then `my_icon_2`.
- Save with nothing drawn says "Nothing to save yet. Draw or open an icon first.", also for a missing icon.
- "Saved" shows only when the icon was really kept.
- Narrow windows put the list above the editor and the card scrolls. On very short windows the chat box is reached by scrolling.

Unsaved icon warning (Jenn's answer to question 13):

- Uses the "Unsaved changes" pop-up. If the game is unsaved too, one pop-up covers both.
- "Unsaved" means the pixels differ from what was opened or saved. A photo opened but not changed does not count.
- Leaving a game with "Save & Continue" saves the icon and the game.
- Undo no longer reaches into the icon that was open before, also on the Icon Maker's own page.

Seen in step 10, not fixed (existing behavior):

- `tools/devtests/icon_panel.mjs` was already broken: it imports a file that does not exist.

Step 11 choices:

- No boards. The code drawer, logs and Advanced controls use the look of the other boards.
- In Advanced the wand is centered, and simulator pop-ups cover the whole preview, as in simple mode. A click on a tab under one closes it and opens the tab.
- The drawer stops above the logs. While the drawer is open the logs take at most 40% of the window, otherwise 65%.
- Escape does not close the drawer, as before. The header's More menu gives focus back to its button on Escape.
- On phones only the drawn devices shrink; pop-ups and the all-devices view keep their full size.
- Developer mode stays Advanced only, as today, though the menu board draws it for everyone.
- Removed `css/editor.css` and 11 icons that nothing uses.

Step 12, full check (nothing published):

- All 43 built boards were compared with the combined app, and 12 of them again after the fixes. All 26 app test scripts, the Simulator tests and the copy checks pass.
- Every row of "Keeping every control" was checked. It found 20 problems: 3 from the redesign, all fixed, and 17 that today's app has too, 14 of them fixed.
- Hand edits to code are kept as a "Your edit" version, and leaving a game with unsaved edits asks first.
- "Use as-is" clears the last game first, so its display code is no longer sent with the example.
- If the cable is pulled during a send to devices, the rows fail with a reason and the pop-up can be closed. Unplugged errors read "Not connected. Check the cable."
- A game with no code in its chat gets "See the code" in its "Loaded ..." line.
- Not fixed: the "All done" screen in Make tags is never reached (question 16). The Icon Maker's own page at 390 px has covered buttons, and in Advanced a tiny grid (question 17).
- Not checked: real hardware, sending to a hub without JSON upload, Chrome's own replug event, and the starting and failed texts on a simulated display or Splat.

### Board feedback of Dec 31 (branch `claude/board-feedback`)

Not tested on hardware.

- Home shows one picture (`teacher-hub-sending-to-devices.png`) in place of the scene drawn in CSS, and its tagline is Nunito bold. "Send to devices" uses the same picture while sending.
- The simulated wand is exactly twice as tall as wide, from the 41 x 82 mm CAD. The simulated icon display follows the 200 x 268 mm front. Both are in the shared `Simulator/`, so TeacherApp gets them too.
- "Click to Add Display" shows the full-color icon display. The Icon Maker's tray label is "My colors".
- Kept from before: the "teacher hub" wording, where the boards say "Box".

Round 2 (Jan 1, newer simulator boards). Not tested on hardware.

- The wand, icon display and Splats have bold ink outlines, flat shading and solid shadows, as on SimWandDisplay, SimAllWands and SimSplats. The wand has a sky blue border, a green button, and a buzzer that still lights in the note's color. In the all-wands pop-up Wand 1 is sky blue, Wand 2 mint and Wand 3 dark gray.
- "Click to Add Display" is in grayscale. The "NFC tags" label has three broken rings.
- While sending, the pop-up says "Sending to devices…" whatever is chosen.
- Kept from before: light colors come from the running game, and an unlit Splat is gray so that white reads as lit.

## Baseline (September_2026, e4c994b)

All ChatBroadcast `tools/*.mjs` tests pass except `chat_ui_smoke.mjs`, which is marked out of date in its own header (step 1 fixes it).

## Questions for Jenn

None of these hold up work. Most are built the recommended way for now. Not built that way yet: 1, 2, 6, 11, 14 and 16.

1. Should the simulated wand lights be brighter? Orange looks brown, as in today's app. Recommendation: yes, as a separate change, because it affects every game.
2. Should tags appear in the order the game uses them, not alphabetically? Recommendation: yes, a small later change (`Simulator/py/runtime.py`).
3. Should "Restart the teacher hub" always show while connected? Recommendation: no, only when stuck.
4. Should "Send to teacher hub" look ready when nothing is connected? Recommendation: no, dashed and disabled.
5. Should "Send games to NFC Station" show for everyone, as drawn? Recommendation: no, Advanced only, because teachers do not have the NFC Station yet.
6. May three bits of wording change? Recommendation: yes. My games with no search results: "No games match your search." "Use as-is" tooltip: "Connect to the teacher hub first". Melody's tag note: drop the repeat.
7. Should "Sent! Hold a card on the device to write it." appear after a send? Recommendation: no, the send pop-up already says "Sent!".
8. Should Sending keep its close X, which the board leaves out? Recommendation: yes, so nobody is stuck if a send hangs.
9. Which Flasher version should an old Bag3 wand be told to pick? The board says "Stable — May 2026"; the app says "Bag3 — September 2026". Recommendation: Bag3, because the May 2026 branch has early Bag3 wand files but not the ready-made build Flasher installs.
10. Should "Find Me" stay on a wand that needs an update? Recommendation: yes, it helps find the wand to plug in.
11. Should Usage and Reset stats show for everyone? The board draws them, so they do now, but Usage is raw text such as `pulls: {"freeze_dance":12}`. Recommendation: Advanced only until that text is readable. Refresh stays for everyone.
12. Answered by Jenn: yes, keep `my_icon`, and number from the second one (`my_icon_2`). Built that way.
13. Answered by Jenn: yes, warn before unsaved strokes are lost, using the "Unsaved changes" pop-up design. Built and merged, with the Undo fix.
14. Should switching to Simulation keep unsaved icon strokes instead of asking? It asks now, because coming back reopens the first icon. Recommendation: keep the strokes and do not ask, since teachers flip between the tabs often.
15. Should the Simulator's own page (`Simulator/index.html`) also lose its purple buttons and dark log? No board covers it. Recommendation: leave it, since it is a developer page.
16. Should "All done" show after the last tag in Make tags? Today the last tag offers Again and Done, and Done closes the pop-up, so that screen is never seen. Recommendation: remove the unused screen and keep Again and Done.
17. Should the Icon Maker's own page work on a phone? It does not today either; the Icons tab inside the app does. Recommendation: no, leave it.

## Next

- All steps are built and merged into `design-2`. Nothing is published, and nothing was tested on hardware.
- Jenn: answer the questions above, and try steps 3, 7, 8 and 9 with a real teacher hub and wands before this reaches classrooms.
- When Flasher reads `version` and `device` from the link, put the board's wording back in the firmware update pop-up.
