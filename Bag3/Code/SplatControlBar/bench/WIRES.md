# Splat Bar bench: card reader and knob on the same two wires (B3)

**NOT VERIFIED ON HARDWARE.** Run only against a made-up reader and knob so far (`tests/test_wires.py`).

**Question:** in the bar, the PN532 card reader and the SparkFun Twist share two I2C wires. Does reading a card make the bar miss a press or a turn, or does the knob spoil a card read?

## You need

- **One XIAO C6** with MicroPython and no `main.py` of its own.
- **PN532 reader,** its two small switches set to **I2C**, and the **SparkFun Qwiic Twist.**
- **Four wires to each of them, joined:** 3V3, GND, SDA to pad D4 (GPIO22), SCL to pad D5 (GPIO23), as in the bar. Other pins or boards: `--sda` and `--scl` with the GPIO numbers.
- **One game card** that works on the wands, and a pencil mark on the knob.
- A Mac with `python3 -m pip install mpremote`. Quit Thonny.

## Do

```bash
python3 -m mpremote connect list
python3 wires.py --port PORT       # about 3 minutes
```

It copies 6 files into `/barbench` on the board and flashes nothing.

| Part | You | Pass |
|---|---|---|
| 1. Hands off | Nothing, for 20 s | No card, press or turn is made up |
| 2. Card only | Tap the card 10 times. Lift it and wait 2 s each time | As many reads as taps; the knob stays quiet |
| 3. Card and presses | Press the knob 10 times, any pace, while the other hand keeps tapping the card | As many presses as you made |
| 4. Card and turning | Turn the knob one full turn to the right, slowly, while the other hand taps the card | 24 steps, 1 more or less, counting up |

**In every part,** both devices must answer every time, and the knob may never go unread for more than 100 ms. These limits are my choice, not a measured need.

## What a result means

| Result | Means |
|---|---|
| **PASS** | One pair of wires is enough. Solder as planned |
| **Did not answer** | Check plugs and wire length first, then run it again. If it stays, the two need separate wires or a slower clock |
| **Knob unread too long** | The reader holds the wires. Send me `raw.txt`: the summary's table shows which device was slow |
| **Counts DOWN** | The knob turns the pointer the wrong way. One line to change |
| **Presses or taps differ** | If you may have miscounted, run it again. Else send me `raw.txt` |

**Not in this test:** the 96 lights and the radio, which run in the same loop later.

Results: `runs/<date>_<time>_wires/`: `summary.md`, `results.json` and `raw.txt`.
