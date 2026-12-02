---
title: A Box or Dial left on a card screen refuses the app's scans; the app can't bring it back
date: 2026-12-02
status: open
devices: [Broadcast Box (M5 StickS3), Broadcast Dial (M5 Dial)]
components: [bbox_server.py _fleet_ready, bdial_server.py _fleet_ready, ChatBroadcast distribute.js scan]
code:
  - Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py
  - Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py
  - Bag3/Code/ChatBroadcast/js/distribute.js
open:
  - The app needs a serial command to take the controller out of read/write card mode (and back to home), or to switch modes itself before a fleet command.
  - The app shows only "Scan failed." in simple mode; it should say the controller is on a card screen and what to do.
  - The chat model assumes ChatBroadcast can fully remote-control the Box and Dial; that control is not complete. Its knowledge files should not promise it until it is.
keywords: [read card, write card, card mode, not_serving, radio off, Scan failed, remote control, fleet.scan, mode]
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
