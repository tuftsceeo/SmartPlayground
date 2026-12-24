# Super splat companion bench (Bag3 experiment)

**Status (2026-12-22):** Tool 1 (Stick check) and Tool 2 (Splat tester) are ready to run.
Tested off-device with made-up data only. **Nothing here has run on hardware.**

**Goal:** measure how fast a stock Splat accepts colour and sound commands. See "Automated bench" in
`../README.md`.

**To run everything with nobody in the room, use [AUTO_RUN.md](AUTO_RUN.md).** The steps below run the parts by hand.

**To check what the Splat says about its real button,** a person runs `python3 button_test.py --c6 PORT`
(about 1.5 minutes, C6 and Splat only) and follows the Splat's lights: blue, tap 5 times; green, press and hold
until dark. First good run: `runs/2026-12-23_185717_button/`. A held
button answers "down" every time it is asked, and is announced only when it changes.

## Old driver against new, silent: `ab_test.py`

**Status (2026-12-24):** one full hardware run with 4 Splats, nothing missing: `runs/2026-12-24_161114_ab/`.

**Question:** do the driver changes stop lost presses, with one Splat and with up to four?

- **Silent.** No note, sound or volume command is ever sent. Each is swapped for a harmless keepAlive just before
  the radio, so the driver's timing stays the same. The microphone is not used, so room noise does not matter.
- **Made-up taps, real links.** Nobody presses, and the real buttons are ignored.
- **Three versions, in turns:** old driver with the old Splat Piano (it paused 150 + 30 ms per press), old driver
  with the new Splat Piano (no pauses), new driver with the new Splat Piano.
- **Light check.** The Stick's colour sensor lies on one Splat and checks that each press's colour appears.
  The other Splats need no sensor and can sit anywhere near the C6.

**Set up:** as in [AUTO_RUN.md](AUTO_RUN.md), but leave all 1 to 4 test Splats switched on. Cover the sensor and its
Splat. Switch the Splats on last: they sleep after about 2 minutes without Bluetooth traffic.

```bash
git fetch origin claude/splat-library-cleanup
python3 ab_test.py --c6 PORT --stick PORT --grove-5v      # about 15 minutes
python3 ab_test.py --c6 PORT --skip-new                   # only the old driver, no sensor
```

It takes both driver versions from git by itself, and the summary names the commits. If the new driver renames
`SplatHub` or `SplatGroup`, change `CLASSES` in `ab_test.py`.

**Simulated with this same program** (80 taps of 60 ms per Splat, perfect radio):

| Splats | Old driver, old Piano | Old driver, new Piano | Reply fix only, new Piano | New driver (`e3058286`), new Piano |
|---|---|---|---|---|
| 1 | 21 of 80 lost | 2 of 80 | 3 of 80 | 0 of 80 |
| 4 | 234 of 320 lost | 201 of 320 | 189 of 320 | 0 of 320 |

So with one Splat the pauses are most of the problem; with four, the waiting inside the driver is.

## Real presses, silent: `press_test.py`

**Status (2026-12-24):** tested off-device only. Not run on hardware.

**Question:** does the driver lose presses that a person makes? `ab_test.py` cannot say: its taps are made up.

```bash
python3 press_test.py --c6 PORT --splats 4      # about 7 minutes, C6 and Splats only
```

- **The person** presses the blue Splat (left), then the yellow one (right), and so on to a count of 50, at a natural
  quick pace. No repeat press if a light does not respond. When every Splat goes dark the set is over. The next one
  starts by itself when blue and yellow come back. There are four sets.
- **A StickS3 can beep the pace** (`--stick PORT`): four clicks, then a high beep for each left press, a low one for
  each right press, a soft click to let go, and three long tones after 50. Park the Stick first, as in AUTO_RUN.md.
  At a slow pace the old driver may lose few presses, so the run then says little about old against new.
- **Do not say which driver is running** until all four are done. The program does not print it.
- **Driver loss** compares the Splats' own messages, noted before the driver sees them, with what the game saw. The
  person's count does not matter for it.
- **Two presses in a row on one side** may be a miss before the driver, or a foot bouncing.
- A set is void, and done once more, if a link drops, the log fills up or nobody presses for 3 minutes.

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

## Tool 2: test one Splat

**You need:**
- A XIAO ESP32-C6 with **only** MicroPython v1.28.0 on it. The tool refuses any other version, and any board
  that has its own `main.py`.
- One Splat, switched on. Switch off any companion that uses it.
- The Stick with its colour sensor, once Tool 1 has passed.

The tool lights Splats white one at a time and asks which one is yours.

1. **Plug in** the C6 and the Stick, then list the ports: `python3 splat_bench.py ports`
2. **Copy** the tester to the C6 (once, and again after any update): `python3 splat_bench.py setup --c6 PORT`
3. **Look** at what the Splat sends: `python3 splat_bench.py look --c6 PORT`
   It asks you to press the Splat for 10 seconds.
4. **Test colours,** short run: `python3 splat_bench.py colours --c6 PORT --stick PORT`
   Lay the sensor over the Splat and cover both, so no room light gets in.
5. **Test notes,** short run, in a quiet room: `python3 splat_bench.py notes --c6 PORT --stick PORT`
   If the Stick's microphone failed: `python3 -m pip install sounddevice`, then use `--laptop-mic` in place of
   `--stick PORT`.
6. **Test presses:** `python3 splat_bench.py presses --c6 PORT`
   It plays cat sounds. `--volume` sets how loud (0-255, default 60).
7. **Stop and send back** each run's `summary.md` from `runs/` before starting a long run.

**Real run:** add `--trials 300` to step 4 or 5. Colours take about 85 minutes and notes about 95. To halve
that, add `--response without`, which is how our driver writes today.

### Reading the results

- **VOID** means the 500 ms control pairs were not 100 %. Don't use the numbers. Check the light, the noise and
  the sensor position, then run again.
- **Shortest gap with no misses** is the answer the bench is for. With 300 pairs, no misses means the true miss
  rate is under about 1 %. A short run cannot tell you that.
- **Second skipped:** the first colour or note was still there at the end. **Neither:** nothing was there.
- **Refused by our stack:** the C6 never sent the command, so the Splat is not to blame.
- `commands.csv` has one line per command: time sent, real gap, and whether it was seen.

**The radio limits what this can show.** MicroPython asks for a radio interval of 30-50 ms, so two writes
20-40 ms apart can reach the Splat together. A miss there may be the radio's doing, not the Splat's. To
separate them, repeat a run with `--interval-ms 15` and compare.

### What the tool never does

- **It never sends `soundOff` or `allTasksOff`.** The C6 refuses them, and any command not on its list.
- **It does not run the untested commands by default** (`readBattery`, `identifySplat`, `flashLEDs`,
  `playLEDSequence`, `playRecordedSound`). `extras --user-confirmed` runs them one at a time, with a health
  check after each. **Agree to this first.** The command bytes are from our driver, but the values after them
  (duration 10, sound 1, identify byte 1) are our choice, because their meaning is unknown.
- **It does not change the shipped driver.** `setup` copies three of its files, unmodified, to `/ssbench` on
  the C6, for `presses` only.

## Not known until it runs on hardware

- Whether the scoring settles fast enough: it judges a colour 300 ms, and a note 150 ms, after the second write.
- Whether notes C and G sound different enough, and steady enough, to tell apart. Calibration stops the run if not.
- Whether a Splat plays two notes at once. The scoring accepts either.

## Files

| File | Runs on | What it is |
|---|---|---|
| `stick_check.py` | Laptop | Tool 1 |
| `stick_sense.py` | Stick | Sensor and microphone program, loaded into memory by the laptop |
| `splat_bench.py` | Laptop | Tool 2 |
| `c6_tester.py`, `c6_boot.py` | C6 | Bluetooth side of Tool 2 |
| `auto_run.py` | Laptop | The unattended run; see `AUTO_RUN.md` |
| `scoring.py` | Laptop | Decides seen, skipped or unclear, and writes the summary |
| `benchlib.py` | Laptop | USB links, clock matching, sensor data |
| `fake_boards.py`, `test_*.py` | Laptop | Off-device tests: `python3 run_tests.py` (about a minute) |
