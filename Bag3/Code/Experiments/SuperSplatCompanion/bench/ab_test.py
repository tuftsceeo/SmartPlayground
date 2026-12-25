#!/usr/bin/env python3
"""
ab_test.py -- Bag3 experiment: super splat companion bench, old driver against new
==================================================================================
Do the driver changes stop lost presses, with one Splat and with several? The same
made-up taps go through each version, in turns. SILENT: no sound command is ever sent.

  python3 ab_test.py --c6 PORT --stick PORT --grove-5v      about 15 minutes, nobody needed
  python3 ab_test.py --c6 PORT                              without the colour sensor
  python3 ab_test.py --c6 PORT --skip-new                   only the old driver

Leave 1 to 4 Splats switched on, and every Splat companion off. With the Stick, its
colour sensor lies on one of them and checks that the colours really appear.
Results: runs/<time>_ab/summary.md. Exit code: 0 complete, 1 some cases missing, 2 nothing usable.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np

import benchlib
import scoring
import splat_bench as sb
from benchlib import BenchError, mpremote

LIB = "Bag3/Code/SplatCompanions/lib"
OLD_REF = "5b552239"                                # before the driver fix
NEW_REF = "origin/claude/splat-library-cleanup"
CLASSES = {"old": "splat_hub.SplatHub splat_api.SplatGroup",
           "new": "splat_hub.SplatHub splat_api.SplatGroup"}    # follow any renames on NEW_REF
VERSIONS = [("old driver, old Splat Piano", "old", "pauses"),
            ("old driver, new Splat Piano", "old", "piano"),
            ("new driver, new Splat Piano", "new", "piano")]
TAP_MS, GAP_MS = 60, 300                            # fast taps; the gap varies from half to 1.5 times
LIGHT_TAP_MS, LIGHT_GAP_MS = 120, 700
SEEN = {"red": "turnred", "green": "turngreen", "blue": "turnblue"}


def fetch_driver(ref, folder):
    """Copy the Splat driver files of one commit into folder. Returns the commit."""
    def git(*a):
        p = subprocess.run(("git", "-C", sb.HERE) + a, capture_output=True, text=True)
        if p.returncode:
            raise BenchError("git %s: %s" % (" ".join(a), p.stderr.strip()))
        return p.stdout
    commit = git("rev-parse", "--short=8", ref + "^{commit}").strip()
    names = [n for n in git("ls-tree", "--full-tree", "--name-only", commit, LIB + "/").split("\n")
             if "splat" in os.path.basename(n) and n.endswith(".py")]
    if not names:
        raise BenchError("No Splat driver files in %s" % commit)
    os.makedirs(folder, exist_ok=True)
    for n in names:
        with open(os.path.join(folder, os.path.basename(n)), "w", encoding="utf-8") as f:
            f.write(git("show", "%s:%s" % (commit, n)))
    return commit


class C6:
    """The XIAO running ab_tester.py with one driver version."""

    def __init__(self, port, log_path=None):
        self.board = benchlib.Board(port, "C6", log_path)

    def start(self):
        sb.mpremote_reset(self.board.port)
        for left in (3, 2, 1, 0):
            try:
                mpremote(self.board.port, "run", "--no-follow", os.path.join(sb.HERE, "ab_boot.py"))
                break
            except BenchError:
                if not left:
                    raise
                time.sleep(2)
        self.board.open()
        self.board.sync()

    def _ask(self, cmd, prefix, timeout):
        got = self.board.ask(cmd, (prefix, "E " + cmd.split()[0]), timeout)
        if got.startswith("E "):
            raise BenchError("The C6 reported: " + got[2:])
        return got[len(prefix):]

    def load(self, which, n):
        return json.loads(self._ask("load %s %s %d" % (which, CLASSES[which], n), "J ", 90))["up"]

    def show(self, unit, colour):
        self._ask("show %d %s" % (unit, colour), "O show", 5)

    def case(self, mode, n, tap, gap, taps, seed, watch=-1):
        """(result, tap times, [(reaction time, colour)]), in laptop time."""
        self.board.sync()
        self.board.send("case %s %d %d %d %d %d %d" % (mode, n, tap, gap, taps, seed, watch))
        tapped, reacted, end = [], [], time.perf_counter() + 25 + taps * (tap + 1.5 * gap) / 1000
        while True:
            line = self.board.wait(("X ", "T ", "R ", "E case"), max(0.1, end - time.perf_counter()))
            p, at = line.split(), self.board.last_t
            if p[0] == "E":
                raise BenchError("The C6 reported: " + line[2:])
            if p[0] == "X":
                return json.loads(line[2:]), tapped, reacted
            when = self.board.clock.host(int(p[1]), at)
            if p[0] == "T":
                tapped.append(when)
            else:
                reacted.append((when, p[2]))

    def close(self):
        self.board.close()


def setup(port, dirs):
    sb.check_board(port)
    for d in ["/ssbench"] + ["/ssbench/" + w for w in dirs]:
        mpremote(port, "exec", "import os\ntry:\n os.mkdir('%s')\nexcept OSError as e:\n print(e)" % d)
    mpremote(port, "fs", "cp", os.path.join(sb.HERE, "ab_tester.py"), ":/ssbench/")
    for w, d in dirs.items():
        mpremote(port, "fs", "cp", *[os.path.join(d, n) for n in sorted(os.listdir(d))], ":/ssbench/%s/" % w)


# ─── The colour sensor ────────────────────────

class Eye:
    """The Stick's colour sensor on one of the Splats."""

    def __init__(self, sense):
        self.sense = sense
        self.scorer = None

    def look(self, c6, unit, colour, seconds=0.6):
        c6.show(unit, colour)
        t = time.perf_counter() + 0.2
        self.sense.wait_past("colours", t + seconds)
        return self.sense.colour(t, t + seconds)

    def find(self, c6, n):
        """The Splat under the sensor, or -1. Also learns the colours."""
        self.sense.stream("c")
        rise = []
        for u in range(n):
            dark = np.median([r[2:] for r in self.look(c6, u, "turnoff")], axis=0).sum()
            rise.append(np.median([r[2:] for r in self.look(c6, u, "turnwhite")], axis=0).sum() - dark)
            c6.show(u, "turnoff")
        unit = int(np.argmax(rise))
        why = None
        for gain in (2, 1, 0, 3):
            self.sense.stream("off")
            self.sense.board.ask("colour 2 %d" % gain, "O colour")
            self.sense.stream("c")
            dark = self.look(c6, unit, "turnoff")
            refs = {c: self.look(c6, unit, s) for c, s in SEEN.items()}
            c6.show(unit, "turnoff")
            try:
                self.scorer = scoring.ColourScorer(refs, dark)
                return unit
            except scoring.CalibrationError as e:
                why = e
        print("The sensor cannot tell the colours: %s. Going on without it." % why)
        return -1

    def score(self, tapped, reacted):
        """For each tap: did the game react, did the colour appear before the next tap, how soon?"""
        ends = tapped[1:] + [tapped[-1] + 1.0] if tapped else []
        out = {"taps": len(tapped), "reactions": len(reacted), "seen": 0, "delay_ms": []}
        if tapped:
            self.sense.wait_past("colours", ends[-1])
        for t, colour in reacted:
            i = max([k for k, x in enumerate(tapped) if x <= t], default=0)
            name = [k for k, v in SEEN.items() if v == colour][0]
            hit = [r[0] for r in self.sense.colour(t, max(ends[i], t + 0.4))
                   if self.scorer.glimpsed([r], name)]
            if hit:
                out["seen"] += 1
                out["delay_ms"].append((hit[0] - tapped[i]) * 1000)
        return out


# ─── The report ───────────────────────────────

def rate(lost, sent):
    return "%d of %d (%.1f %%), true rate under %.1f %%" % (
        lost, sent, 100 * lost / sent, 100 * scoring.upper_bound(lost, sent)) if sent else "not run"


def add_up(rows):
    """rows: case results of one version with one number of Splats."""
    sent = sum(r["sent"] * r["splats"] for r in rows)
    lost = sum(max(0, r["sent"] - s) for r in rows for s in r["seen"])
    extra = sum(max(0, s - r["sent"]) for r in rows for s in r["seen"])
    return sent, lost, extra


def verdict(cases, most):
    """Plain sentences from the press counts."""
    def share(name, n):
        sent, lost, _ = add_up([r for v, r in cases if v == name and r["splats"] == n and r["mode"] != "lights"])
        return lost / sent if sent else None
    a, b, c = [share(v[0], most) for v in VERSIONS]
    out = []
    if a is not None and a < 0.1:
        out.append("**The old version lost few presses here**, so this run does not repeat the known problem "
                   "and says little about the fix.")
    if b is not None:
        out.append("**Taking the pauses out of Splat Piano %s** with %d Splat%s: %.1f %% still lost."
                   % ("was nearly enough by itself" if b < 0.01 else "was not enough", most,
                      "" if most == 1 else "s", 100 * b))
    if c is not None:
        out.append("**The new driver %s** with %d Splat%s: %.1f %% lost." % (
            "fixes it" if c < 0.01 else "still loses presses, so the plan is missing a cause", most,
            "" if most == 1 else "s", 100 * c))
        if b is not None and b < 0.01:
            out.append("The queue adds little for presses. Look at the slowest loop and the colours before keeping it.")
    return out


def report(cases, lights, n, commits, missing, watch):
    out = ["# Splat driver test: old against new", "", "Bag3 experiment: super splat companion bench. "
           "Made-up taps, real Bluetooth links, no sound commands sent.", "",
           "- **Splats:** %d" % n] + ["- **%s driver:** `%s`" % (k.capitalize(), v) for k, v in commits.items()]
    if missing:
        out += ["", "## INCOMPLETE", ""] + ["- " + m for m in missing]
    out += ["", "## Result", ""] + ["- " + x for x in verdict(cases, n)]
    out += ["", "## Presses", "", "%d ms taps, about every %.1f s on each Splat." % (TAP_MS, (TAP_MS + GAP_MS) / 1000), "",
            "| Splats in the game | Version | Presses lost | Extra presses | Slowest loop (ms) |", "|---|---|---|---|---|"]
    for k in sorted({1, n}):
        for name, _, _ in VERSIONS:
            rows = [r for v, r in cases if v == name and r["splats"] == k and r["mode"] != "lights"]
            if rows:
                sent, lost, extra = add_up(rows)
                out.append("| %d | %s | %s | %d | %d |" % (k, name, rate(lost, sent), extra,
                                                          max(r["longest_loop_ms"] for r in rows)))
    out += ["", "## Commands", "", "Notes went out as silent keepAlives.", "",
            "| Splats in the game | Game | Version | Notes asked / sent | Colours asked / sent | "
            "Refused by our stack / sent later | Closest two commands (ms) |", "|---|---|---|---|---|---|---|"]
    for v, r in cases:
        out.append("| %d | %s | %s | %d / %d | %d / %d | %d / %d | %s |" % (
            r["splats"], r["mode"], v, r["asked"]["note"], r["notes"], r["asked"]["colour"], r["colours"],
            r["refused"], r["recovered"], r["closest_ms"]))
    out += ["", "## Colours seen by the sensor", ""]
    if not lights:
        out.append("Not measured: %s." % ("no sensor" if watch is None else "the sensor could not read a Splat"))
    else:
        out += ["%d ms taps, a new colour on each press, %d Splats at once. The sensor watches one of them."
                % (LIGHT_TAP_MS, n), "",
                "| Version | Taps | Game reacted | Colour appeared | Tap to colour, median / slowest (ms) |",
                "|---|---|---|---|---|"]
        for name in dict.fromkeys(v for v, _ in lights):
            rows = [s for v, s in lights if v == name]
            d = [x for s in rows for x in s["delay_ms"]]
            out.append("| %s | %d | %d | %d | %s |" % (
                (name,) + tuple(sum(s[k] for s in rows) for k in ("taps", "reactions", "seen"))
                + ("%.0f / %.0f" % (np.median(d), max(d)) if d else "-",)))
    return "\n".join(out) + "\n"


# ─── The run ──────────────────────────────────

def one_driver(c6, which, n, taps, seed, eye, save):
    """Every case for the driver now loaded. save(kind, version name, result) after each."""
    watch = -1
    if eye:
        watch = eye.find(c6, n)
    for name, driver, mode in VERSIONS:
        if driver != which:
            continue
        for k in sorted({1, n}):
            print("  %s, %d Splat%s..." % (name, k, "" if k == 1 else "s"), flush=True)
            r, _, _ = c6.case(mode, k, TAP_MS, GAP_MS, taps, seed + k)
            save("case", name, r)
            if r["drops"]:
                raise BenchError("a Splat link dropped")
    print("  %s driver, colours..." % which, flush=True)
    r, tapped, reacted = c6.case("lights", n, LIGHT_TAP_MS, LIGHT_GAP_MS, min(12, taps), seed, watch)
    save("case", which + " driver", r)
    if r["drops"]:
        raise BenchError("a Splat link dropped")
    if watch >= 0:
        eye.sense.sync()
        save("light", which + " driver", eye.score(tapped, reacted))


def run(start, drivers, rounds, taps, seed, splats, eye=None, on_result=lambda *a: None):
    """start(which) gives a connected C6 with that driver. A block that fails is tried once more
    and only a complete block counts. Returns (cases, lights, Splats, missing)."""
    cases, lights, missing, n = [], [], [], None
    for i in range(rounds):
        for which in drivers if i % 2 == 0 else drivers[::-1]:
            for attempt in (1, 2):
                print("\nRound %d of %d, %s driver%s" % (i + 1, rounds, which, "" if attempt == 1 else ", again"), flush=True)
                got, c6 = [], None
                try:
                    c6 = start(which)
                    up = c6.load(which, n or splats)
                    if not up:
                        raise BenchError("No Splat found. Are they on, awake, and every companion off?")
                    if n and up != n:
                        raise BenchError("%d of %d Splats connected" % (up, n))
                    if not n:
                        print("  %d Splats connected." % up)
                    n = up
                    one_driver(c6, which, n, taps, seed + 100 * i, eye, lambda *r: got.append(r))
                    cases += [(v, r) for k, v, r in got if k == "case"]
                    lights += [(v, r) for k, v, r in got if k == "light"]
                    on_result(cases, lights, n, missing)
                    break
                except BenchError as e:
                    print("  PROBLEM: %s" % e)
                    if attempt == 2:
                        missing.append("round %d, %s driver: %s" % (i + 1, which, e))
                finally:
                    if c6:
                        sb.close_all(c6)
    return cases, lights, n, missing


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--c6", metavar="PORT", required=True)
    p.add_argument("--stick", metavar="PORT")
    p.add_argument("--grove-5v", action="store_true", help="sensor plugged straight into the Stick (AUTO_RUN.md)")
    p.add_argument("--splats", type=int, default=4, choices=(1, 2, 3, 4), help="the most to look for")
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--taps", type=int, default=100, help="per Splat, per case")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--old", default=OLD_REF, metavar="COMMIT")
    p.add_argument("--new", default=NEW_REF, metavar="COMMIT")
    p.add_argument("--skip-new", action="store_true", help="only the old driver")
    a = p.parse_args()
    refs = {"old": a.old} if a.skip_new else {"old": a.old, "new": a.new}
    out = benchlib.new_run_dir("ab")
    sense = eye = None
    with tempfile.TemporaryDirectory() as tmp:
        try:
            dirs = {w: os.path.join(tmp, w) for w in refs}
            commits = {w: fetch_driver(ref, dirs[w]) for w, ref in refs.items()}
            setup(a.c6, dirs)
            if a.stick:
                sense = benchlib.StickSense(a.stick, os.path.join(out, "raw_stick.txt"))
                sense.start()
                if a.grove_5v:
                    sense.grove(1)
                if not sense.find()["found"]:
                    raise BenchError("The colour sensor did not answer. Check its cable and --grove-5v.")
                eye = Eye(sense)

            def start(which):
                c6 = C6(a.c6, os.path.join(out, "raw_c6.txt"))
                try:
                    c6.start()
                except BaseException:
                    sb.close_all(c6)
                    raise
                return c6

            def save(cases, lights, n, missing):
                with open(os.path.join(out, "results.json"), "w") as f:
                    json.dump({"commits": commits, "args": vars(a), "cases": cases, "lights": lights}, f, indent=1)
                text = report(cases, lights, n, commits, missing, True if eye else None)
                with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
                    f.write(text)
                return text
            cases, lights, n, missing = run(start, list(refs), a.rounds, a.taps, a.seed, a.splats, eye, save)
            if not cases:
                print("STOPPED: nothing was measured. %s" % "; ".join(missing))
                return 2
            print("\n" + save(cases, lights, n, missing))
            return 1 if missing else 0
        except BenchError as e:
            print("STOPPED: %s" % e)
            return 2
        finally:
            if sense:
                sb.close_all(sense)
            print("Saved in %s" % out)


if __name__ == "__main__":
    sys.exit(main())
