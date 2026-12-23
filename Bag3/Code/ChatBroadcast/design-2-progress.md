# ChatBroadcast 2.0: design-2 progress

Resume point for the build. Plan: "ChatBroadcast 2.0 build plan" (held by Jenn, not in the repo).
Boards: private canvas. This repo is public, so board files and side-by-side pairs are never committed.

## Steps

| # | Step | Lane | Status | Hardware |
| --- | --- | --- | --- | --- |
| 1 | Base and screenshot tool | alone | done, merged | n/a |
| 2 | Home | A | done, merged | n/a |
| 3 | Workspace and chat | A | in progress | not tested on hardware |
| 4 | Simulator | B | in progress | n/a |
| 5 | Games | A | waiting | n/a |
| 6 | Pop-ups without a device, no-code entry | A | waiting | n/a |
| 7 | Send to hub | A | waiting | not tested on hardware |
| 8 | Send to devices | A | waiting | not tested on hardware |
| 9 | Teacher hub and Devices page | A | waiting | not tested on hardware |
| 10 | Icons tab | C | Icon Maker part merged; page around it waits for lane A | n/a |
| 11 | Code drawer, Advanced, Developer | after lanes | waiting | logs not tested on hardware |
| 12 | Full check, no publishing | last | waiting | not tested on hardware |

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

## Baseline (September_2026, e4c994b)

All ChatBroadcast `tools/*.mjs` tests pass except `chat_ui_smoke.mjs`, which is marked out of date in its own header (step 1 fixes it).

## Questions for Jenn

None yet.

## Next

- Lane A: step 3, then 5, 6, 7, 8, 9.
- Lane B: step 4. Lane C: step 10 (its small `index.html` and `app.js` edits wait until lane A is finished).
- Known leftovers for later steps: Example games cards overlap at 390 wide (step 5, there before); stray line beside the send button at 390 wide (step 3, there before).
