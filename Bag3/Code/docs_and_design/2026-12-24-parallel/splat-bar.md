# Status note: Splat Bar

**Session:** Splat Bar. **Branch:** `claude/splat-control-bar`. **Updated:** 2026-12-29.
**NOT VERIFIED ON HARDWARE.** Files: `Bag3/Code/SplatControlBar/`. Design: its `SPEC.md`.

## Done

- Two-mode design approved by the user.
- Part 1: up to 4 Splats on one C6 with stock firmware (`lib/bar_splats.py`). Simulated only: Splats asleep at the start, dropping out in play, and returning to their own spots.
- **12 connections on one C6, the risk to settle first:** firmware built, and a bench that finds the limit with real or pretend Splats: `bench/LINK_LIMIT.md`. Simulated only, nothing flashed.
- `SPEC.md` and `CHANGES_NEEDED.md` corrected: the bar is a broker, no Splat tags, icon displays may ask too.
- **Colors follow the icon display** (user, 2026-12-29): purple = reading a card, a lost Splat double-blinks yellow, a crashed game, a card it can't read or doesn't know, and a bar fault are red. Simulated only. The main program, not built yet, must connect `Lights.card` and `Lights.failed` to the card reader (`on_card`, `on_bad`) and call `Lights.failed` after a crash.
- **Wand relay, both ends** (2026-12-25): `lib/bar_relay.py` and a draft wand library, `wand/splat_bar.py`. Simulated only: lost, repeated and late messages, two bars, 25 wands, restarts of either side, and the knob's "move" and "free". Fields and results: `SPEC.md` section 3. **No wand file was changed.**
- **Bench script for card reader and knob on the same wires:** `bench/WIRES.md`. Simulated only.
- Bench script for real Splats: `bench/README.md`. Not run yet.
- **What to pack and the order to run it in:** `bench/TRIP.md`.
- Three more bench scripts, simulated only: Start next to a busy bar (Bug Review D1, `bench/START_DELAY.md`), knob bounce (B2, `bench/KNOB_LOG.md`), and a light show while one Splat is carried out of range (its bench check 6, `link_limit.py --carry`).
- Reread of my newest code: one fault found and fixed. A Splat whose button messages could not be turned on stayed lit but deaf when the disconnect was refused too. **The shared driver has the same gap** (`_teardown` in `splat_link.py` forgets the connection); the bar handles it in its own file.
- Bug Review's Splat Bar findings (`8f889c57`): B1-B8 fixed, each with a test that failed before, except B8 (shell commands). D2-D5, D7, D8 are now in `SPEC.md`. D1 waits for the user, D6 is in `CHANGES_NEEDED.md`.
- Its Splat driver findings (`6546992e`): S2, S3, S8, S9, S10 are handled in `lib/bar_splats.py`; the shared driver is unchanged. S4 and S5 stay as they are.
- Earlier, simulated only: lights, knob, card reader, serial link, watchdog, a draft bar game.

## Next

- **Waiting for the user:** the 12-connection run, the 4-Splat run, D1 (its script measures it first; I recommend deciding after that), then "continue".
- If 12 fails: a second Bluetooth board, before any more of the bar is built.
- Then part 2: a bar game must drop presses made while it loads (S1). 12 spots, both main programs, the bench script for the reset wire.

## Needs from others

- **Systems engineer (#splat-button-bar):** if one C6 cannot hold 12: is there room and power in the case for a second Bluetooth XIAO C6, with main D8/D9 as its serial link and D10 to its EN pad?
- **Splat Testing:** nothing to do. If you run a script in `bench/`, please push its `runs/` folder.
- **Bug Review:** please review `lib/bar_relay.py`, `wand/splat_bar.py`, `lib/bar_splats.py`, `bench/` and the new knob filter in `lib/bar_knob.py`. All are newer than `b85685ea`.
- **Wand, Dial, Box, CrowPanel, Simulator (no owner):** the lists in `CHANGES_NEEDED.md`. Nothing is needed before part 2.
- **Splat companions (no owner):** two faults read in the shared hub and one in the card reader (O1), last section of `CHANGES_NEEDED.md`.

## Knowledge impact

| Item | State |
|---|---|
| Splat tags | Retired. The bar assigns Splats itself |
| Device type `splat_bar` | Designed, not finished |
| Game file `<slug>_bar.py`, `play(bar)` | Draft template and one example, simulated only |
| Bar game messages `bar_in`, `bar_role`, `bar_game`, `bar_say` | Designed, not coded for wands |
| Relay messages `bar_ask`, `bar_here`, `bar_give`, `bar_cmd`, `bar_state`, `bar_free` | Coded at both ends, simulated only. Fields in `SPEC.md` section 3; they may still change after a hardware test |

**Do not teach any of these to the chat model yet.**
