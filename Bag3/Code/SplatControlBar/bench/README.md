# Splat Bar bench: four Splats on one C6

**Only a few boards with you?** [TRIP.md](TRIP.md) says what to pack and the order. **Other benches:** the bar's whole program on two bare boards: [TWO_BOARDS.md](TWO_BOARDS.md). How many Splats one C6 holds: [LINK_LIMIT.md](LINK_LIMIT.md). Whether a busy bar holds up a wand's Start: [START_DELAY.md](START_DELAY.md). Whether the knob bounces: [KNOB_LOG.md](KNOB_LOG.md). Card reader and knob on the same wires: [WIRES.md](WIRES.md).

**NOT VERIFIED ON HARDWARE.** Run only against made-up Splats so far (`tests/test_bench.py`).

**Question:** do sleeping, lost and returning Splats come back to their own spot during play, without slowing the others?

## You need

- **One XIAO C6** with stock MicroPython v1.28.0 and no `main.py` of its own. Onboard antenna; add `--external-antenna` only if one is fitted.
- **4 Splats,** switched on and left alone for 5 minutes, so they are asleep. Switch other Splats and Splat companions off.
- **No Stick, no beeps, no sound.** A Mac with `python3 -m pip install mpremote`. Quit Thonny.

## Run

```bash
python3 -m mpremote connect list        # find the C6
python3 four_splats.py --port PORT      # about 8 minutes, 3 to 5 of them waiting
```

`--no-sleep` skips part 5. The script copies 6 files into `/barbench` on the C6 and flashes nothing. Ctrl-C stops it and lets the Splats go.

## What you do, and what a pass looks like

| Part | You | Pass |
|---|---|---|
| 1. Joining | Tap one sleeping Splat at a time, when asked | They turn red, green, purple, yellow, in that order |
| 2. All four | Press each 3 times. White while pressed | The game got as many presses as you made |
| 3. Two missing | Switch red and green off. Press purple and yellow 5 times each | Same, and presses arrive as fast: half within 30 ms, slowest under 150 ms |
| 4. Coming back | Switch green on, then red | Each plays again within 5 s of being heard, in its old color |
| 5. Asleep | Wait about 3 minutes, then tap purple, then yellow | Same |

The script also checks that searching adds at most 50 ms to the time between a connected Splat's answers. The limits are at the top of `four_splats.py`; they are my choice, not measured needs.

**If the press counts differ,** the script says which side lost them: the Splat never announced the press, or the bar lost it.

## What it saves

`runs/<date>_<time>/`: `summary.md` (pass or fail, plus free memory, answer times and slowest loop with 0 to 4 Splats), `results.json` (every press and link change), and `raw.txt` (every line from the C6).
