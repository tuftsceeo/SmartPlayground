# Splat Bar bench: does the knob's switch bounce? (B2)

**NOT VERIFIED ON HARDWARE.** Run only against a made-up knob so far (`tests/test_knob_log.py`).

**Question:** does one press of the SparkFun Twist look like two? The Twist's own firmware does not filter bounce, and nobody has measured it. The bar's knob code has a filter; this also tests that on real presses.

## You need

- **The SparkFun Qwiic Twist,** and one XIAO C6 with MicroPython and no `main.py` of its own.
- **Four wires:** 3V3, GND, SDA to pad D4 (GPIO22), SCL to pad D5 (GPIO23), as in the bar. Other pins or boards: `--sda` and `--scl` with the GPIO numbers.
- A Mac with `python3 -m pip install mpremote`. Quit Thonny. Leave the PN532 reader off the wires for this one.

## Do

```bash
python3 -m mpremote connect list
python3 knob_log.py --port PORT       # about 2 minutes
```

**Press the knob 50 times,** the way you normally would, and count. Don't turn it. Then press Enter and type your count. Nothing is saved on the board.

## What a result means

| Result | Means |
|---|---|
| **PASS: no bounce seen** | The filter does no harm. Nothing to change |
| **PASS: the switch bounces** | The filter is needed and works |
| **FAIL** | The bar's code found another number of presses than you made. If you may have miscounted, run it again; else give me `raw.txt` |
| **NO RESULT** | The knob or the USB link dropped out too often. Check the wires |

A bounce on letting go that is over within 10 ms does not show in the log. The bar reads just as often, so it can't see it either.

Results: `runs/<date>_<time>_knob/`: `summary.md`, `results.json` (each bounce with its time) and `raw.txt` (every read). `python3 knob_log.py --again runs/<folder>/raw.txt --made 50` judges an old log anew after the knob code changed.
