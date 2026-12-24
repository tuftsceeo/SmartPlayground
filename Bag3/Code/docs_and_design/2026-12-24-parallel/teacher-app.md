# Status note: Teacher App

**Session:** Teacher App. **Branch:** `claude/teacher-app`, from `origin/design-2` `16d69238`.
**Updated:** 2026-12-24. **Stage:** 0 (plan), waiting for Jenn's OK.

## Done

- Plan written: [teacher-app-plan.md](teacher-app-plan.md). No app code changed.
- Existing tests run on the unchanged code: all 23 ChatBroadcast scripts pass; Simulator 99 Python tests and 3 JavaScript test files pass. All simulated. Hardware: none run.
- Read the other lanes: Bug Review has a status note but no `REVIEW.md` yet. Rule Board and Knowledge Sync have not pushed a branch.

## Next

- After Jenn's OK: read `REVIEW.md` if it is there, then stage 1 (shared hub connection).

## Needs from others

Box and Dial firmware (nobody's lane today). Listed only, not changed:

- Flash hubs with `ed8c249c`, so games with no wand file can be sent.
- The `unlabelled` part of `ccr/festive-fermi-l4u5h1` (`4090bb92`), so a game can be sent to a device another hub claimed.
- New: start, stop and find without the classroom label, for those same devices.
- New: a list of supported features in the hub's `identity` reply. The version is always 0.1.0, so the app cannot tell what a hub can do.

Splat Bar: the device list will accept device types it does not know (stage 2). Nothing else from `CHANGES_NEEDED.md` is planned.

## Knowledge impact

- None yet.
