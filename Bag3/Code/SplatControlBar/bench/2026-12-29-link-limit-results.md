# Splat Bar bench results: how many Splats one C6 holds (2026-12-29)

**Interim report.** The runs with 12 pretend Splats are done, including two 10-minute holds. No real Splat has been tried yet.

**One C6 can connect 12 Splats at once, but does not keep all 12 reliably.** All 12 were pretend Splats.

- **5 and 8 Splats:** held for 60 s in 3 of 3 runs, and every check passed.
- **12 Splats:** connections dropped in 3 of 5 runs. Each time the Splat was back within 5 s.
- **A slower connection interval did not fix it.** At 75 ms, a 60 s run had no drops, but the 10-minute hold lost one connection.
- **No press message was missing** in any run, among more than 7,700 presses in the 10-minute holds alone.

The steps, limits and fallbacks are in [LINK_LIMIT.md](LINK_LIMIT.md).

## Setup

- Three XIAO ESP32-C6 wands within about 1 m of each other, on their onboard antennas. One was the bar; the other two each acted as 6 Splats.
- All three ran `firmware/splat_bar_bt_12link_v1.28.0.bin`. Its checksum was OK, and each board reported `Splat bar BT 12-link`.
- Scripts from commit `6e80b0d8`, unchanged: `link_limit.py --each 6`, plus `--interval 75` for runs 2 and 5. For runs 4 and 5 a small wrapper set the hold to 600 s, for 12 Splats only.
- A scan before the first run heard no real Splats, and all connections in all five runs were to pretend ones.

## 12 Splats held for 60 s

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

Bold is over the limit. **The script marks all five runs, here and below, as FAIL.** Runs 2 and 3 pass on dropouts, missing presses and slowest press. They fail only on the slowest answer and the slowest loop. Those limits were chosen when the script was written, not measured needs.

With 8 Splats, the slowest loop was already 46 to 49 ms, close to the limit of 50.

## 12 Splats held for 10 minutes

| | Limit | Run 4, normal | Run 5, 75 ms |
|---|---|---|---|
| Dropped out | 0 | **2** | **1** |
| When, after the 12th joined | | 23 s | 223 s |
| Back after | | 4 to 5 s | 2 s |
| Press messages missing | 0 | 0 of 3,873 presses | 0 of 3,877 |
| Slowest press message to game | 150 ms | 131 ms | 122 ms |
| Commands given up | 0 | **35** | **30** |
| Question to answer, median | 60 ms over the time with 4 | 86 ms | 117 ms |
| Question to answer, slowest | 400 ms | **1447 ms** | **2657 ms** |
| Slowest loop | 50 ms | **89 ms** | **76 ms** |
| Bluetooth memory free | 20,000 bytes | 177,252 | 180,088 |

## What the drops look like

- At the normal interval, connections dropped in runs 1 and 4: two at a time, less than 0.1 s apart, 23 to 34 s after the 12th joined. At 75 ms, one dropped alone after 223 s.
- In run 1, one was on each pretending board. No pretending board logged a fault in any run. That points to the bar's side or to radio interference, not to a pretending board running out. **The cause is not known.**
- Commands were given up only in the runs that had a drop.
- Memory is not the limit: about 180 KB of Bluetooth memory stayed free.

## Not tested yet

- Real Splats: two are planned next, with 10 pretend ones. Twelve real Splats have not been tried.
- 9, 10 and 11 Splats for longer than 6 s. A run with 10 and 11 is in progress.
- Range, and whether one Splat going out of range disturbs the others (`--carry`).

## What it means for the bar

If a Splat leaving for 1 to 5 s during play is acceptable, one C6 may do. If it is not, 12 on one C6 is not proven, and the fallback in `LINK_LIMIT.md` is a second Bluetooth C6 with 6 Splats on each. 8 Splats on one C6 passed every check, for 60 s at a time.

The slower interval is not worth its cost on this evidence: it still dropped a connection, and the median answer took about 30 ms longer.
