---
title: machine.unique_id() is the same on many ESP32-C6 boards
date: 2026-12-04
status: fixed in code 2026-12-04 (get_unique_id in espnow_manager); untested on hardware; devices need the updated lib
devices: [ESP32-C6, Wand Module, IconDisplay, SplatCompanions]
components: [one decider, src, game identity]
code:
  - Bag3/Code/Wand Module/lib/espnow_manager.py
  - Bag3/Code/Stations/IconDisplay/lib/espnow_manager.py
  - Bag3/Code/SplatCompanions/lib/espnow_manager.py
  - Bag3/Code/ChatBroadcast/knowledge/game_patterns.md
  - Bag3/Code/DemoGames/hot_potato/
open:
  - devices not yet updated fall back to machine.unique_id() and still clash
  - check get_unique_id() inside a running game on a C6
  - games generated before 2026-12-04 still use machine.unique_id()
keywords: [unique_id, get_unique_id, src, decider, EUI-64, FFFE, MAC, ESP32-C6, duplicate]
---

# machine.unique_id() is the same on many ESP32-C6 boards

The Splat Piano run (2026-12-04, `Experiments/JointPlanHardwareRun/2026-12-04-splat-piano-report.md`)
reports that two companions, B4:3A:45:80:AA:10 and B4:3A:45:80:33:A4, both returned
`b43a45fffe80` from `machine.unique_id()`: the first 3 address bytes, then FF FE, then the 4th
byte. The likely cause (not checked in the MicroPython source) is that the C6 also has an
802.15.4 radio, whose 8-byte address puts FF FE in the middle, and `unique_id()` returns only its
first 6 bytes. Every board whose address shares the 4th byte gets the same value: among our
wands, 6 share `85`, 6 share `86` and 4 share `87`.

The knowledge's "one decider" rule used `unique_id()[-3:]` as `src`, so two deciders on such
boards had equal `src` and both kept deciding (the 12-03 Hot Potato failure).

Fix: `espnow_manager.get_unique_id()` returns the 6-byte radio address
(`network.WLAN(STA_IF).config('mac')`, the same bytes the ESP-NOW log prints). Games import it
and fall back to `machine.unique_id` on devices without it. `DemoGames/tests/hot_potato_multi.py`
gives every fake board the same C6 `unique_id()`; it fails with the old line and passes with
`get_unique_id()`. The Broadcast Dial's `HOST_ID` (`code_link.py`, `unique_id()[-2:]`) is on an
ESP32-S3, which has no 802.15.4 radio; not checked on hardware.
