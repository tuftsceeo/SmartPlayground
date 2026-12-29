# Splat Bar bench results (2026-12-29): how many Splats one C6 holds, and a wand's Start near a busy bar

- **10 pretend and 2 real Splats:** all 12 stayed connected for 60 s, in one run.
- **12 pretend Splats:** all 12 connected in 10 of 10 runs. Splats dropped in 4 of the 10. There were 10 drops, all pretend Splats, and each was back within 5 s.
- **10 and 11 pretend Splats:** none dropped in one run of 150 s each.
- **5 and 8 pretend Splats:** none dropped in 3 of 3 runs of 60 s.
- **Presses:** no press message from a pretend Splat was missing in any run. Real Splats do not number their messages, so the script cannot tell whether one is missing.
- **A wand's Start near a busy bar:** with 7 messages a second, the wand's game started after about 14.5 s, against 0.7 s with none. Every game started.

The pretend Splat program has not been checked against real Splats, so the pretend results may not carry over to them.

This version replaces the earlier one from the same day, which gave the wrong boards for the drops in run 1.

The steps and limits are in [LINK_LIMIT.md](LINK_LIMIT.md) and [START_DELAY.md](START_DELAY.md).

## Setup

- Three XIAO ESP32-C6 wands within about 1 m of each other, on their onboard antennas, named here by USB port: 3101, 101 and 1101. They were not moved between runs.
- All three ran `firmware/splat_bar_bt_12link_v1.28.0.bin`. Its checksum was OK, and each board reported `Splat bar BT 12-link`.
- Scripts from commit `6e80b0d8`, unchanged. A small wrapper set the length of the 600 s and 150 s holds.
- One wand was the bar. The other two each acted as 6 pretend Splats, or 5 each in the run with real ones.
- The normal connection interval is 30 to 50 ms. Runs 2 and 5 used 75 ms.
- All three wands were restarted just before each of runs 6 to 11.

## Runs with 12 Splats

| Run | Bar | Splats | Interval | Hold | Drops | Commands given up | Presses |
|---|---|---|---|---|---|---|---|
| 1 | 3101 | 12 pretend | normal | 60 s | **2** | 44 | 381 |
| 2 | 3101 | 12 pretend | 75 ms | 60 s | 0 | 0 | 385 |
| 3 | 3101 | 12 pretend | normal | 60 s | 0 | 0 | 385 |
| 4 | 3101 | 12 pretend | normal | 600 s | **2** | 35 | 3,873 |
| 5 | 3101 | 12 pretend | 75 ms | 600 s | **1** | 30 | 3,877 |
| 6 | 3101 | 12 pretend | normal | 600 s | 0 | 0 | 3,876 |
| 7 | 3101 | 12 pretend | normal | 600 s | 0 | 0 | 3,879 |
| 8 | 3101 | 12 pretend | normal | 600 s | 0 | 0 | 3,877 |
| 9 | 101 | 12 pretend | normal | 600 s | **5** | 132 | 3,862 |
| 10 | 101 | 12 pretend | normal | 600 s | 0 | 0 | 3,879 |
| 11 | 3101 | 10 pretend, 2 real | normal | 60 s | 0 | 0 | 320 |

## Which Splats dropped

Splats are numbered in the order they joined. Times are after the 12th joined. The board was found by matching join times in the bar's log with the connection counts in each pretending board's log.

| Run | Splat | Kind | Board | Dropped at | Gone for |
|---|---|---|---|---|---|
| 1 | 7th | pretend | 101 | 33.5 s | 0.9 s |
| 1 | 11th | pretend | 101 | 33.6 s | 2.0 s |
| 4 | 3rd | pretend | 101 | 22.6 s | 3.9 s |
| 4 | 10th | pretend | 101 | 22.6 s | 4.6 s |
| 5 | 11th | pretend | 101 | 222.7 s | 1.8 s |
| 9 | 9th | pretend | 3101 | 85.2 s | 3.1 s |
| 9 | 10th | pretend | 3101 | 85.2 s | 3.9 s |
| 9 | 9th, again | pretend | 3101 | 241.8 s | 2.8 s |
| 9 | 1st | pretend | 3101 | 241.9 s | 1.3 s |
| 9 | 8th | pretend | 1101 | 242.0 s | 2.1 s |

In the 5 s before each drop or group of drops:

- The bar's Bluetooth began refusing commands less than 2 s before. The bar gave up on commands only in the runs with drops.
- No pretending board logged a fault.
- On both pretending boards, the longest time between two color commands rose to between 1.5 and 3.0 s, from about 1.0 to 1.1 s. It is logged every 2 s, so it may include time just after the drop.

## Timings with 12 Splats

The limits were picked when the script was written. They are not a measure of what a child would notice. The script marks a run as FAIL when any limit is passed; it marked all 11 runs, because the slowest loop was over 50 ms in each.

| Run | Slowest press message to game (limit 150 ms) | Question to answer, median | Question to answer, slowest (limit 400 ms) | Slowest loop (limit 50 ms) | Bluetooth memory free |
|---|---|---|---|---|---|
| 1 | 135 ms | 92 ms | 1324 ms | 97 ms | 180,492 |
| 2 | 77 ms | 116 ms | 445 ms | 71 ms | 180,144 |
| 3 | 66 ms | 88 ms | 540 ms | 69 ms | 180,396 |
| 4 | 131 ms | 86 ms | 1447 ms | 89 ms | 177,252 |
| 5 | 122 ms | 117 ms | 2657 ms | 76 ms | 180,088 |
| 6 | 106 ms | 88 ms | 643 ms | 82 ms | 180,232 |
| 7 | 80 ms | 86 ms | 352 ms | 86 ms | 180,244 |
| 8 | 91 ms | 84 ms | 338 ms | 82 ms | 177,128 |
| 9 | 109 ms | 88 ms | 1637 ms | 80 ms | 176,872 |
| 10 | 75 ms | 89 ms | 630 ms | 81 ms | 176,632 |
| 11 | 58 ms | 82 ms | 201 ms | 74 ms | 180,220 |

"Question to answer" was measured on the pretend Splats only.

## The two real Splats

- They joined 11th and 12th. The script waited 11.2 s for the first and 7.9 s for the second, including the time to switch on and tap them.
- The bar logged one press from the first and two from the second.

## Fewer than 12 pretend Splats

- **5 and 8,** 60 s each in runs 1 to 3: every check passed.
- **10 and 11,** 150 s each, in one separate run: no drops and no missing presses in 802 and 888 presses. The slowest loop was 67 and 70 ms, over the usual limit of 50 ms, which was raised for this run so that it would not stop the test.

## A wand's Start near a busy bar (question D1)

One spare C6 (port 3101) sent as many messages as a busy bar, and then the Start message that the Dial sends. The wand in port 1101 had its usual firmware from commit `415e776e`, with the buzzer turned down, and ran the Rainbow game. No real bar and no real Dial took part. The script was `start_delay.py`, unchanged, run twice.

| Messages a second | Run | Tries | Never started | Typical start | Slowest start |
|---|---|---|---|---|---|
| 0 | 1 | 10 | 0 | 0.69 s | 1.03 s |
| 0 | 2 | 5 | 0 | 0.67 s | 0.92 s |
| 1 | 2 | 5 | 0 | 1.19 s | 1.24 s |
| 2 | 2 | 5 | 0 | 1.19 s | 1.20 s |
| 4 | 2 | 5 | 0 | 9.69 s | 9.71 s |
| 7 | 1 | 10 | 0 | 14.49 s | 14.65 s |
| 7 | 2 | 5 | 0 | 14.49 s | 14.52 s |

The script's limits are no Start lost, the slowest under 5 s, and a typical Start at most 1 s slower than with no messages. 1 and 2 messages a second were within them; 4 and 7 were not. `START_DELAY.md` takes 7 messages a second as a bar with three busy groups.

## Not tested

- Two real Splats for longer than 60 s, and more than two real Splats.
- Range, and whether one Splat going out of range disturbs the others (`--carry`).
- A wand's Start near a real bar, with a real Dial, or with more than one wand.
