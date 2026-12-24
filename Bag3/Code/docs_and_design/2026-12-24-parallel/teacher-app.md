# Status note: Teacher App

**Session:** Teacher App. **Branch:** `claude/teacher-app`, from `origin/design-2` `16d69238`.
**Updated:** 2026-12-24. **Stage:** 0 (plan), waiting for Jenn's OK.

## Done

- Plan written: [teacher-app-plan.md](teacher-app-plan.md). No app code changed.
- Existing tests run on the unchanged code: all 23 ChatBroadcast scripts pass; Simulator 99 Python tests and 3 JavaScript test files pass. All simulated. Hardware: none run.
- Read the other lanes: Bug Review has a status note but no `REVIEW.md` yet. Rule Board and Knowledge Sync have not pushed a branch.
- "Hub playground" settled: Jenn confirmed it means WebApp2 and its hub, combined with ChatBroadcast and the Dial, Box or CrowPanel. The plan now covers the CrowPanel.

## Next

- After Jenn's OK: read `REVIEW.md` if it is there, then stage 1 (shared hub connection).

## Needs from others

Box, Dial and CrowPanel firmware (nobody's lane today). Listed only, not changed:

- Flash hubs with `ed8c249c`, so games with no wand file can be sent.
- The `unlabelled` part of `ccr/festive-fermi-l4u5h1` (`4090bb92`), so a game can be sent to a device another hub claimed.
- New: start, stop and find without the classroom label, for those same devices.
- New: a list of supported features in the hub's `identity` reply. The app can detect a missing command from the `unknown_cmd` reply, but not a missing option, which the hub ignores silently.
- CrowPanel: accept `fleet.start` and `fleet.stop` from the app. It has both on its own screen only.
- CrowPanel: pass on `cls` and the other new `status_report` fields (one line, already in `4090bb92`). Without it the app cannot tell which classroom a device belongs to.

Splat Bar: the device list will accept device types it does not know (stage 2). Nothing else from `CHANGES_NEEDED.md` is planned.

## Knowledge impact

- None yet.
