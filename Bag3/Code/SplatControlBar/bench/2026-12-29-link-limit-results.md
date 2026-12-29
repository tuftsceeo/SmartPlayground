# Splat Bar bench results: how many Splats one C6 holds (2026-12-29)

**Interim report.** Two 10-minute holds were still running and no real Splat had been tried when this was written.

**So far: one C6 can connect 12 Splats at once, but not yet reliably at the normal connection interval.** All 12 were pretend Splats.

- **5 and 8 Splats:** held for 60 s in 3 of 3 runs, and every check passed.
- **12 Splats, normal interval (30 to 50 ms):** 2 of 3 runs lost two connections, about 23 to 34 s after the 12th joined. In both, the two Splats came back.
- **12 Splats, 75 ms interval:** nothing dropped, but that is one run of 60 s.
- **No press message was missing** in the three finished runs.

The steps, limits and fallbacks are in [LINK_LIMIT.md](LINK_LIMIT.md).

## Setup

- Three XIAO ESP32-C6 wands within about 1 m of each other, on their onboard antennas. One was the bar; the other two each acted as 6 Splats.
- All three ran `firmware/splat_bar_bt_12link_v1.28.0.bin`. Its checksum was OK, and each board reported `Splat bar BT 12-link`.
- Scripts from commit `6e80b0d8`, unchanged: `link_limit.py --each 6`, plus `--interval 75` for the second run.
- A scan before the first run heard no real Splats, and all connections in the finished runs were to pretend ones.

## Finished runs, with 12 Splats held for 60 s

| | Limit | Run 1, normal | Run 2, 75 ms | Run 3, normal |
|---|---|---|---|---|
| Dropped out | 0 | **2** | 0 | 0 |
| Press messages missing | 0 | 0 of 381 presses | 0 of 385 | 0 of 385 |
| Slowest press message to game | 150 ms | 135 ms | 77 ms | 66 ms |
| Commands given up | 0 | **44** | 0 | 0 |
| Question to answer, median | 60 ms over the time with 4 | 92 ms | 116 ms | 88 ms |
| Question to answer, slowest | 400 ms | **1324 ms** | **445 ms** | **540 ms** |
| Slowest loop | 50 ms | **97 ms** | **71 ms** | **69 ms** |
| Bluetooth memory free | 20,000 bytes | 180,492 | 180,144 | 180,396 |

Bold is over the limit. **The script marks all three runs as FAIL.** Runs 2 and 3 pass on dropouts, missing presses and slowest press. They fail only on the slowest answer and the slowest loop. Those limits were chosen when the script was written, not measured needs.

With 8 Splats, the slowest loop was already 46 to 49 ms, close to the limit of 50.

## The 10-minute hold, still running

At the normal interval, this run lost two connections 23 s after the 12th joined. Both were back within 5 s. The script counts any further drops until the end. The same hold at 75 ms is queued after it.

## What the drops look like

- In both runs the two connections dropped almost together, 0.04 to 0.06 s apart.
- In run 1, one was on each pretending board, and neither board logged a fault. That points to the bar's side or to radio interference, not to a pretending board running out. **The cause is not known.**
- Memory is not the limit: about 180 KB of Bluetooth memory stayed free.

## Not tested yet

- Real Splats: two are planned next, with 10 pretend ones. Twelve real Splats have not been tried.
- 12 Splats for 10 minutes at 75 ms.
- Range, and whether one Splat going out of range disturbs the others (`--carry`).

## What it means for the bar

It is too early to choose between one Bluetooth C6 and two. If the 75 ms hold stays free of drops, a slower interval may be enough; its median answer took about 25 ms longer. If it drops too, the fallback in `LINK_LIMIT.md` is a second Bluetooth C6, with 6 Splats on each.
