# Status note: Splat Bar

**Session:** Splat Bar. **Branch:** `claude/splat-control-bar`. **Updated:** 2026-12-24.
**NOT VERIFIED ON HARDWARE.** Files: `Bag3/Code/SplatControlBar/`. Design: its `SPEC.md`.

## Done

- Two-mode design approved by the user.
- Part 1: up to 4 Splats on one C6 with stock firmware (`lib/bar_splats.py`). Simulated only: Splats asleep at the start, dropping out in play, and returning to their own spots.
- Bench script for real Splats: `bench/README.md`. Not run yet.
- Bug Review's Splat Bar findings (`8f889c57`): B1-B8 fixed, each with a test that failed before, except B8 (shell commands). D2-D5, D7, D8 are now in `SPEC.md`. D1 waits for the user, D6 is in `CHANGES_NEEDED.md`.
- Its Splat driver findings (`6546992e`): S2, S3, S8, S9, S10 are handled in `lib/bar_splats.py`; the shared driver is unchanged. S4 and S5 stay as they are.
- Earlier, simulated only: lights, knob, card reader, serial link, watchdog, a draft bar game.

## Next

- **Waiting for the user:** the bench run, then "continue".
- Then part 2: a bar game must drop presses made while it loads (S1). 12 spots, relay, both main programs, three more bench scripts.

## Needs from others

- **Splat Testing:** nothing to do. If you run `bench/four_splats.py`, please push its `runs/` folder.
- **Bug Review:** please review `lib/bar_splats.py`, `bench/` and the new knob filter in `lib/bar_knob.py`. All are newer than `b85685ea`.
- **Wand, Dial, Box, CrowPanel, Simulator (no owner):** the lists in `CHANGES_NEEDED.md`. Nothing is needed before part 2.
- **Splat companions (no owner):** two faults read in the shared hub and one in the card reader (O1), last section of `CHANGES_NEEDED.md`.

## Knowledge impact

| Item | State |
|---|---|
| Device type `splat_bar` | Designed, not finished |
| Game file `<slug>_bar.py`, `play(bar)` | Draft template and one example, simulated only |
| Bar game messages `bar_in`, `bar_role`, `bar_game`, `bar_say` | Designed, not coded for wands |
| Relay messages `bar_ask`, `bar_here`, `bar_give`, `bar_cmd`, `bar_state`, `bar_free` | Designed, not coded |

**Do not teach any of these to the chat model yet.**
