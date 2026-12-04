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
keywords: [pairing, first come, sleep, keepAlive, Splat, companion, reset, BLE]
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

**Workaround for the play session:** wake all Splats, then reset the companions. Use Find Me to see
which Splat a companion holds.

**Not attempted:** choosing a Splat by tag. The joint plan's `splat-<addr>` sticker joins a
companion to a wand's game; it does not pin a Splat to a companion.
