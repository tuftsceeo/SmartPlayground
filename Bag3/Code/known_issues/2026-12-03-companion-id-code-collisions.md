---
title: Splat companion ID codes collide and skip colours
date: 2026-12-03
status: mitigated 2026-12-03 (v >> 2, 8 colours: 392 codes; clashes still possible)
devices: [SplatCompanions, ESP32-C6]
components: [ID code, status lights, Splat glow]
code:
  - Bag3/Code/SplatCompanions/main.py
open:
  - hash the address in _id_code_names, or assign codes at setup (app and message-format.md must match)
keywords: [ID code, ID_CODE_COLORS, _id_code_names, base 6, MAC, duplicate, collision]
---

# Splat companion ID codes collide and skip colours

`_id_code_names` reads the last 3 address bytes as 3 base-6 digits, giving at most 150
codes. ESP32 base MACs always end in a multiple of 4, so light 1 can only be red, green or
blue — yellow, cyan and purple never appear there. Checked against 21 of our ESP32-C6
addresses (2026-12-03): 3 codes were shared, one by three boards. Fix options: hash the address before splitting it
(still ~2 clashes per 20 boards) or assign codes at setup; either changes every code, so the
app and `message-format.md` must change with it.

**Applied 2026-12-03:** `v >> 2` and WHITE, PINK added (8 colours, 392 codes) in the companion, the app (`distribute.js`), the Simulator and `message-format.md`. The 21 boards above now get 21 different codes; about 1 clash per 20 boards is still expected. WHITE and PINK on the companion lights are not yet checked by eye.
