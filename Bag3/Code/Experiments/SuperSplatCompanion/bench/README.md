# Super splat companion bench (Bag3 experiment)

**Status (2026-12-22):** Tool 1 (Stick check) is ready to run. Tool 2 (Splat tester) is being built.
Tested off-device with made-up data only. **Nothing here has run on hardware.**

**Goal:** measure how fast a stock Splat accepts colour and sound commands. See "Automated bench" in
`../README.md`.

## Set up the laptop (once)

```bash
cd Bag3/Code/Experiments/SuperSplatCompanion/bench
python3 -m pip install mpremote numpy
```

Quit Thonny (Cmd-Q) and close any browser tab that uses a USB board.

## Tool 1: check the Stick and the colour sensor

Nothing is copied to the Stick. The program runs from memory, and a reset brings the Stick back.

1. **Plug in** the Stick by USB, **without the colour sensor**.
2. **Find** its port: `python3 stick_check.py ports`
3. **Run** `python3 stick_check.py mic PORT` and clap when it says so.
4. **Play** the `mic.wav` it names. Check that you hear the clap.
5. **Check the sensor's voltage before plugging it in.** Grove supplies 5 V, and the Stick's data pins are
   3.3 V parts. We could not confirm the voltage on the Dexter board's data lines. Do one of these:
   - **Look** for a "3.3V/5V" marking on the sensor board.
   - **Measure** SDA and SCL against GND, with the board powered from 5 V and GND only and its SDA and SCL
     not connected to the Stick. Each should read about 3.3 V, not 5 V.
   - Neither possible: stop and say so.
6. **Plug** the sensor into the Stick's Grove port.
7. **Run** `python3 stick_check.py all PORT` and answer its questions. It takes about 30 seconds.
8. **Reset** the Stick when done.

**Send back:** the text it printed, whether the white LED was off, and whether you heard the clap.
Each run also saves `report.json` in `runs/`.

| Result | What it means for Tool 2 |
|---|---|
| Both at once: PASS | Colour and sound can share one run |
| Both at once: FAIL | Colours and sounds become separate runs |
| Microphone: FAIL | The laptop microphone is used for sounds |

If a run crashes, the Grove 5 V setting can stay on, because M5's firmware saves it. Switch it off with
`python3 stick_check.py grove-off PORT`.

### What we know about the Stick, from M5's source (not from hardware)

- **Grove pins:** SDA = G9, SCL = G10. The tool tries both orders.
- **Grove 5 V** is off until software switches it on. The tool switches it on only after you answer yes.
- **Microphone:** M5's code sets up the Stick's ES8311 microphone and records in the background, so colour
  readings can continue meanwhile. `mic` shows whether the firmware on your Stick does this.
- **Firmware:** our records show MicroPython 1.27.0 (UIFlow2) on one Stick. The tool prints yours.

## Files

| File | Runs on | What it is |
|---|---|---|
| `stick_check.py` | Laptop | Tool 1 |
| `stick_sense.py` | Stick | Sensor and microphone program, loaded into memory by the laptop |
| `benchlib.py` | Laptop | USB links, clock matching, sensor data |
| `fake_boards.py`, `test_stick.py` | Laptop | Off-device tests: `python3 test_stick.py` (about 45 s) |
