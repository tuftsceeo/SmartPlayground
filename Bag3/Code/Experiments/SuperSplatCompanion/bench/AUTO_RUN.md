# Unattended Splat bench run (Bag3 experiment: super splat companion)

**Status (2026-12-23):** `auto_run.py` passes its off-device tests. **It has not run on hardware.**

**Question it answers:** how close together can two colour or note commands be before a Splat skips one?
It also counts presses our current driver loses.

## Physical setup (a person, about 10 minutes)

**Parts:** a laptop, a XIAO ESP32-C6 with only MicroPython v1.28.0 on it, an M5 StickS3, the Dexter light and
colour sensor, one charged Splat, a Grove cable you can modify, a dark cloth or box, two USB data cables.

**Why the red wire moves:** the Stick's Grove port supplies 5 V. The sensor board accepts 3.3 V or 5 V, but its
data lines probably follow its supply, and the Stick's data pins are 3.3 V parts. On 3.3 V, nothing goes over 3.3 V.

1. **Unplug** both boards from USB.
2. **Free** the red wire from the Stick end of the Grove cable. Leave black, white and yellow in the plug.
3. **Connect** that red wire to the C6's `3V3` pin. Not `5V`.
4. **Add** a wire from the C6's `GND` to the black Grove wire (or any Stick `GND`).
5. **Plug** the Grove cable into the sensor and the Stick.
6. **Lay** the sensor face down on the part of the Splat that lights up, and tape it there.
7. **Put** the Stick beside the Splat, not under the cloth's folds, so its microphone hears the notes.
8. **Cover** the Splat and sensor so no room light gets in.
9. **Switch off** every other Splat and every Splat companion nearby.
10. **Plug** both boards into the same laptop. Unplug other USB boards. Quit Thonny and browser tabs using USB.
11. **Stay** for the preflight (about 2 minutes). Then leave the room, quiet and with the door shut.

It plays two notes over and over for about 10 minutes. Animal sounds are sent at volume 0.

## Commands (the agent)

```bash
cd Bag3/Code/Experiments/SuperSplatCompanion/bench
python3 -m pip install mpremote numpy
python3 run_tests.py
python3 splat_bench.py ports
python3 auto_run.py --c6 PORT --stick PORT --preflight
python3 auto_run.py --c6 PORT --stick PORT
```

On a Mac put `caffeinate -i` before the last command, so the laptop does not sleep.

| Part of the full run | About |
|---|---|
| Look: services and replies | 0.5 min |
| Colours, 7 gaps from 20 to 150 ms | 10 min |
| Notes, 7 gaps from 20 to 150 ms | 10 min |
| Presses through the current driver (made-up taps) | 3.5 min |
| Colours again at a 15 ms radio interval, 3 short gaps | 3 min |

- **It asks nothing.** The sensor picks the Splat it lies on. Sensor gain and note volume are found by trial.
- **Failures:** each part gets two tries, reconnecting if needed. A failed part does not stop the others. No new
  try starts after 1.4 times `--minutes`.
- **Exit code:** 0 all parts good, 1 some failed or VOID, 2 nothing usable.
- **Results:** `runs/<time>_auto/`: `summary.md`, `commands_*.csv`, `raw_*.txt`.
- **Precision:** about 60 pairs per gap. No misses then means a true miss rate under about 5 %, not zero.
- **Never use `--grove-5v`** unless a person measured the sensor's data lines at 3.3 V with 5 V power.

## If the preflight fails

| Message | Check |
|---|---|
| Colour sensor NOT found | Red wire on `3V3`, shared ground, white and yellow seated in the Stick's plug |
| Sensor does not see the Splat | Sensor position; is another Splat on? |
| A colour reads too close to dark | Sensor position, cover |
| Not loud enough over the room | Move the Stick closer; quieter room |
| No Splat found | Splat on and charged; every companion off |
