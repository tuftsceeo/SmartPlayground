# Questions from the Teacher App hardware run

For the planning assistant. Answers come back through the user, not through this file. Details are in [2026-12-30-teacher-app-hardware-results.md](2026-12-30-teacher-app-hardware-results.md).

## 1. Should a new name plus Save make a second copy?
- **Tried:** changed a saved game's name in the title bar and pressed Save. Both the old and the new game were then in My games. Rename in the card's menu changes the name with no copy. Saving again without a new name makes no copy.
- **Best guess:** intended. A comment at `TeacherApp/js/app.js` line 1460 says "a renamed game is a new copy". The tooltip "Save (updates this game, no duplicate)" is what's wrong.
- **Stops me:** no. It decides whether C4 is a pass and what goes on the fix list.

## 2. Which first-send fix should be tried first, after this run is signed off?
- **Tried:** no fix. Three single trials point to `games.rescan` (see the report).
- **Options:** (a) in the Dial's `do_games_rescan`, drop the old index and collect garbage before rebuilding, and drop the old menus too when the Dial is on a menu screen; (b) in the app, restart the Dial after an upload instead of rescanning, which costs about 10 s and a reconnect; (c) in the Dial's `fleet.py`, resend once when a pull ends with no frames sent.
- **Best guess:** (a), checked with at least three restart, rescan, send rounds. Then (c) as a safety net.
- **Stops me:** no. This run changes no firmware.

## 3. Should Start and Stop in the send window act on every ticked device?
- **Tried:** ticked wand 1 (under "Mine") and wand 2 (under "Not assigned"). The button said "Stop on 1" and stopped only wand 1; wand 2's log shows it kept playing. Play, with the same two ticked, said "Stop on 2" and stopped both.
- **Best guess:** the "Mine" limit is deliberate (`TeacherApp/js/distribute.js` lines 283 to 290), but the page should say so or match Play.
- **Stops me:** no.
