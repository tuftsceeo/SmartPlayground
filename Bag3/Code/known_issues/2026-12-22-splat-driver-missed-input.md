---
title: Splat driver loses quick presses and commands the Bluetooth stack refuses
date: 2026-12-22
status: open (fix planned, not started)
devices: [SplatCompanions, super splat companion (experiment)]
components: [BLE, Splat driver, button events, write pacing]
code:
  - Bag3/Code/SplatCompanions/lib/splat_api.py
  - Bag3/Code/SplatCompanions/lib/splat_link.py
  - Bag3/Code/SplatCompanions/lib/ble_splat.py
  - Bag3/Code/SplatCompanions/splat_piano.py
open:
  - Build the fix in Experiments/SuperSplatCompanion/DRIVER_FIX_PLAN.md (needs the user's go-ahead).
  - Measure how fast a Splat accepts commands; the best spacing is not known.
keywords: [missed press, skipped colour, skipped sound, poll, events, pacing, write queue, SC-04, SC-05, Splat]
related:
  - Bag3/Code/Experiments/SuperSplatCompanion/DRIVER_FIX_PLAN.md
  - Bag3/Code/Experiments/SuperSplatCompanion/README.md
---

# Splat driver loses quick presses and refused commands

- **Reported by the user (2026-12-22):** missed button presses, and colours or sounds skipped in rapid
  sequences.
- **From the code:** `SplatAPI.poll()` reports only the last button change, every write can sleep up to
  50 ms, and a refused write is not retried.
- **Simulation only, not hardware:** with a perfect radio, one Splat with Splat Piano's timing lost 24 %
  of 60 ms taps and 0 % of 120 ms taps.
- **Plan:** `../Experiments/SuperSplatCompanion/DRIVER_FIX_PLAN.md`.
