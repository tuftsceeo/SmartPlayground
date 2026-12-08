---
title: A Box or Dial left on a card screen refuses the app's scans; the app can't bring it back
date: 2026-12-02
status: partly resolved (Dial confirmed on hardware 2026-12-04; Box unconfirmed)
devices: [Broadcast Box (M5 StickS3), Broadcast Dial (M5 Dial)]
components: [bbox_server.py _fleet_ready, bdial_server.py _fleet_ready, ChatBroadcast distribute.js scan]
code:
  - Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py
  - Bag3/Code/ChatBroadcast/js/distribute.js
resolved:
  - "card.exit" serial command takes the controller off a card screen to home with the radio back (2026-12-04; on the Dial `3C:DC:75:EE:50:94` the log shows card.exit ok, radio back, then fleet.scan ok with 13 devices: `tools/devtests/hw_bench/STATUS.md` 14:13 UTC; Box untested).
  - The app sends card.exit once on not_serving and retries the scan once; if it still fails it says the controller is on a card screen and to press back (2026-12-04, code only).
open:
  - The chat model assumes ChatBroadcast can fully remote-control the Box and Dial; that control is not complete. Its knowledge files should not promise it until it is.
keywords: [card.exit, read card, write card, card mode, not_serving, radio off, Scan failed, remote control, fleet.scan, mode]
---

# A controller left on a card screen refuses the app's scans

## Seen
Joint hardware run, 2026-12-02 (`Experiments/JointPlanHardwareRun/results.md`, test 1.6). After the
claim tag was written and read back on the Box (test 1.3), the Box stayed on its **Read card**
screen. In ChatBroadcast, the Box tab's device scan showed "Scan failed." twice. The user reported
the Box was still on "read card". Once they returned it to home by hand, the same scan worked.

## Cause (from the code)
`_fleet_ready()` in `bbox_server.py` (and the Dial's copy) answers every `fleet.*` command with
`error not_serving` ("radio is off: the Box is reading or writing a card") while the radio is off
for NFC. That is intended: NFC and the radio never run together (`2026-09-01-bbox-usb-reboots.md`).

## Gap
Nothing lets ChatBroadcast leave card mode, so a teacher must walk to the controller. The user's
chat model assumes the app can fully remote-control the Box and Dial as needed, and that is not
yet true.

## Fix (2026-12-04, code only — not yet run on hardware)
- **Firmware:** new `card.exit` command in `bbox_server.py` and `bdial_server.py` (separate
  copies). It reuses the on-device back path — the Box's `_to_menu()` (cancelling an open app scan
  as BtnB does), the Dial's `Station.go_home()` (clearing a held result) — then calls `_serve()`,
  which raises the radio only once the field is off. Replies `{"type":"ok","cmd":"card.exit","radio":<bool>}`.
  The `not_serving` reply is unchanged, so older apps behave as before.
- **App:** `distribute.js` `scanLeavingCardScreen()` — on `not_serving`, `card.exit` once, then
  `fleet.scan` once more. If that also fails with `not_serving` (e.g. older firmware without
  `card.exit`), the status reads "The Box (or Dial) is on a card screen — press back on it."
- **Tests:** `BBoxFirmware/tools/test_box_serve.py`, `BDialFirmware/tools/test_fleet.py`
  (`CardExitTest`), `ChatBroadcast/tools/distribute_test.mjs`.
- Only `fleet.scan` retries; other `fleet.*` commands still just show the error.
