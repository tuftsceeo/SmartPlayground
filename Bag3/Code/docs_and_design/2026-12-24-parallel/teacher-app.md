# Status note: Teacher App

**Session:** Teacher App. **Branch:** `claude/teacher-app`, from `origin/design-2` `16d69238`.
**Updated:** 2026-12-25. **Stage:** 1 (hub connection) built in `Bag3/Code/TeacherApp/` and tested in simulation. Hardware: none run. Stopped before stage 2.

## Done

- Plan written: [teacher-app-plan.md](teacher-app-plan.md). ChatBroadcast unchanged.
- Existing tests run on the unchanged code: all 23 ChatBroadcast scripts pass; Simulator 99 Python tests and 3 JavaScript test files pass. All simulated. Hardware: none run.
- Read the other lanes: Bug Review's `REVIEW.md` (hub connection section) and Hub Firmware's plan. H1 checked against design-2 by reading: it is there, `connect()` in `serialAdapter.js` never closes a port the page already holds.
- "Hub playground" settled: Jenn confirmed it means WebApp2 and its hub.
- Scope set by Jenn (2026-12-25): no CrowPanel work, no support for WebApp2's old hubs. In-app updating of out-of-date hardware is to be considered: plan section 8 recommends Box and Dial only, after live controls. Nothing built.
- Firm limit set by Jenn (2026-12-25): live control is in the web app only. No change to the Dial or Box screens or on-device controls. Checked by reading: the Start, Stop and Find commands call no screen code on either hub, and no item below changes a screen.

- **Stage 1:** one hub connection, `js/hubConnection.js`, used by every screen. Fixes ported by hand from `fix-hub-state`.
  - Refresh, unplug, replug and a second tab recover. The page opens with `esm.sh` blocked or silent; the code box is then plain text.
  - Bug Review H1 to H8 fixed. H9 not done (below).
  - Found on the way and fixed: with the cable out during a search, the Devices page said "Scan failed." instead of "Not connected."
- **Tests, SIMULATED:** all 27 TeacherApp scripts pass, including the new `connection_recovery_test.mjs`; Simulator 99 Python tests pass. Breaking four of the fixes on purpose made the tests fail, as it should.
- **Tests, HARDWARE:** none run.

## Next

- Stage 2, live controls, when Jenn says go.
- Then, not started: Bug Review S7, A1 and A2; the app's half of H9 (Box send); Knowledge Sync's list for this lane (the unused `#sent-banner`, AP-05, FR-04, FR-06, DS-03, AP-03, AP-10, AP-21, FR-08, AP-12, AP-09). Knowledge Sync points at ChatBroadcast; these would be fixed in TeacherApp only, because ChatBroadcast stays unchanged.
- **Knowledge copy:** `knowledge/`, `js/prompt/`, `js/roles.js` and `js/upload.js` in the new folder are unedited copies. After Knowledge Sync's branch is merged, run `python3 TeacherApp/tools/copy_knowledge.py` from `Bag3/Code/` to bring its changes in.
- Waiting for Jenn to confirm: drop stage 3 (devices another hub claimed). The coordinator reports Jenn said to control only the devices in the classroom.

## Needs from others

Box and Dial firmware (Hub Firmware's lane). Listed only, not changed:

- Hub Firmware plans to bring in `ed8c249c`, so I will not. Then flash hubs with it, so games with no wand file can be sent.
- Only if stage 3 stays: the `unlabelled` part of `ccr/festive-fermi-l4u5h1` (`4090bb92`), so a game can be sent to a device another hub claimed.
- Only if stage 3 stays: start, stop and find without the classroom label, for those same devices.
- For in-app updating: a real firmware version in the hub's `identity` reply (always 0.1.0 today).
- New: a list of supported features in the hub's `identity` reply. The app can detect a missing command from the `unknown_cmd` reply, but not a missing option, which the hub ignores silently.

Splat Bar: the device list will accept device types it does not know (stage 2). Nothing else from `CHANGES_NEEDED.md` is planned.

## Knowledge impact

- Finished: connection wording in TeacherApp only. A failed send says "The teacher hub could not save the game, so it is restarting"; a normal send no longer says "disconnected". No change to tags, messages or device types.

## Bench test for stage 1 (about 10 minutes)

Needs one Box, one Dial and one wand. Open the app as the [README](../../TeacherApp/README.md) says. Do steps 1 to 5 with the Box, then again with the Dial.

1. Connect. Refresh the page. **Expect:** it reconnects without a click.
2. Pull the cable, wait 5 seconds, plug it back in. Three times. **Expect:** "disconnected" each time, then connected without a click.
3. Pull the cable, press Connect to open the pop-up, plug the cable in. **Expect:** the pop-up closes by itself.
4. Open the app in a second tab and press Connect there. **Expect:** "being used by another tab"; the first tab stays connected.
5. Send a game. **Expect:** no "disconnected" message, and the hub is ready again afterward. Then open the game on the wand.
6. Box only: pull the cable in the middle of a send, then plug it in. **Expect:** a message that the hub was lost during the send. If the Box stays stopped, unplug it and plug it in again, and note that it did.
