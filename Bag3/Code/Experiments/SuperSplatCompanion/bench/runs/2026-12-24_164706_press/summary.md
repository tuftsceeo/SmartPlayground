# Splat driver test: real presses

Bag3 experiment: super splat companion bench. A person pressed two Splats in turn, to beeps. The Splats played notes.

- **Old driver:** `5b552239`
- **New driver:** `9b3310b1`

## Set: set1

- **Version:** new driver, new Splat Piano
- **Splats connected:** 4
- **Pace:** 12 beeps, one every 10000 ms
- 12 of 12 beats seen by the game. No raw message: 0. Only in answers: 0. Lost by the driver: 0.
- Wrong side: 0. Extra presses: 0. Dropped links: 0. Commands refused: 0. Log overflow: 0.
- **Raw presses:** left 6, right 6, other 0
- **Raw to game:** median 14 ms, slowest 19 ms. Slowest loop 40 ms.
- **Before the driver:** no raw message for 0 of 12 (0.0 %), true rate under 22.1 %
- **The presses came** 979 ms after the beeps (median)

| Beat | Side | Seconds after the first high beep | First failing stage |
|---|---|---|---|
| - | - | - | none failed |

## Set: own

- **Version:** new driver, new Splat Piano
- **Splats connected:** 4
- **Pace:** no beeps
- 115 presses in the Splats' own messages (left 56, right 59). Lost by the driver: 1. Only in answers: 2.
- Same side twice in a row: 6. Extra presses: 3. Dropped links: 0. Commands refused: 0. Log overflow: 0.
- **Raw presses:** left 56, right 59, other 0
- **Raw to game:** median 15 ms, slowest 78 ms. Slowest loop 38 ms.
- **First side:** left. **Last side:** left. **Longest wait between presses:** 1.7 s
- **Right twice in a row** at 16.6 s, 0.4 s after the one before: a missed press on the other side, or a double press
- **Left twice in a row** at 28.9 s, 0.5 s after the one before: a missed press on the other side, or a double press
- **Right twice in a row** at 37.6 s, 1.7 s after the one before: a missed press on the other side, or a double press
- **Right twice in a row** at 41.9 s, 1.5 s after the one before: a missed press on the other side, or a double press
- **Right twice in a row** at 52.0 s, 0.5 s after the one before: a missed press on the other side, or a double press
- **Right twice in a row** at 55.7 s, 0.8 s after the one before: a missed press on the other side, or a double press
- **Lost by the driver:** left at 9.4 s
- **Extra press in the game:** right at 28.8 s
- **Extra press in the game:** right at 54.5 s
- **Extra press in the game:** left at 9.3 s
- **Pressed for:** 0.5 s, 0.5 s, 0.5 s, 0.6 s, 0.6 s, 0.8 s, 0.8 s, 0.8 s, 0.3 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.3 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 1.1 s, 1.2 s, 0.3 s, 0.1 s, 0.3 s, 0.2 s, 0.1 s, 0.4 s, 0.1 s, 0.2 s, 0.3 s, 0.2 s, 0.2 s, 1.2 s, 1.5 s, 0.9 s, 0.9 s, 0.9 s, 0.9 s, 1.2 s, 1.2 s, 1.0 s, 1.6 s, 0.4 s, 0.2 s, 0.3 s, 0.3 s, 0.2 s, 0.1 s, 0.2 s, 0.1 s, 0.7 s, 0.5 s, 0.7 s, 0.5 s, 0.6 s, 0.5 s, 0.6 s, 0.7 s, 0.7 s, 0.6 s, 0.7 s, 0.2 s, 0.2 s, 0.1 s, 0.1 s, 0.2 s, 0.2 s, 0.2 s, 0.1 s, 0.1 s, 0.1 s, 0.2 s, 0.2 s, 0.2 s, 0.1 s, 0.2 s, 0.2 s, 0.2 s, 1.2 s, 0.9 s, 0.2 s, 0.2 s, 0.1 s, 0.2 s, 0.2 s, 0.3 s, 0.3 s, 0.2 s, 0.2 s, 0.2 s, 0.2 s, 1.0 s, 1.0 s, 0.2 s, 0.1 s, 0.3 s, 0.4 s, 0.5 s, 0.4 s, 0.2 s, 0.1 s, 0.2 s, 0.2 s, 0.1 s, 0.2 s, 0.2 s, 0.1 s, 0.2 s, 0.9 s

Raw changes under 80 ms apart, merged by the driver on purpose: 1

## What the user reported

- After set1: every press played a note that lasted while it was held and stopped on release ("Yes, every one").
- After the own-pace set: "when was going very fast i think some of my taps were too light to register, for the most part the presses felt responsive and no notes were sustained much past release. way way better than the old splat piano"

## Reading the own-pace set by hand

Read from the raw messages in `results.json`. This corrects the numbers above.

- **Lost by the driver: 0 found.** The game saw 117 presses (left 56, right 61). The 1 lost and 3 extra above are counting faults:
  the log keeps only changes, so when a release announcement (03) is missing, the next 03 press does not show as a change.
- **Announcements (03) that seem to be missing: 3.** Two releases (left before 13.0 s, right before 58.3 s) and one whole press
  (right at 32.5 s, seen only in one 05 answer). Times are on the set's clock. The driver reported all three presses.
- **Right twice in a row: 6 times, left never.** Seconds after the first tap: 16.6, 37.6, 41.9, 52.0, 55.0, 55.7. Each is a left press
  that never arrived, or a double press on the right. The user thinks some very quick taps were too light. No video.
