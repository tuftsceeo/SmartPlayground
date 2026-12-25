# Status note: Teacher App

**Session:** Teacher App. **Branch:** `claude/teacher-app`, from `origin/design-2` `16d69238`.
**Updated:** 2026-12-25. **Stage:** 0 (plan), waiting for Jenn's OK.

## Done

- Plan written: [teacher-app-plan.md](teacher-app-plan.md). No app code changed.
- Existing tests run on the unchanged code: all 23 ChatBroadcast scripts pass; Simulator 99 Python tests and 3 JavaScript test files pass. All simulated. Hardware: none run.
- Read the other lanes: Bug Review's `REVIEW.md` (hub connection section) and Hub Firmware's plan. H1 checked against design-2 by reading: it is there, `connect()` in `serialAdapter.js` never closes a port the page already holds.
- "Hub playground" settled: Jenn confirmed it means WebApp2 and its hub.
- Scope set by Jenn (2026-12-25): no CrowPanel work, no support for WebApp2's old hubs. In-app updating of out-of-date hardware is to be considered: plan section 8 recommends Box and Dial only, after live controls. Nothing built.
- Firm limit set by Jenn (2026-12-25): live control is in the web app only. No change to the Dial or Box screens or on-device controls. Checked by reading: the Start, Stop and Find commands call no screen code on either hub, and no item below changes a screen.

## Next

- After Jenn's OK: stage 1 (shared hub connection), with Bug Review's H1 first, then H2 to H8.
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

- None yet.
