# Splat Bar: what to pack, and what to run in order

**NOT VERIFIED ON HARDWARE.** All scripts pass in simulation only. Each step's own page says what a pass looks like.

**Done since:** 12 on one C6 held for an hour (2027-01-01, `SPEC.md` section 6), so step 3 is no longer needed. **Next is a new run with two boards:** [TWO_BOARDS.md](TWO_BOARDS.md).

**You packed 2 Splats:** skip step 1, it needs 4. Step 2 runs with `--real 2`. For 12 in step 3 you need **3 boards that act as Splats**, so 4 boards in all.

**Short on time or space? Pack for 12 and do only step 3.** It decides whether the bar can be built as designed.

## Pack

**For every run:** the Mac, 1 XIAO C6 to test (its flash gets erased in step 3; a spare wand will do), and a USB **data** cable for each board. For 8 and 12, a USB hub, powered if you have one.

| To reach | Boards that act as Splats | Real Splats | Boards in all |
|---|---|---|---|
| 5 | 1 | 1 | 2 |
| 8 | 1 | 4 | 2 |
| 8, no Splats | 2 | 0 | 3 |
| **12** | **2** | **4** | **3** |
| **12, with your 2 Splats** | **3** | **2** | **4** |
| 12, no Splats | 3 | 0 | 4 |

- **Boards that act as Splats:** any ESP32-C6 or S3 with MicroPython, wands too. Nothing is saved on them. No M5 devices.
- **Take one board more than you need.** If fewer than 4 links work on one, the spare fills the gap.
- **Best if the C6 to test** has stock MicroPython v1.28.0 and no `main.py`. Steps 1, 2 and 4 then need no flashing.
- **For step 4:** 1 wand that has the Rainbow game. **For step 5:** the SparkFun Twist and 4 wires. **For step 6:** also the PN532 reader and a game card.

**While you have internet:**

```bash
python3 -m pip install mpremote esptool
git fetch && git switch claude/splat-control-bar
cd Bag3/Code/SplatControlBar/firmware && shasum -a 256 -c *.sha256      # must say OK
```

## Run, in this order

Quit Thonny. Switch other Splats, companions and hubs off. Find ports with `python3 -m mpremote connect list`. Run everything from `SplatControlBar/bench/`.

**Is your C6 to test a wand, or not on v1.28.0?** Start with step 3. Then do steps 1 and 2 before you put its old program back.

1. **4 real Splats** (8 minutes, no flashing): [README.md](README.md)

   ```bash
   python3 four_splats.py --port PORT
   ```

2. **Carry one away** (6 minutes, no flashing). 2 Splats are enough: [LINK_LIMIT.md](LINK_LIMIT.md), "Light show"

   ```bash
   python3 link_limit.py --port PORT --real 2 --carry        # --real 4 if you have them
   ```

3. **12 at once** (about 25 minutes). Save the C6, install our firmware and put the old one back later: steps 1, 2 and 4 of [LINK_LIMIT.md](LINK_LIMIT.md). In between, run the line that fits what you have:

   ```bash
   python3 link_limit.py --port PORT --pretend PORT1 PORT2 --real 4 --carry    # 12
   python3 link_limit.py --port PORT --pretend PORT1 PORT2 PORT3 --real 2 --target 12 --carry    # 12, with 2 Splats
   python3 link_limit.py --port PORT --pretend PORT1 PORT2 PORT3               # 12, no Splats
   python3 link_limit.py --port PORT --pretend PORT1 --real 4 --carry          # 8
   python3 link_limit.py --port PORT --pretend PORT1 --real 1 --carry          # 5
   ```

   **If it fails,** run the same line once more with `--interval 75`.

4. **Busy bar and the Start button** (6 to 12 minutes, touch nothing). PORT1 is a board without a `main.py`, so not a wand: [START_DELAY.md](START_DELAY.md)

   ```bash
   python3 start_delay.py --spare PORT1 --wand PORT2
   ```

5. **Knob** (2 minutes, only if you have the Twist): [KNOB_LOG.md](KNOB_LOG.md)

   ```bash
   python3 knob_log.py --port PORT
   ```

6. **Card reader and knob on the same wires** (3 minutes, only if you have both): [WIRES.md](WIRES.md)

   ```bash
   python3 wires.py --port PORT
   ```

## Afterwards

- **Send me** the `bench/runs/` folder, or the `summary.md` files if that is all you can.
- **Tell me** if the C6 kept our firmware, so that I record it in `DEVICE_VERSIONS.md`.

| Step 3 says | What happens next |
|---|---|
| 12 held | The bar stays as designed |
| 6 to 11 held | I plan a second Bluetooth C6. The games, lights and knob stay the same |
| 5 or fewer held | Three C6 on stock firmware, or a new plan. Your decision |
