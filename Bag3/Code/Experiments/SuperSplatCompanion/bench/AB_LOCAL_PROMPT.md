# Prompt for the local session: silent driver test (Bag3 experiment: super splat companion)

Copy everything below the line into the local session.

---

Run the silent old-against-new Splat driver test on the hardware plugged into this computer, then push the results.
It decides whether the new driver on `claude/splat-library-cleanup` may be merged. **Do not merge anything yourself,
and do not open a pull request.** Do not change the driver or the test. If one of them looks wrong, stop and report.

**The room has other people in it: no sounds.** Run only the commands below. Do not run `auto_run.py`,
`splat_bench.py notes`, `splat_bench.py presses` or a Splat game: they play sounds. Never send `soundOff` or
`allTasksOff`: they mute a Splat for good.

## 1. Get the code

Check `git status` first. If there is uncommitted work, stop and ask me.

```bash
git fetch origin claude/super-splat-bench-results ccr/relaxed-ride-24ngbc claude/splat-library-cleanup
git checkout claude/super-splat-bench-results
git merge --ff-only origin/claude/super-splat-bench-results
git merge --no-edit origin/ccr/relaxed-ride-24ngbc
cd Bag3/Code/Experiments/SuperSplatCompanion/bench
python3 -m pip install mpremote numpy
python3 run_tests.py
```

Read `Bag3/Code/HARDWARE_PROTOCOL.md`, `bench/README.md` ("Old driver against new") and `bench/AUTO_RUN.md`.

## 2. Ask me to set up

Give me this list and wait for my answer:

1. **Plug** the light and colour sensor into the StickS3's Grove port. If a card reader is there, take it out first,
   with the Stick unplugged from USB.
2. **Plug** the bench XIAO C6 (only MicroPython v1.28.0 on it) and the StickS3 into this computer. Unplug other USB
   boards. Quit Thonny and close browser tabs that use USB.
3. **Switch off** every Splat companion.
4. **Tape** the sensor face down on the light-up part of one Splat, and cover both so no room light gets in.
5. **Put** the other 2 or 3 Splats within about 2 m of the C6. They need no cover.
6. **Wait** to switch the Splats on until you say so: they sleep after about 2 minutes without Bluetooth.

Ask which physical port each board is in, then find the device names yourself with `python3 splat_bench.py ports`.
Never choose a board by its MAC address.

## 3. Run

```bash
python3 stick_check.py park STICK_PORT
```

Now tell me to switch all the Splats off and on, and wait until I say it is done. Start the short check at once:

```bash
python3 ab_test.py --c6 C6_PORT --stick STICK_PORT --grove-5v --rounds 1 --taps 20
```

Go on only if it exits 0, "Splats connected" matches the number I switched on, and "Colours seen by the sensor" has a
table. Splats make their own sound when they switch on and when they connect: that is expected. Ask me whether any
Splat made a sound during the taps; if one did, stop. Then start the full run within 2 minutes, or have me
switch the Splats off and on again:

```bash
python3 ab_test.py --c6 C6_PORT --stick STICK_PORT --grove-5v
```

It takes about 15 minutes with nobody needed. On a Mac put `caffeinate -i` in front. Send me a one-line update when it
starts and when it ends.

| Problem | Do |
|---|---|
| No Splat found, or too few | Splats off and on; charged; every companion off |
| Colour sensor did not answer | Both ends of the Grove cable; `--grove-5v` there |
| The sensor could not read a Splat | Sensor position and cover |
| Exit 1, some cases missing | Run the full test once more, and keep both results |
| Exit 2 twice | Stop and report the exact message |

## 4. Finish

```bash
python3 stick_check.py restore STICK_PORT
```

Tell me to unplug the sensor and put the card reader back. Commit the new `runs/*_ab/` folders and push to
`claude/super-splat-bench-results`. Put this line in the commit message:
`Splat driver NOT yet verified on hardware: do not merge claude/splat-library-cleanup until the user approves.`

## 5. Report

- **Commits:** the old and new driver commits named in `summary.md`.
- **Presses lost:** each version, with 1 Splat and with all of them, plus extra presses and the slowest loop.
- **Colours:** how many appeared, and tap-to-colour times, old against new.
- **Anything missing, dropped or odd,** with the exact message. Say "the log shows", and keep what I saw separate.
- **What this does not cover:** real button presses, sounds and held notes, a companion running the whole program, and
  more than 4 Splats.

A good result: the old version loses many presses, and the new driver loses under 1 % with every Splat and shows at
least as many colours. If the old version loses under 10 %, the run did not repeat the problem and settles nothing.
