# Status note: Splat Bar

**Session:** Splat Bar. **Branch:** `claude/splat-control-bar`. **Updated:** 2027-01-02.
**NOT VERIFIED ON HARDWARE.** Files: `Bag3/Code/SplatControlBar/`. Design: its `SPEC.md`.

## Done

- **The sharing rules** (user, 2027-01-02; `SPEC.md` section 2), simulated only: bar games get an exact number of Splats, a refused Start leaves the running game alone, every Splat keeps its light, lost Splats are replaced after 10 s, games count from 0, and the knob's menu is Switch, Release, Reset, Unpair, Cancel. One test per rule: `tests/test_rules.py`.
- **From the review,** 2027-01-02: `bench/two_boards.py` keeps the reset wire quiet; a `claim@` card gives the bar a class label; `tests/test_hour.py` no longer fails by chance.
- **Both programs run in MicroPython v1.28.0 on a computer** (`tests/upy_boards.py`), not only in ordinary Python.
- **Both boards have a complete program** (2027-01-02), simulated only: `boards/`, `lib/bar_main.py`, `lib/bar_bluetooth.py` and what they load. 12 Splats, bar games, relay, knob, card reader, serial link, ESP-NOW, watchdogs, reset wire.
- **Simulated hours pass** (`tests/test_hour.py`): 20 of 20 (seeds 1 to 20, 2027-01-02), no retries. 12 Splats and a spare, two wands alone and a group, bar games, cards, every knob action, Splats lost and replaced, each board restarted once, the cable off for 4 s. Of about 219,000 presses on a Splat in use none was missing or doubled, apart from presses on their way at a restart, a cut, a change of holder or a Splat leaving.
- **12 on one C6 held for an hour** (2027-01-01, branch `claude/splat-12-devices`): no drops. 12 is now the default.
- **Decided by the user, 2027-01-02:** the relay is on by default, and wands keep their Splats when a bar game starts; a bar fault is red; a game card starts the game only on the bar; a press on a Splat nobody has does nothing; the reset wire will be added (not on the r12 sheet).
- **Bench script for both programs on two bare boards:** `bench/TWO_BOARDS.md`. Simulated only.
- Two-mode design approved by the user.
- Part 1: up to 4 Splats on one C6 with stock firmware (`lib/bar_splats.py`). Simulated only: Splats asleep at the start, dropping out in play, and returning to their own spots.
- **12 connections on one C6:** firmware built, and a bench that finds the limit with real or pretend Splats: `bench/LINK_LIMIT.md`.
- `SPEC.md` and `CHANGES_NEEDED.md` corrected: the bar is a broker, no Splat tags, icon displays may ask too.
- **Colors follow the icon display** (user, 2026-12-29): purple = reading a card, a lost Splat double-blinks yellow, a crashed game, a card it can't read or doesn't know, and a bar fault are red. Simulated only.
- **Wand relay, both ends** (2026-12-25): `lib/bar_relay.py` and a draft wand library, `wand/splat_bar.py`. Simulated only: lost, repeated and late messages, two bars, 25 wands, restarts of either side, and the knob. Fields and results: `SPEC.md` section 3. **No wand file was changed.**
- **Bench script for card reader and knob on the same wires:** `bench/WIRES.md`. Simulated only.
- Bench script for real Splats: `bench/README.md`. Not run yet.
- **What to pack and the order to run it in:** `bench/TRIP.md`.
- Three more bench scripts, simulated only: Start next to a busy bar (Bug Review D1, `bench/START_DELAY.md`), knob bounce (B2, `bench/KNOB_LOG.md`), and a light show while one Splat is carried out of range (its bench check 6, `link_limit.py --carry`).
- Reread of my newest code: one fault found and fixed. A Splat whose button messages could not be turned on stayed lit but deaf when the disconnect was refused too. **The shared driver has the same gap** (`_teardown` in `splat_link.py` forgets the connection); the bar handles it in its own file.
- Bug Review's Splat Bar findings (`8f889c57`): B1-B8 fixed, each with a test that failed before, except B8 (shell commands). D2-D5, D7, D8 are now in `SPEC.md`. D1 waits for the user, D6 is in `CHANGES_NEEDED.md`.
- Its Splat driver findings (`6546992e`): S2, S3, S8, S9, S10 are handled in `lib/bar_splats.py`; the shared driver is unchanged. S4 and S5 stay as they are.
- Earlier, simulated only: lights, knob, card reader, serial link, watchdog, a draft bar game.

## Next

- **Waiting for the user:** the two-board run (`bench/TWO_BOARDS.md`) and the Start-delay run (D1, more important now that the relay is on by default).
- Then: rings, knob and reader on the main board, and the wand's side of bar games.
- If 12 doesn't hold in the real bar: a second Bluetooth board.

## Needs from others

- **Systems engineer (#splat-button-bar):** only if 12 doesn't hold in the real bar: is there room and power in the case for a second Bluetooth XIAO C6, with main D8/D9 as its serial link and D10 to its EN pad?
- **Splat Testing:** nothing to do. If you run a script in `bench/`, please push its `runs/` folder.
- **Bug Review:** please review `lib/bar_relay.py`, `wand/splat_bar.py`, `lib/bar_splats.py`, `bench/` and the new knob filter in `lib/bar_knob.py`. All are newer than `b85685ea`. New since: `lib/bar_main.py`, `bar_game.py`, `bar_far.py`, `bar_bluetooth.py`.
- **Wand, Dial, Box, CrowPanel, Simulator (no owner):** the lists in `CHANGES_NEEDED.md`. The Dial's and Box's list comes first: without it a bar can't fetch games.
- **Splat companions (no owner):** two faults read in the shared hub and one in the card reader (O1), last section of `CHANGES_NEEDED.md`.

## Knowledge impact

| Item | State |
|---|---|
| Splat tags | Retired. The bar assigns Splats itself |
| Device type `splat_bar` | The bar reports it. Simulated only; no hub knows it yet |
| Game file `<slug>_bar.py`, `play(bar)` | Draft template and one example, simulated only. `BAR_SPLATS` is the exact number it gets, and required. Splats are numbered from 0: `bar.splats()` |
| Bar game messages `bar_in`, `bar_role`, `bar_game`, `bar_say`, `bar_ok`, `bar_tell` | Coded on the bar, not for wands |
| Relay messages `bar_ask`, `bar_here`, `bar_give`, `bar_cmd`, `bar_state`, `bar_free` | Coded at both ends, simulated only. Fields in `SPEC.md` section 3; they may still change after a hardware test |

**Do not teach any of these to the chat model yet.**
