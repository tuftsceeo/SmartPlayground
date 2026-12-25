---
title: Splats pair first come, first served, and sleep without Bluetooth traffic
date: 2026-12-04
status: pairing order by design (user decision 2026-12-04); sleep open
devices: [SplatCompanions, Splat]
components: [pairing, BLE, Splat sleep]
code:
  - Bag3/Code/SplatCompanions/mini_splat.py
  - Bag3/Code/SplatCompanions/lib/splat_api.py
open:
  - whether keepAlive (splat_api KEEPALIVE_MS) stops a linked Splat sleeping is untested
  - a Splat that sleeps during pairing is skipped and another may be taken
  - how long after falling asleep a tap still wakes a Splat, and whether it works in the later hibernation, is untested
keywords: [pairing, first come, sleep, keepAlive, wake, tap, Splat, companion, reset, BLE]
---

# Splats pair first come, first served, and sleep without Bluetooth traffic

**Decision (user, 2026-12-04):** first come, first served is the intended pairing and replaced
pairing by address; a classroom gets no benefit from choosing which Splat a companion takes. Don't
add address pairing. Sleep remains open.

**Seen:** Splat Piano rerun, 2026-12-04
(`Experiments/JointPlanHardwareRun/2026-12-04-splat-piano-report.md`, problem 14; fix-plan
register #15 and #21).

- A companion keeps no pairing (`_forget_pin` in `mini_splat.py`). After a reset it takes the
  first Splat it finds. In a room of Splats, which companion gets which Splat is chance.
- The user reported that two Splats fell asleep while the companions were pairing. Splats sleep
  after about 2 minutes without Bluetooth traffic (register #15).
- Whether the linked companion's keepAlive prevents sleep is untested.

**A tap wakes a sleeping Splat (2026-12-24, seen once, 4 Splats).** About 14 minutes after their last connection the
user reported them blinking blue. The bench C6's log shows none of the 4 in a 25 s scan. The user tapped 3, and the
next scan heard 3. After the fourth was tapped, all 4 connected, with no power cycle.

**Workaround for the play session:** wake all Splats, then reset the companions. Use Find Me to see
which Splat a companion holds.

**Not attempted:** choosing a Splat by tag. The joint plan's `splat-<addr>` sticker joins a
companion to a wand's game; it does not pin a Splat to a companion.
