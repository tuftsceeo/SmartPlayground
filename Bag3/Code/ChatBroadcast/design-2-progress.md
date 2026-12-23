# ChatBroadcast 2.0: design-2 progress

Resume point for the build. Plan: "ChatBroadcast 2.0 build plan" (held by Jenn, not in the repo).
Boards: private canvas. This repo is public, so board files and side-by-side pairs are never committed.

## Steps

| # | Step | Lane | Status | Hardware |
| --- | --- | --- | --- | --- |
| 1 | Base and screenshot tool | alone | in progress | n/a |
| 2 | Home | A | waiting | n/a |
| 3 | Workspace and chat | A | waiting | not tested on hardware |
| 4 | Simulator | B | waiting | n/a |
| 5 | Games | A | waiting | n/a |
| 6 | Pop-ups without a device, no-code entry | A | waiting | n/a |
| 7 | Send to hub | A | waiting | not tested on hardware |
| 8 | Send to devices | A | waiting | not tested on hardware |
| 9 | Teacher hub and Devices page | A | waiting | not tested on hardware |
| 10 | Icons tab | C | waiting | n/a |
| 11 | Code drawer, Advanced, Developer | after lanes | waiting | logs not tested on hardware |
| 12 | Full check, no publishing | last | waiting | not tested on hardware |

## Decisions

- Board files and picture pairs stay out of git: the repo is public and the canvas is private. Character pictures do go in `assets/characters/`, because the app needs them.
- Lane branches stay local; only `design-2` is pushed.

## Baseline (September_2026, e4c994b)

All ChatBroadcast `tools/*.mjs` tests pass except `chat_ui_smoke.mjs`, which is marked out of date in its own header (step 1 fixes it).

## Parked questions

None yet.

## Next

Step 1.
