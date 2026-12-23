# Unattended Splat bench run (Bag3 experiment: super splat companion)

**Status (2026-12-23):** `auto_run.py` has completed one full hardware run, 7 of 7 parts good: `runs/2026-12-23_160932_auto/`.
The attempt before it (`160712`), on the first connection after a power cycle, failed both checks.

**Question it answers:** how close together can two colour or note commands be before a Splat skips one?
It also counts presses our current driver loses.

## Physical setup (a person, about 10 minutes)

**Parts:** a laptop, a XIAO ESP32-C6 with only MicroPython v1.28.0 on it, an M5 StickS3, the Dexter light and
colour sensor, one charged Splat, a Grove cable, a dark cloth or box, two USB data cables.

**Sensor power:** the sensor plugs straight into the Stick, so it runs on 5 V and every command needs
`--grove-5v`. From photos of the board, its data lines are probably pulled up to 5 V through 10 kOhm. The Stick's
pins are 3.3 V parts, so this is out of spec, at roughly 0.15 mA per pin. The user chose this on 2026-12-23.
The in-spec alternative: move the cable's red wire to the C6's `3V3` pin, join C6 and Stick `GND`, and leave out
`--grove-5v`.

1. **Unplug** both boards from USB.
2. **Unplug** the card reader from the Stick, if it was a Broadcast Box.
3. **Plug** the Grove cable into the sensor and the Stick.
4. **Tape** the sensor face down (the side with the white LED) on the part of the Splat that lights up.
5. **Put** the Stick beside the Splat, clear of the cloth, so its microphone hears the notes.
6. **Cover** the Splat and sensor so no room light gets in.
7. **Switch off** every other Splat and every Splat companion nearby.
8. **Plug** both boards into the same laptop. Unplug other USB boards. Quit Thonny and browser tabs using USB.
9. **Wait** until the agent says it is ready, then switch the Splat off and on. It sleeps after about 2 minutes
   without Bluetooth traffic, and only a power cycle wakes it.
10. **Stay** until the check passes (about 2 minutes). Then leave the room, quiet and with the door shut.

It plays two notes over and over for about 10 minutes. Animal sounds are sent at volume 0.

## Commands (the agent)

```bash
cd Bag3/Code/Experiments/SuperSplatCompanion/bench
python3 -m pip install mpremote numpy
python3 run_tests.py
python3 splat_bench.py ports
python3 stick_check.py park PORT          # the Stick
python3 auto_run.py --c6 PORT --stick PORT --grove-5v --preflight
python3 auto_run.py --c6 PORT --stick PORT --grove-5v
```

**A Stick that was a Broadcast Box:** `park` renames its `main.py` to `main_parked.py`, puts a one-line stub in
its place and restarts it, so the Box program does not hold the radio, microphone and Grove port. Nothing else on
it changes: the bench program runs from memory. When finished:

```bash
python3 stick_check.py restore PORT       # the Stick is a Broadcast Box again
```

Then unplug the sensor and plug the card reader back in.

On a Mac put `caffeinate -i` before the last `auto_run.py` command, so the laptop does not sleep.

| Part of the full run | About |
|---|---|
| Look: services and replies | 0.5 min |
| Colours, 7 gaps from 20 to 150 ms | 10 min |
| Notes, 7 gaps from 20 to 150 ms | 10 min |
| Presses through the current driver (made-up taps) | 3.5 min |
| Colours again at a 15 ms radio interval, 3 short gaps | 3 min |

- **The Splat is kept awake:** the C6 sends a heartbeat after 3 s of quiet, and stays connected for up to 3 hours
  after the program ends or crashes. So a rerun can start with nobody there. Start it directly: do not reset or
  unplug the C6, or run other commands on its port first.
- **The full run starts with the preflight check.** It prints `READY` when the room can be left. If a check
  fails it stops, unless `--keep-going` is given.
- **It asks nothing.** The sensor picks the Splat it lies on. Sensor gain and note volume are found by trial.
- **Failures:** each part gets two tries, reconnecting if needed. A failed part does not stop the others. No new
  try starts after 1.4 times `--minutes`.
- **Exit code:** 0 all parts good, 1 some failed or VOID, 2 nothing usable.
- **Results:** `runs/<time>_auto/`: `summary.md`, `commands_*.csv`, `raw_*.txt`.
- **Precision:** about 60 pairs per gap. No misses then means a true miss rate under about 5 %, not zero.
- **After a crash** the Stick can keep its Grove 5 V on: `python3 stick_check.py grove-off PORT`.

## If the preflight fails

| Message | Check |
|---|---|
| Colour sensor NOT found | Is `--grove-5v` there? Are both ends of the Grove cable fully in? |
| Sensor does not see the Splat | Sensor position; is another Splat on? |
| A colour reads too close to dark | Sensor position, cover |
| Not loud enough over the room | Move the Stick closer; quieter room |
| No Splat found | Asleep: switch the Splat off and on. Charged; every companion off |
