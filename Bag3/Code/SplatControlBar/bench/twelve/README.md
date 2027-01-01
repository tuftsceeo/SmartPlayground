# 12 Splat Test

**Result, 2027-01-01: pass, no drops.** [2027-01-01-report.md](2027-01-01-report.md)

**Question:** does one XIAO ESP32-C6 hold 12 separate Splats for a one-hour class? Ten boards each act as one Splat, and two Splats are real. Earlier runs had two boards acting as several each: [../2026-12-29-link-limit-results.md](../2026-12-29-link-limit-results.md).

**Pass:** all 12 connected for 60 minutes in total, at most 1 drop, and that one playing again within 10 s of when it was last heard. A stand-in that restarts or loses power is counted apart, and the time without it does not count. A bar restart fails the run. With fewer than 12 devices the question stays open.

## Steps

1. **Bar:** put `../../firmware/splat_bar_bt_12link_v1.28.0.bin` on a C6 ([../LINK_LIMIT.md](../LINK_LIMIT.md), step 2). It stays on the laptop.
2. **Stand-ins,** one or two at a time. `KIND` is wand, proto, c6, capsule, stick, s3, stamp, c3 or c5; numbers from 1. **Use `proto` for a wand prototype board:** with `wand`, pin 21 is held low, and on one prototype that ran the vibration motor at full speed (Jenn saw it, 2027-01-01).

   ```bash
   python3 setup_board.py --bar BARPORT PORT:KIND:NUMBER PORT:KIND:NUMBER
   ```

3. **Rehearsal,** everything in place, then restart one stand-in by hand. It must be listed as a restart:

   ```bash
   python3 hour.py --port BARPORT --who 1 2 3 4 5 6 7 8 9 10 --real 2 --minutes 10 --label rehearsal
   ```

4. **The hour:** the same with `--minutes 60 --label hour`.
5. **A stand-in that never came back:** read `stand_in.txt` on it over USB, then `python3 judge.py runs/<folder>/raw.txt --count NUMBER=STARTS`.

6. **Optional:** `python3 drop_alarm.py HOUR_OUTPUT PID` makes the laptop chime and name a device that drops.

## Files

| File | Runs on |
|---|---|
| `main_stand_in.py`, `stand_in.py` | each stand-in, started by itself |
| `c6_hour.py` | the bar, from memory |
| `setup_board.py`, `hour.py`, `judge.py` | the laptop |
| `test_twelve.py` | the laptop, simulation only |

**What a stand-in does not show:** it answers the button question at once (a real Splat takes about 130 ms), and its radio is not a real Splat's. A real Splat cannot say that it restarted, so each loss of one counts as a drop unless somebody saw the cause.

No sound is played, and `soundOff` and `allTasksOff` are never sent.
