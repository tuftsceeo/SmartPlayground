"""Bag3 experiment: super splat companion bench. The whole Splat test with nobody in the room.

  python3 auto_run.py --c6 PORT --stick PORT --preflight     about 2 minutes: is everything set up?
  python3 auto_run.py --c6 PORT --stick PORT                 the same check, then the full run, about 32 minutes

A Splat left without Bluetooth traffic for about 2 minutes sleeps until a person power-cycles it (user
report). So the C6 sends a heartbeat when idle, and stays connected after this program ends, for up to
3 hours. Keep both boards plugged in, and start any rerun directly: do not reset the C6 first.

Asks nothing. The colour sensor picks the Splat it is lying on. Exit code: 0 all parts good,
1 some parts failed or VOID, 2 nothing usable. Results: bench/runs/<time>_auto/summary.md.

Never switches on the Stick's Grove 5 V output unless --grove-5v is given (see AUTO_RUN.md).
Never sends soundOff, allTasksOff or the untested commands.
"""
import argparse
import csv
import json
import os
import random
import sys
import time

import numpy as np

import benchlib
import scoring
import splat_bench as sb
from benchlib import BenchError

# Share of --minutes. The rest is setup, calibration, look and presses.
SHARE = {"colours": 0.34, "notes": 0.34, "colours_15ms": 0.10}
FAST_GAPS = [20, 30, 40]        # the gaps a 30-50 ms radio interval can merge
FAST_INTERVAL_MS = 15
GAINS = (2, 1, 0, 3)            # tried in this order until calibration passes
NOTE_VOLUMES = (100, 255)       # quiet first; 255 is what the driver uses
TRIES = 2                       # per part
OVERRUN = 1.4                   # no new part or retry starts after this many times --minutes


class Rig:
    """The two boards and the Splat, kept open for the whole run."""

    def __init__(self, c6_port, stick_port, out, grove_5v=False):
        self.c6_port, self.stick_port, self.out, self.grove_5v = c6_port, stick_port, out, grove_5v
        self.c6 = self.sense = None
        self.sensor = False         # the colour sensor answers
        self.over_splat = False     # and it sees the connected Splat
        self.interval = None
        self.facts = {}

    def open(self):
        self.sense = benchlib.StickSense(self.stick_port, os.path.join(self.out, "raw_stick.txt"))
        self.facts["stick"] = self.sense.start()
        if self.grove_5v:
            self.sense.grove(1)
        found = self.sense.find()
        self.facts["sensor"] = found
        self.sensor = found["found"]
        print("Colour sensor: %s" % ("found" if self.sensor else "NOT found %s" % json.dumps(found["tried"])))
        self.c6 = sb.C6(self.c6_port, os.path.join(self.out, "raw_c6.txt"))
        self.facts["c6"] = self.c6.start()

    def close(self):
        """The C6 keeps the Splat awake; everything else is let go."""
        if self.c6:
            try:
                self.c6.close(hold=True)
            except Exception as e:
                print("  close failed: %s" % e)
        sb.close_all(*[x for x in (self.sense,) if x])
        self.c6 = self.sense = None

    def gain(self, g):
        self.sense.board.ask("colour 2 %d" % g, "O colour")

    def connect(self, interval=None):
        """Connect to the Splat under the sensor. Without a sensor: only if there is just one."""
        self.interval, self.over_splat = interval, False
        for _ in range(3):
            found = self.c6.scan()
            if found:
                break
        print("Splats found: %d" % len(found))
        if not found:
            raise BenchError("No Splat found. It may be asleep: only switching it off and on wakes it. "
                             "Is every Splat companion off?")
        if not self.sensor and len(found) > 1:
            raise BenchError("%d Splats are on and there is no colour sensor to pick one. "
                             "Leave only the test Splat on." % len(found))
        if self.sensor:
            self.sense.stream("c")
        why = "the sensor saw none of them light up"
        for s in found:
            got = self.c6.connect(s["i"], interval)
            if got != "ok":
                why = got
                continue
            if self.sensor:
                self.over_splat = self.lights_up()
            if self.over_splat or len(found) == 1:
                print("Connected. The sensor %s this Splat." % ("sees" if self.over_splat else "does NOT see"))
                return
            self.c6.drop()
        raise BenchError("No usable Splat among %d: %s." % (len(found), why))

    def lights_up(self):
        """True when the sensor sees this Splat turn white, off and white again."""
        def level():
            time.sleep(0.5)
            t = time.perf_counter()
            self.sense.wait_past("colours", t)
            rows = [r[2:] for r in self.sense.colour(t - 0.2, t)]
            return np.median(rows, axis=0).sum(), np.std(rows, axis=0).sum()
        for _ in range(2):
            self.c6.write(sb.ALL_OFF)
            dark, noise = level()
            self.c6.write(sb.leds((255, 255, 255)))
            lit, _ = level()
            self.c6.write(sb.ALL_OFF)
            if lit - dark < max(30, 5 * noise):
                return False
        return True

    def boards(self):
        if not self.c6 or not self.sense or self.c6.board.dead or self.sense.board.dead:
            raise BenchError("a board is not connected")

    def usable(self):
        """Raise if a board or the Splat link has gone."""
        self.boards()
        _, err = self.c6.write(sb.READ_SWITCHES)
        if err:
            raise BenchError("the Splat link is down (%d)" % err)

    def ready(self, interval=None):
        """Everything connected, reopening whatever is not."""
        try:
            self.usable()
            if self.interval == interval:
                return
            self.c6.drop()
        except BenchError as e:
            print("Reconnecting: %s" % e)
            try:                    # quickest first: the Splat may be about to sleep
                self.boards()
                self.c6.sync()
                self.connect(interval)
                return
            except BenchError as e2:
                print("Restarting both boards: %s" % e2)
            self.close()
            self.open()
        self.connect(interval)


# ─── Pair parts ───────────────────────────────

def calibrated(rig, kind, rng):
    """A PairRun that has passed calibration, trying each gain or volume in turn."""
    if kind == "colours" and not rig.over_splat:
        raise BenchError("The colour sensor does not see the Splat.")
    why = None
    for setting in (GAINS if kind == "colours" else NOTE_VOLUMES):
        if kind == "colours":
            rig.sense.stream("off")
            rig.gain(setting)
        else:
            sb.VOLUME = setting
        rig.sense.stream("c" if kind == "colours" else "a")
        run = sb.PairRun(kind, rig.c6, rig.sense, rng=rng)
        try:
            run.calibrate()
            run.setting = "%s %d" % ("sensor gain" if kind == "colours" else "note volume", setting)
            print("Using %s." % run.setting)
            return run
        except BenchError as e:
            why = e
            print("  %s %s" % (setting, e))
            rig.usable()            # a lost link is not a reason to try the next setting
    raise why


def rounds(run, seconds, gaps, controls, on_trial, now=time.perf_counter):
    """500 ms controls, then whole shuffled rounds of every gap until time is up, then
    controls again. Returns the plan that was run."""
    plan, end, synced = [], now() + seconds, [now()]

    def do(phase, gap):
        if now() - synced[0] > 20:
            run.c6.sync()
            run.sense.sync()
            synced[0] = now()
        plan.append((phase, gap, 0))
        trial = run.one(len(plan) - 1, phase, gap, 0)
        on_trial(trial)
        return trial["outcome"] == scoring.OK
    good = [do("start", scoring.CONTROL_GAP) for _ in range(controls)]
    if not all(good):
        raise BenchError("%d of %d controls seen at the start, so the readings can't be trusted"
                         % (sum(good), controls))
    t0, n = now(), 0
    while not n or now() + (now() - t0) / n < end - controls * 1.6:
        for gap in run.rng.sample(gaps, len(gaps)):
            do("main", gap)
        n += 1
        if n % 10 == 0:
            print("  %s: %d pairs per gap, %.0f s left" % (run.kind, n, max(0, end - now())))
    for _ in range(controls):
        do("end", scoring.CONTROL_GAP)
    return plan


def pair_part(rig, name, seconds, controls, seed):
    kind = name.split("_")[0]
    fast = name.endswith("15ms")
    rig.ready(FAST_INTERVAL_MS if fast else None)
    links = len(rig.c6.links)
    run = calibrated(rig, kind, random.Random(seed))
    t0 = time.perf_counter()
    with open(os.path.join(rig.out, "commands_%s.csv" % name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(sb.CSV_HEAD)

        def save(trial):
            w.writerows(sb.csv_rows(run, trial, t0))
            f.flush()
        plan = rounds(run, seconds, FAST_GAPS if fast else sb.GAPS, controls, save)
    rig.sense.stream("off")
    s = run.summary(plan)
    events = [x for _, x in rig.c6.links[links:]]
    text = scoring.report(kind[:-1], s, [
        "Settings: %s, seed %s." % (run.setting, seed),
        "Radio interval: %s." % ("%d ms asked" % FAST_INTERVAL_MS if fast else "MicroPython's default, 30-50 ms"),
        "Link events during this part: %s." % ("; ".join(events) or "none"),
        "Sensor stream since the Stick started: %d audio gaps, %d damaged lines."
        % (rig.sense.underruns, rig.sense.errors)])
    return ("VOID" if s["void"] else "ok"), text


# ─── The run ──────────────────────────────────

def look_part(rig):
    rig.ready()
    return "ok", "\n".join(sb.look(rig.c6, real=False)) + "\n"


def presses_part(rig, taps):
    rig.ready()
    lines = sb.press_lines(rig.c6, taps, 0)     # volume 0: the cat sounds stay silent
    if "STOPPED" in lines[-1]:
        raise BenchError("the Splat link dropped during the presses")
    return "ok", "\n".join(lines) + "\n"


def preflight_part(rig, kind):
    rig.ready()
    return "ok", "Calibration passed with %s.\n" % calibrated(rig, kind, random.Random(1)).setting


CHECKS = [("check_colours", lambda rig: preflight_part(rig, "colours")),
          ("check_notes", lambda rig: preflight_part(rig, "notes"))]


def parts(a):
    def pair(name):
        return name, lambda rig: pair_part(rig, name, SHARE[name] * a.minutes * 60, a.controls, a.seed)
    return [("look", look_part), pair("colours"), pair("notes"),
            ("presses", lambda rig: presses_part(rig, a.taps)), pair("colours_15ms")]


def run_all(rig, todo, limit_s, before=(), now=time.perf_counter):
    """Run every part, retrying each once. One bad part does not stop the others."""
    t0, results = now(), list(before)
    planned = len(before) + len(todo)
    for name, part in todo:
        state, text, tries = "not run", "Out of time.\n", 0
        while tries < TRIES and now() - t0 < limit_s:
            tries += 1
            print("\n=== %s, try %d, %.1f min in" % (name, tries, (now() - t0) / 60))
            try:
                state, text = part(rig)
            except Exception as e:          # nobody is here to restart it
                state, text = "FAILED", "%s: %s\n" % (type(e).__name__, e)
            print("=== %s: %s%s" % (name, state, " - " + text.strip() if state == "FAILED" else ""))
            if state == "ok":
                break
        results.append((name, state, tries, text))
        write_summary(rig, results, (now() - t0) / 60, planned)
    return results


def write_summary(rig, results, minutes, planned):
    good = sum(r[1] == "ok" for r in results)
    out = ["# Unattended Splat bench run", "", "Bag3 experiment: super splat companion bench.", "",
           "**%d of %d parts good**, %.0f minutes, written %s." % (
               good, planned, minutes, time.strftime("%Y-%m-%d %H:%M")), "",
           "| Part | Result | Tries |", "|---|---|---|"]
    out += ["| %s | %s | %d |" % r[:3] for r in results]
    out += ["", "- **Boards:** `%s`" % json.dumps(rig.facts), ""]
    for name, state, _, text in results:
        out += ["---", "", "## Part: %s (%s)" % (name, state), "", text]
    with open(os.path.join(rig.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--c6", metavar="PORT", required=True)
    p.add_argument("--stick", metavar="PORT", required=True)
    p.add_argument("--preflight", action="store_true", help="connect and calibrate only")
    p.add_argument("--keep-going", action="store_true", help="run the rest even if a check fails")
    p.add_argument("--minutes", type=float, default=30)
    p.add_argument("--grove-5v", action="store_true",
                   help="the sensor is plugged straight into the Stick: switch on its Grove 5 V (AUTO_RUN.md)")
    p.add_argument("--controls", type=int, default=10)
    p.add_argument("--taps", type=int, default=40)
    p.add_argument("--seed", type=int, default=random.randrange(10 ** 6))
    a = p.parse_args()
    sb.setup(a.c6)
    out = benchlib.new_run_dir("preflight" if a.preflight else "auto")
    rig = Rig(a.c6, a.stick, out, a.grove_5v)
    try:
        results = run_all(rig, CHECKS, a.minutes * 60)
        if not a.preflight:
            if all(r[1] == "ok" for r in results) or a.keep_going:
                print("\nREADY: the room can be left now.", flush=True)
                results = run_all(rig, parts(a), a.minutes * 60 * OVERRUN, results)
            else:
                print("\nNOT READY: fix the setup, or add --keep-going to run what can run.")
    finally:
        rig.close()
        print("\nSaved in %s" % out)
    good = sum(r[1] == "ok" for r in results)
    print("RESULT: %d of %d parts good" % (good, len(results)))
    return 0 if good == len(results) else 1 if good else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BenchError as e:
        print("STOPPED: %s" % e)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit("Stopped by you.")
