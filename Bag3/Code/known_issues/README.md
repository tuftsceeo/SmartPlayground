---
title: Bag3 known issues index
scope: Bag3/Code
---

# Bag3 known issues

Known-issue notes for Bag3 code. Check here before changing firmware, serving/pull code or
ChatBroadcast. Entries may already be resolved; confirm against the current code.

Each file starts with YAML front matter: `title`, `date`, `status`, `devices`, `components`,
`code` (paths the issues concern), `open` (open items), `keywords`, and `aliases` (former
filenames). Search front matter with `grep -l '<term>' Bag3/Code/known_issues/*.md`.

## Files

| File | Area | Status | Former name |
|---|---|---|---|
| [2026-09-01-bbox-usb-reboots.md](2026-09-01-bbox-usb-reboots.md) | BroadcastBox firmware power/resets | resolved 2026-11-15 (power; NFC and radio never together) | `BBoxFirmware/known_issue.md` (restored from `fc25de7^`) |
| [2026-09-04-chatbroadcast.md](2026-09-04-chatbroadcast.md) | ChatBroadcast gallery, simulator, game size | partly outdated | `ChatBroadcast/9-4-known_issues.md` |
| [2026-09-29-chatbroadcast.md](2026-09-29-chatbroadcast.md) | ChatBroadcast roles, remix, Dial load | open | `ChatBroadcast/9-29-known_issues.md` |
| [2026-09-30-known-issues.md](2026-09-30-known-issues.md) | Code pull game size, `stats.log` | open | `docs_and_design/2026-09-30-known-issues.md` |
| [2026-10-23-distribute-code.md](2026-10-23-distribute-code.md) | Status scan, Dial distribute code, per-device differences (SplatCompanion reports no kind) | open (untested on hardware) | — |
| [2026-10-28-ips096-colour-levels.md](2026-10-28-ips096-colour-levels.md) | IPS096 Display mid-tone colours, panel lookup | workaround | — |
| [2026-10-28-capsule-pn5180.md](2026-10-28-capsule-pn5180.md) | PN5180 on M5Capsule: corrupted replies, Splat tags | open | — |
| [2026-10-28-mockwand-idle-power.md](2026-10-28-mockwand-idle-power.md) | MockWand idle/sleep battery drain, power LED, diffuser | partly fixed | — |
| [2026-10-28-crowpanel5-display.md](2026-10-28-crowpanel5-display.md) | CrowPanel5_Display touch I2C pins, soft-reset lockup, RGB drift, row shift | open (workarounds) | — |
| [2026-10-29-live-page-stale-paths.md](2026-10-29-live-page-stale-paths.md) | Live_Page ChatBroadcast/Simulator copies point at nonexistent Bag3 paths | open | — |
| [2026-11-10-crowpanel-teacher-tool-ui.md](2026-11-10-crowpanel-teacher-tool-ui.md) | CrowPanel Teacher Tool screens vs revised canvas designs (toasts, 1B, game picker, send list, NFC layout, 7.3) | open | — |
| [2026-11-02-dial-box-arm-serving.md](2026-11-02-dial-box-arm-serving.md) | Dial and Box serving still gated by arm/disarm, radio off outside NFC | Dial fixed 2026-11-14; Box fixed 2026-11-15, on hardware 2026-11-16 | — |
| [2026-11-16-icon-store-full.md](2026-11-16-icon-store-full.md) | IconDisplay icon store never pruned; ENOSPC during a pull | open (pruning); ENOSPC fixed 2026-11-16, untested on hardware | — |
| [2026-11-15-box-fleet-port.md](2026-11-15-box-fleet-port.md) | Box fleet scan, find, distribute ported from the Dial; power earmark | scan/distribute pass on hardware 2026-11-16, 1 h soak no reset; range untested | — |
| [2026-11-17-splat-host-push-dropped.md](2026-11-17-splat-host-push-dropped.md) | Wand in the Splat host role ends a game on a mid-game `code_push` but never pulls | fixed in code 2026-11-17, not re-run on hardware | — |
| [2026-11-17-wand-ctrlc-boot-crash.md](2026-11-17-wand-ctrlc-boot-crash.md) | Wand panics (Load access fault, rst:0xc) when Ctrl-C lands during boot; prewarm hypothesis | open (seen once on hardware 2026-11-17; mechanism unconfirmed) | — |
| [2026-11-17-wand-ctrlc-stdin-full.md](2026-11-17-wand-ctrlc-stdin-full.md) | Wand ignores Ctrl-C once ~259 unread bytes fill stdin; survives a port-reopen reset | fixed (drain passed on hardware 2026-11-17; Splat host loop untested) | — |
| [2026-11-18-stress-test-find-and-scan.md](2026-11-18-stress-test-find-and-scan.md) | Stress test: Find Me ends a running game; device list varies (12/2/5) with 8 controllers | open (Find Me fixed in code 2026-12-04, hardware not confirmed; list push-back measured on one Dial 2026-11-18) | — |
| [2026-11-11-game-start-signature.md](2026-11-11-game-start-signature.md) | Game start signature (GAME_ICON): app display, wand pull icon, example games | open | — |
| [2026-11-12-wand-mpremote-copy-fails.md](2026-11-12-wand-mpremote-copy-fails.md) | Wand deploy: mpremote cannot break into the Splat host | open | — |
| [2026-11-12-splat-host-v129-firmware.md](2026-11-12-splat-host-v129-firmware.md) | Splat host wand holds 2 Splats on MicroPython v1.29.0, 4 on v1.28.0 | open | — |
| [2026-11-13-game-system-gaps.md](2026-11-13-game-system-gaps.md) | Game design gaps: display station mode, Splat host federation, targeted messages (decision), speaker station, vibration, mobility knowledge | open | — |
| [2026-12-03-chatbroadcast-direct-wand-send.md](2026-12-03-chatbroadcast-direct-wand-send.md) | ChatBroadcast direct-USB wand send: untested, wand file only (other devices' files dropped silently), no direct route to Icon Display or companion, 3-game limit bypassed | open (decision: hide until verified on hardware) | — |
| [2026-11-13-game-ideas-backlog.md](2026-11-13-game-ideas-backlog.md) | Game ideas not chosen as built-ins, and the gap blocking each | open | — |
| [2026-11-11-simple-mode-large-changes.md](2026-11-11-simple-mode-large-changes.md) | Simple mode design: device minimums, Simulator minimum/Splat host role (built, hardware untested)/zones (built, left/right unconfirmed)/art, game card, versions | open | — |
| [2026-11-14-hold-interactions-ux.md](2026-11-14-hold-interactions-ux.md) | UX: hold-to-act (Splat host start/end) needs clear progress; game text says only "hold the button" | open (concern) | — |
| [2026-11-14-splat-host-wand-count.md](2026-11-14-splat-host-wand-count.md) | ChatBroadcast device line and brief leave out the Splat host wand (shows 2 wands, needs 3) | fixed in code 2026-11-16 (S10), deployed 2026-11-18 | — |
| [2026-11-14-send-check-errors-ux.md](2026-11-14-send-check-errors-ux.md) | UX: send-time check errors (splat_lost) are technical toasts, run after the Simulator, no fix path; Simple mode should auto-send to chat | fixed in code 2026-11-16 (S10), deployed 2026-11-18 | — |
| [2026-12-05-send-check-blocks-saved-game.md](2026-12-05-send-check-blocks-saved-game.md) | ChatBroadcast (live page): one-decider send check blocks a saved "Hot Potato" game with a confusing "src" message | open (parked) | — |
| [2026-12-06-hidden-tab-takes-hub-port.md](2026-12-06-hidden-tab-takes-hub-port.md) | ChatBroadcast: a second app tab or window can reopen the teacher hub port on replug (send-hang issue 5; NOT issue 1) | open (low priority; fix unmerged) | — |
| [2026-11-14-games-must-repeat.md](2026-11-14-games-must-repeat.md) | Knowledge: generated games end after a win; all games must celebrate then start a new round, forever | fixed in code 2026-11-16 (S10), deployed 2026-11-18 | — |
| [2026-11-14-dial-keyboard-send-stall.md](2026-11-14-dial-keyboard-send-stall.md) | Dial: distribute fails just after the keyboard is built ("schedule queue full"); TypeError lines after a soft reset | open (not reproduced; bench steps never run) | — |
| [2026-12-22-splat-driver-missed-input.md](2026-12-22-splat-driver-missed-input.md) | Splat driver loses quick presses and refused commands; fix planned for the super splat companion | open (planned, not started) | — |
| [2026-11-14-dial-upload-during-pull.md](2026-11-14-dial-upload-during-pull.md) | Dial JSON-link upload can replace a game file mid-pull | open (low; pre-classroom test) | — |
| [2026-11-14-start-tag-in-tray.md](2026-11-14-start-tag-in-tray.md) | Simulator tray offers the game's own start tag; start tag should not be a play card | fixed in code 2026-11-16 (S10), deployed 2026-11-18 | — |

## By topic

| Topic | Files |
|---|---|
| Game size / wand `compile()` heap limit | 2026-09-04, 2026-09-30 |
| Heap fragmentation, IDF memory, radio bring-up | 2026-09-01 |
| Resets, brownout, watchdog | 2026-09-01, 2026-11-17 (wand-ctrlc-boot-crash) |
| RGB panels, touch, native USB pins | 2026-10-28 (CrowPanel5) |
| NFC reader (PN532, WS1850S, PN5180) | 2026-09-01, 2026-10-28 (PN5180), 2026-12-04 (wand-nfc-bad-ack-at-boot) |
| Dial / Box code serving, wand pull | 2026-09-30, 2026-09-29, 2026-10-23, 2026-11-02 |
| ChatBroadcast example gallery and remixing | 2026-09-04, 2026-09-29 |
| Game start signature (GAME_ICON) | 2026-11-11 |
| Simple mode design corrections (large changes) | 2026-11-11 (simple-mode-large-changes) |
| Simulator vendored game sources | 2026-09-04, 2026-10-29 (live-page-stale-paths) |
| Multi-role games | 2026-09-29, 2026-10-23 |
| Status poll / `kind`, find device, distribute code | 2026-10-23 |
| Display colour response, ST7789 mid-tones | 2026-10-28 (ips096) |
| Battery drain, sleep, power LED, LED brightness | 2026-10-28 (mockwand-idle-power) |

## By device

| Device | Files |
|---|---|
| BroadcastBox | 2026-09-01, 2026-09-29, 2026-09-30, 2026-11-02, 2027-01-01 (box-crowpanel-send-untested) |
| BroadcastDial | 2026-09-29, 2026-09-30, 2026-10-23, 2026-11-02 |
| Wands / MockWand (XIAO ESP32-C6) | 2026-11-11 (simple-mode-large-changes), 2026-09-04, 2026-09-29, 2026-09-30, 2026-10-23, 2026-10-28 (mockwand-idle-power), 2026-11-17 (wand-ctrlc-boot-crash, wand-ctrlc-stdin-full), 2026-12-04 (wand-nfc-bad-ack-at-boot) |
| IconDisplay | 2026-09-30, 2026-10-23 |
| M5Paper Remote (Bag3) | 2026-10-23 |
| IPS096 Display (bench) | 2026-10-28 (ips096) |
| M5Capsule + PN5180 (bench) | 2026-10-28 (capsule-pn5180) |
| [2026-12-03-splat-soundoff-alltasksoff-mute.md](2026-12-03-splat-soundoff-alltasksoff-mute.md) | Splat BLE commands: soundOff/allTasksOff mute all later notes | fixed in Bag3; Bag2 open | — |
| [2026-12-02-controller-card-mode-blocks-app.md](2026-12-02-controller-card-mode-blocks-app.md) | Box/Dial on a card screen refuses app scans; app now sends `card.exit` and retries (Dial confirmed on hardware 2026-12-04; Box untested) | partly resolved | — |
| [2026-12-03-companion-id-code-collisions.md](2026-12-03-companion-id-code-collisions.md) | SplatCompanions ID code: duplicates, light 1 limited to 3 colours | mitigated (>> 2, 8 colours) | — |
| [2026-12-04-c6-unique-id-shared.md](2026-12-04-c6-unique-id-shared.md) | ESP32-C6 `machine.unique_id()` shared across boards; games' `src` clashed | fixed in code (`get_unique_id`); untested on hardware | — |
| [2026-12-04-splat-pairing-and-sleep.md](2026-12-04-splat-pairing-and-sleep.md) | SplatCompanions: Splats pair first come, first served; Splats sleep without BLE traffic | pairing order by design; sleep open (wake Splats, then reset companions) | — |
| [2026-12-04-wand-nfc-bad-ack-at-boot.md](2026-12-04-wand-nfc-bad-ack-at-boot.md) | Wand: PN532 "Bad ACK" at boot (1 in 50 quick resets per wand); wand resets itself and recovers | open (low) | — |
| [2026-12-29-desktop-layout.md](2026-12-29-desktop-layout.md) | ChatBroadcast and Teacher App at desktop size: narrow Devices and Play pop-ups, tag row cut off or wrapping badly | open (not urgent) | — |
| [2027-01-01-box-crowpanel-send-untested.md](2027-01-01-box-crowpanel-send-untested.md) | Broadcast Box and CrowPanel: sends not tested on hardware since the 2027-01-01 merge; ChatBroadcast's installer leaves old `.py` files | open (no hardware on hand) | — |

## Firmware comments

`known_issue.md` in BBox and BDial firmware comments (`bbox_server.py`, `bdial_server.py`,
`reset_log.py`) refers to `2026-09-01-bbox-usb-reboots.md`.

## Adding a note

Name new files `YYYY-MM-DD-<topic>.md`, include the front matter fields above, and add a row here.
