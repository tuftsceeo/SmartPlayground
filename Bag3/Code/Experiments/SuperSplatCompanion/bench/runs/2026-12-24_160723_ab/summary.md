# Splat driver test: old against new

Bag3 experiment: super splat companion bench. Made-up taps, real Bluetooth links, no sound commands sent.

- **Splats:** 4
- **Old driver:** `5b552239`
- **New driver:** `9b3310b1`

## Result

- **Taking the pauses out of Splat Piano was not enough** with 4 Splats: 50.0 % still lost.
- **The new driver fixes it** with 4 Splats: 0.0 % lost.

## Presses

60 ms taps, about every 0.4 s on each Splat.

| Splats in the game | Version | Presses lost | Extra presses | Slowest loop (ms) |
|---|---|---|---|---|
| 1 | old driver, old Splat Piano | 7 of 20 (35.0 %), true rate under 55.8 % | 0 | 327 |
| 1 | old driver, new Splat Piano | 1 of 20 (5.0 %), true rate under 21.6 % | 0 | 154 |
| 1 | new driver, new Splat Piano | 0 of 20 (0.0 %), true rate under 13.9 % | 0 | 28 |
| 4 | old driver, old Splat Piano | 57 of 80 (71.2 %), true rate under 79.5 % | 0 | 357 |
| 4 | old driver, new Splat Piano | 40 of 80 (50.0 %), true rate under 59.7 % | 0 | 211 |
| 4 | new driver, new Splat Piano | 0 of 80 (0.0 %), true rate under 3.7 % | 0 | 36 |

## Commands

Notes went out as silent keepAlives.

| Splats in the game | Game | Version | Notes asked / sent | Colours asked / sent | Refused by our stack / sent later | Closest two commands (ms) |
|---|---|---|---|---|---|---|
| 1 | pauses | old driver, old Splat Piano | 13 / 13 | 13 / 13 | 0 / 0 | 50 |
| 4 | pauses | old driver, old Splat Piano | 23 / 23 | 23 / 23 | 0 / 0 | 50 |
| 1 | piano | old driver, new Splat Piano | 19 / 19 | 38 / 38 | 0 / 0 | 50 |
| 4 | piano | old driver, new Splat Piano | 40 / 40 | 78 / 78 | 0 / 0 | 50 |
| 4 | lights | old driver | 47 / 47 | 47 / 47 | 0 / 0 | 50 |
| 1 | piano | new driver, new Splat Piano | 20 / 20 | 40 / 40 | 0 / 0 | 44 |
| 4 | piano | new driver, new Splat Piano | 80 / 80 | 160 / 160 | 0 / 0 | 49 |
| 4 | lights | new driver | 48 / 48 | 48 / 48 | 0 / 0 | 45 |

## Colours seen by the sensor

120 ms taps, a new colour on each press, 4 Splats at once. The sensor watches one of them.

| Version | Taps | Game reacted | Colour appeared | Tap to colour, median / slowest (ms) |
|---|---|---|---|---|
| old driver | 12 | 11 | 11 | 181 / 580 |
| new driver | 12 | 12 | 12 | 138 / 592 |
