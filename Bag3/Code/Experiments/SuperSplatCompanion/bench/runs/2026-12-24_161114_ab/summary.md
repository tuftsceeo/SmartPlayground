# Splat driver test: old against new

Bag3 experiment: super splat companion bench. Made-up taps, real Bluetooth links, no sound commands sent.

- **Splats:** 4
- **Old driver:** `5b552239`
- **New driver:** `9b3310b1`

## Result

- **Taking the pauses out of Splat Piano was not enough** with 4 Splats: 63.6 % still lost.
- **The new driver fixes it** with 4 Splats: 0.0 % lost.

## Presses

60 ms taps, about every 0.4 s on each Splat.

| Splats in the game | Version | Presses lost | Extra presses | Slowest loop (ms) |
|---|---|---|---|---|
| 1 | old driver, old Splat Piano | 67 of 200 (33.5 %), true rate under 39.4 % | 0 | 328 |
| 1 | old driver, new Splat Piano | 4 of 200 (2.0 %), true rate under 4.5 % | 0 | 155 |
| 1 | new driver, new Splat Piano | 0 of 200 (0.0 %), true rate under 1.5 % | 0 | 31 |
| 4 | old driver, old Splat Piano | 595 of 800 (74.4 %), true rate under 76.9 % | 0 | 382 |
| 4 | old driver, new Splat Piano | 509 of 800 (63.6 %), true rate under 66.4 % | 0 | 215 |
| 4 | new driver, new Splat Piano | 0 of 800 (0.0 %), true rate under 0.4 % | 0 | 40 |

## Commands

Notes went out as silent keepAlives.

| Splats in the game | Game | Version | Notes asked / sent | Colours asked / sent | Refused by our stack / sent later | Closest two commands (ms) |
|---|---|---|---|---|---|---|
| 1 | pauses | old driver, old Splat Piano | 68 / 68 | 68 / 68 | 0 / 0 | 50 |
| 4 | pauses | old driver, old Splat Piano | 100 / 100 | 100 / 100 | 0 / 0 | 50 |
| 1 | piano | old driver, new Splat Piano | 99 / 99 | 198 / 198 | 0 / 0 | 50 |
| 4 | piano | old driver, new Splat Piano | 145 / 145 | 346 / 346 | 0 / 0 | 50 |
| 4 | lights | old driver | 48 / 48 | 48 / 48 | 0 / 0 | 50 |
| 1 | piano | new driver, new Splat Piano | 100 / 100 | 200 / 200 | 0 / 0 | 44 |
| 4 | piano | new driver, new Splat Piano | 400 / 400 | 800 / 800 | 0 / 0 | 48 |
| 4 | lights | new driver | 48 / 48 | 48 / 48 | 0 / 0 | 49 |
| 1 | piano | new driver, new Splat Piano | 100 / 100 | 200 / 200 | 0 / 0 | 44 |
| 4 | piano | new driver, new Splat Piano | 400 / 400 | 800 / 800 | 0 / 0 | 47 |
| 4 | lights | new driver | 48 / 48 | 48 / 48 | 0 / 0 | 45 |
| 1 | pauses | old driver, old Splat Piano | 65 / 65 | 65 / 65 | 0 / 0 | 50 |
| 4 | pauses | old driver, old Splat Piano | 105 / 105 | 105 / 105 | 0 / 0 | 50 |
| 1 | piano | old driver, new Splat Piano | 97 / 97 | 194 / 194 | 0 / 0 | 50 |
| 4 | piano | old driver, new Splat Piano | 146 / 146 | 351 / 351 | 0 / 0 | 50 |
| 4 | lights | old driver | 47 / 47 | 47 / 47 | 0 / 0 | 50 |

## Colours seen by the sensor

120 ms taps, a new colour on each press, 4 Splats at once. The sensor watches one of them.

| Version | Taps | Game reacted | Colour appeared | Tap to colour, median / slowest (ms) |
|---|---|---|---|---|
| old driver | 24 | 24 | 23 | 172 / 659 |
| new driver | 24 | 24 | 23 | 133 / 628 |
