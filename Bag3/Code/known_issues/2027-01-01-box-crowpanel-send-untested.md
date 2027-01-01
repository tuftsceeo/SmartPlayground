---
title: Broadcast Box and CrowPanel sends not tested on hardware since the 2027-01-01 merge
date: 2027-01-01
status: open (no Box or CrowPanel on hand; test before teachers get this build)
devices: [BroadcastBox, CrowPanel5_Display]
components: [fleet, precompiled modules, app installer]
code:
  - Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/fleet.py
  - Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py
  - Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/manifest.js
  - Bag3/Code/Experiments/CrowPanel5_Display/fleet.py
  - Bag3/Code/Experiments/CrowPanel5_Display/host.py
  - Bag3/Code/Experiments/CrowPanel5_Display/panel.py
open:
  - Broadcast Box - one send from the Teacher App, with a full wand
  - CrowPanel - one send, then Start and Stop from the Teacher App
  - ChatBroadcast's installer does not delete the old .py files on a Box or Dial
keywords: [box, crowpanel, send, distribute, replace, cls, fleet.start, fleet.stop, mpy, untested]
---

# Broadcast Box and CrowPanel sends are untested

The send mode merge into `december-staging` (`3e95c2fc`, 2027-01-01) also brought in earlier commits
that change these two. No fault is known. Nobody has run the merged code on either one.

## What changed
- **Broadcast Box**
  - A send clears the game the teacher picked for each full device (`45a1f003`). Before, the Box
    ignored that choice.
  - `identity` lists the supported features (`9d4cfc6f`).
  - It installs precompiled modules, `mpy/<name>.mpy` (`5b82b13a`, `3eec095f`).
- **CrowPanel**
  - Find, send, Start and Stop carry the classroom label (`b7079c40`). Devices claimed by another
    hub now ignore this panel.
  - It accepts Start and Stop from the app (`c1c8f237`) and passes on the newer status fields
    (`6348ab2c`).

## Not included
Send mode (the restart that finishes a send when memory is short) is only on the Broadcast Dial. So
is the fix that waits for every icon: the Box's `fleet.py` and `code_sender.py` do not have it.

## Test when one is on hand
1. **Box:** install with the Teacher App. Send one game with icons to a wand that already holds 3
   games and to an icon display. Check that only the chosen game was removed and that the display's
   log shows every icon.
2. **CrowPanel:** the same send, then Start and Stop from the app. An unassigned device and one
   claimed by this panel should react; one claimed by another hub should not.

## Installing on a Box or Dial that already has firmware
MicroPython loads `foo.py` ahead of `foo.mpy`, so the old `.py` files have to go. The Teacher App's
installer deletes them. ChatBroadcast's `js/device/boxFirmwareInstaller.js` has no such step (read in
the code, not tried), so the old firmware would keep running.
