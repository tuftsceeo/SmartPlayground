# Splat driver test: real presses

Bag3 experiment: super splat companion bench. A person pressed two Splats in turn, to beeps. The Splats played notes.

- **Old driver:** `5b552239`
- **New driver:** `9b3310b1`

## PROBLEMS

- practice new 10 1000: nobody pressed
- practice new 10 2000: the Stick did not play all its beeps: 

## Set: practice

- **Version:** new driver, new Splat Piano
- **Splats connected:** 4
- **Pace:** 10 beeps, one every 1000 ms
- 0 of 10 beats seen by the game. No raw message: 10. Only in answers: 0. Lost by the driver: 0.
- Wrong side: 0. Extra presses: 0. Dropped links: 0. Commands refused: 0. Log overflow: 0.
- **Raw presses:** left 0, right 0, other 0
- **Before the driver:** no raw message for 10 of 10 (100.0 %), true rate under 100.0 %
- **The presses came** 0 ms after the beeps (median)

| Beat | Side | Seconds after the first high beep | First failing stage |
|---|---|---|---|
| 1 | left | 0.0 | no raw message |
| 2 | right | 1.0 | no raw message |
| 3 | left | 2.0 | no raw message |
| 4 | right | 3.0 | no raw message |
| 5 | left | 4.0 | no raw message |
| 6 | right | 5.0 | no raw message |
| 7 | left | 6.0 | no raw message |
| 8 | right | 7.0 | no raw message |
| 9 | left | 8.0 | no raw message |
| 10 | right | 9.0 | no raw message |

## Set: practice

- **Version:** new driver, new Splat Piano
- **Splats connected:** 4
- **Pace:** 10 beeps, one every 2000 ms
- 1 of 9 beats seen by the game. No raw message: 8. Only in answers: 0. Lost by the driver: 0.
- Wrong side: 0. Extra presses: 0. Dropped links: 0. Commands refused: 0. Log overflow: 0.
- **Raw presses:** left 1, right 0, other 0
- **Raw to game:** median 21 ms, slowest 21 ms. Slowest loop 30 ms.
- **Before the driver:** no raw message for 8 of 9 (88.9 %), true rate under 99.4 %
- **The presses came** 650 ms after the beeps (median)

| Beat | Side | Seconds after the first high beep | First failing stage |
|---|---|---|---|
| 2 | right | 2.0 | no raw message |
| 3 | left | 4.0 | no raw message |
| 4 | right | 6.0 | no raw message |
| 5 | left | 8.0 | no raw message |
| 6 | right | 10.0 | no raw message |
| 7 | left | 12.0 | no raw message |
| 8 | right | 14.0 | no raw message |
| 9 | left | 16.0 | no raw message |

The user reported: they were not ready for the first practice, and could not tell the beeps apart in the second. Neither counts. In the second the blue Splat was pressed and not released before the set ended.
