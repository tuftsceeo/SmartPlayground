---
title: Desktop layout leftovers in ChatBroadcast and the Teacher App
date: 2026-12-29
status: open (not urgent)
devices: []
components: [ChatBroadcast, TeacherApp, Simulator]
code:
  - Bag3/Code/ChatBroadcast/css/app.css
  - Bag3/Code/TeacherApp/css/app.css
  - Bag3/Code/Simulator/js/
open:
  - Devices and Play pop-ups stay 640 px wide and scroll on large windows
  - Simulator tag row is cut off by a 1280x720 window
  - Melody's tag row ends with a separator line, and "reset" wraps alone
keywords: [desktop, layout, screenshot, devices, play, tag tray, separator, tag groups, scroll]
---

# Desktop layout leftovers

Found 2026-12-29 in browser screenshots at 1280x720, 1440x900 and 1920x1080, with a pretend teacher
hub. Jenn decided they are not urgent and don't hold up a merge. No text was cut off and no buttons
overlapped.

1. **Devices and Play are narrow.** The pop-ups stay 640 px wide, and `.dist-cards` has a fixed maximum
   height (520 px; 380 px in Play). Five devices need scrolling at 1920x1080 although the window has
   room. Devices is the same in both apps; Play is only in the Teacher App.
2. **The simulator's tag row is cut off on a small laptop.** In chat at 1280x720 its lower part is
   below the window; scrolling the simulator reaches it. At 1366x768 it just fits. Both apps.
3. **Melody's tags wrap badly.** The separator line after "rest" ends a row with nothing after it, and
   "reset" sits alone on the last row. All three sizes, both apps.
