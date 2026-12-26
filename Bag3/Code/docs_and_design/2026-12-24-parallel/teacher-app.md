# Status note: Teacher App

**Session:** Teacher App. **Branch:** `claude/teacher-app`, from `origin/design-2` `16d69238`.
**Updated:** 2026-12-26. **Stage:** 1 (hub connection) and 2 (live controls) built in `Bag3/Code/TeacherApp/`, and the stage 4 control check done. All tests are SIMULATED. **HARDWARE: none run.**

**Do not give this to teachers yet.** It has not run with a real hub or wand.

## Pick up here

The app is finished as far as it can be without hardware. **Next is the bench test** at the end of this note.

**Test results, SIMULATED, 2026-12-26:** all 32 TeacherApp test scripts pass. The 99 Simulator tests passed on 2026-12-25. The "all 29" reported on 2026-12-25 left out `tag_maker_screens`, `distribute_screens` and `preview_no_wand`; the first failed in December staging because it did not expect the Play button, and only the test was changed. `board_pairs` was not run: it needs the design boards, which are not in this repo. Screens were looked at in screenshots at laptop (1440 wide) and phone (390 wide) size.

**Added since the first test plan:**

- A reply that is too long, or cut short, is asked for again once. The retry was already in the code but could never run. **ChatBroadcast has the same bug** (`js/app.js`, `retryCut`); not changed there.
- Bug Review A3 to A8: network lost during a reply, no room to save, Save & Continue during a reply, See the code on an old answer, a display-only game no longer says it needs a wand.
- Knowledge Sync AP-03, AP-05 (every device's file is checked before Send), AP-10 (the retry asks for the other unfinished file) and FR-06 (Simple mode's summary lists Splats and displays).
- **Names the devices already use are refused** (AP-03), with a suggestion: "Freeze Dance" gives "Try "My Freeze Dance"". From reading `Wand Module/main.py`: a wand looks for a game's file among its own files first, so a sent game called Freeze Dance, Color Quest, Shake Rainbow or NFC Sound would open the built-in one. Not seen on hardware.
- The Teacher hub menu fits on a phone held sideways.

## Done

- **Unchanged:** ChatBroadcast, WebApp2, `Live_Page` and all firmware. Nothing deleted.
- **Stage 1, one hub connection** (`js/hubConnection.js`): refresh, unplug, replug and a second tab recover. The page opens with `esm.sh` blocked. Bug Review H1 to H8 fixed.
- **Stage 2, Play page** (Teacher hub menu, Play): choose a game, choose devices, Start, Stop.
  - Starts on "All my devices". "Not assigned" devices only when ticked. Another classroom's devices cannot be chosen.
  - After Start it asks the devices what they are playing, because the hub's reply only proves the message arrived.
  - A device that does not have the game is left out, says so, and can be sent the game from there.
  - "Last started" with Start again, kept after a refresh.
  - A hub too old for this shows "needs a firmware update".
- **Unknown device types** are listed as "Unknown device" with Find Me only, and are never ticked by themselves.
- **Bug Review:** S7, A1, A2 and K8 fixed. The Box half of H9 fixed: a re-sent game's old display or Splat part is removed from the Box.
- **For Hub Firmware:** the app's installer now deletes a module's old `.py` when it installs the `.mpy`. It does nothing with today's firmware, which has no `.mpy`.
- **Small:** a clear message when the browser blocks the device list; app version in the "..." menu; "Last seen" in a device's details.

## Every WebApp2 control (stage 4)

"Test" names the script in `TeacherApp/tools/` that covers it with the pretend hub.

| WebApp2 control | In TeacherApp | Test |
|---|---|---|
| Connect, Disconnect, Retry, Connect Different Device | Header button, Restart the teacher hub | `connection_recovery_test`, `teacher_hub_test` |
| Browser not supported; permission blocked | Note on the first page; message in the connect pop-up | `send_popups_test` (blocked list) |
| Pick a game, Send Command | Play: choose a game, Start | `play_test` |
| Stop | Play: Stop | `play_test` |
| To: All Wands | Play: All my devices, or ticked ones | `play_test` |
| Ask Device Status, Devices list, last polled | Devices, and Refresh on Play | `teacher_hub_test`, `distribute_test` |
| Tap a wand to find it | Find Me, on Devices and Play | `play_test` |
| 14 main games | Play: Built in to wands | `play_test` (names checked against the wand's code) |
| 7 newer games | Play: listed when the hub or a device has them | `play_test` |
| Game info (i) | One line under the chosen game | `play_test` |
| Message history, details, Send Again | Last started, Start again. The full log is in Advanced mode | `play_test` |
| App version | "..." menu | `keep_work_test` |
| Jump In 1 to 5, Try New Games, Setup as Hub | **Dropped**, with Jenn's OK (2026-12-25) | |

## Dropped

- **Stage 3**, control of devices another classroom's hub has claimed: dropped by Jenn, 2026-12-25. The app lists them but cannot send to, start or stop them (`play_test`, `distribute_test`).

## Not done

- **Updating a hub from the app.** Jenn's idea to consider; recommendation in plan section 8.
- **Knowledge Sync's list for this lane:** FR-04, DS-03, AP-21, FR-08, AP-12, AP-09.
- **Bug Review, low:** A9 and A10; K9's idea of a send check for tags named after a built-in game.

## Next

1. The bench test.
2. After Knowledge Sync's branch is merged, run `python3 TeacherApp/tools/copy_knowledge.py` from `Bag3/Code/`. `knowledge/`, `js/prompt/`, `js/roles.js` and `js/upload.js` are unedited copies.

## Needs from others

- **Hub Firmware:** its branch on the hubs, so games with no wand part can be sent (`ed8c249c`), and a list of supported features in the hub's `identity` reply.
- **Hub Firmware, only if updating from the app is wanted:** a real firmware version in `identity` (always 0.1.0 today).

## Knowledge impact

- **Finished:** the app can start and stop games on chosen devices, including the wand's built-in games. No change to tags, messages or device types.
- **Finished:** Send is refused while a reply is being written, or while a device's file that the chat announced is missing. The chat then offers "Write it now".
- **Finished:** a game cannot have the name of a file on the wand (list in `js/gameName.js`). The chat should not suggest those names.
- **Finished:** connection wording. A failed send says "The teacher hub could not save the game, so it is restarting"; a normal send no longer says "disconnected".

## Bench test (about 20 minutes)

Needs one Box, one Dial and at least two wands, one of them not assigned to any hub. Open the app as the [README](../../TeacherApp/README.md) says. Do it with the Box, then again with the Dial.

**Connection**

1. Connect, then refresh the page. **Expect:** it reconnects without a click.
2. Pull the cable, wait 5 seconds, plug it in. Three times. **Expect:** "disconnected", then connected without a click.
3. Open the app in a second tab and press Connect. **Expect:** "being used by another tab"; the first tab stays connected.

**Play**

4. Teacher hub, Play. **Expect:** your wands under Mine, ticked. The other wand under Not assigned, not ticked.
5. Choose Color Quest, press Start. **Expect:** your wands start it, the other does not, and the page then says how many are playing.
6. Press Stop. **Expect:** the wands leave the game.
7. Tick the Not assigned wand and press Start. **Expect:** it starts too.
8. Switch one wand off and press Start. **Expect:** the count is one short and that wand's row says it did not answer.
9. Send a new game to the hub and wands, then start it from Play.
10. If a second classroom's hub is there: **expect** its wands cannot be ticked, and keep playing through your Start and Stop.

**Box only**

11. Send a game with a display part. Remove the display part, send again, then send it to a display. **Expect:** the display does not get the old part.
12. Pull the cable in the middle of a send, then plug it in. **Expect:** a message that the hub was lost. If the Box stays stopped, unplug it, plug it in again, and note it.
