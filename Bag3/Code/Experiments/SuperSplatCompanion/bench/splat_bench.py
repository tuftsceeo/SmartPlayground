"""Bag3 experiment: super splat companion bench. Tool 2: test one Splat through a XIAO ESP32-C6.

  python3 splat_bench.py ports
  python3 splat_bench.py setup   --c6 PORT                      copy the tester to the C6 (once)
  python3 splat_bench.py look    --c6 PORT                      list services, log every reply
  python3 splat_bench.py colours --c6 PORT --stick PORT         colour pairs (smoke run)
  python3 splat_bench.py notes   --c6 PORT --stick PORT         note pairs (smoke run)
  python3 splat_bench.py notes   --c6 PORT --laptop-mic
  python3 splat_bench.py presses --c6 PORT                      made-up taps through the shipped driver
  python3 splat_bench.py extras  --c6 PORT --user-confirmed     untested commands; off by default

Add --trials 300 to colours or notes for a real run. Results go to bench/runs/.
Never sends soundOff (02 00) or allTasksOff (04 00).
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import time

import benchlib
import scoring
from benchlib import BenchError, Board, LaptopMic, StickSense, mpremote, new_run_dir, yes

HERE = benchlib.HERE
DRIVER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "SplatCompanions", "lib"))
GAPS = [20, 30, 40, 50, 75, 100, 150]
ON_BOARD = "/ssbench"

ALL_OFF = "0300"
READ_SWITCHES = "0500"
KEEP_ALIVE = "0100"
VOLUME = 255                # what the shipped driver sets
COLOURS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 5, 255)}   # splat_api.COLOR_RGB
NOTES = {"note_c": (1, 4), "note_g": (10, 4)}       # splat_api: (value, octave)
VELOCITY, INSTRUMENT = 255, 16

# After the second write, wait `hold`, then judge the window [after, hold].
SENSOR_FULL = 2000          # the chip tops out at 2048 at the bench's 4.8 ms setting
TIMING = {"colours": {"rest": 0.30, "hold": 0.55, "after": 0.30},
          "notes": {"rest": 0.40, "hold": 0.40, "after": 0.15}}


def leds(rgb):
    return "0150ff3f%02x%02x%02x" % tuple(rgb)


def note_on(name):
    v, octave = NOTES[name]
    return "0040%02x%02x%02x%02x" % (v, octave, VELOCITY, INSTRUMENT)


def note_off(name):
    return "0140" + note_on(name)[4:]


def volume(v):
    return "0110%02x" % v


# ─── The C6 ───────────────────────────────────

class C6:
    """The XIAO running c6_tester.py. Times returned are laptop times."""

    def __init__(self, port, log_path=None):
        self.board = Board(port, "C6", log_path)
        self.board.on_line = self._line
        self.acks = []
        self.replies = []       # (t, handle, hex)
        self.links = []

    def start(self):
        """Restart the board for a clean radio, then run the tester."""
        mpremote_reset(self.board.port)
        for left in (3, 2, 1, 0):
            try:
                mpremote(self.board.port, "run", "--no-follow", os.path.join(HERE, "c6_boot.py"))
                break
            except BenchError:
                if not left:
                    raise
                time.sleep(2)
        info = self.board.open()
        self.board.sync()
        return info

    def _line(self, t, line):
        if line[:2] not in ("D ", "N ", "L ") or self.board.clock.offset is None:
            return False
        p = line.split(None, 3)
        try:
            when = self.board.clock.host(int(p[1]), t)
            if p[0] == "D":
                self.acks.append((when, int(p[3])))
            elif p[0] == "N":
                self.replies.append((when, int(p[2]), p[3] if len(p) > 3 else ""))
            else:
                text = line.split(None, 2)[2]
                self.links.append((when, text))
                print("  [Splat link] " + text)
        except (ValueError, IndexError):
            print("  [C6] unreadable line: " + line)
        return True

    def _ask(self, cmd, prefix, timeout):
        got = self.board.ask(cmd, (prefix, "E " + cmd.split()[0]), timeout)
        if got.startswith("E "):
            raise BenchError("The C6 reported: " + got[2:])
        return got[len(prefix):]

    def write(self, data, resp=0):
        """(laptop time sent, error)"""
        t, _, err = self._ask("w %s %d" % (data, resp), "S ", 5).split()
        return self.board.clock.host(int(t), self.board.last_t), int(err)

    def pair(self, n, first, second, gap_ms, resp, hold_s, clean):
        self.acks = []
        p = self._ask("pair %d %s %s %d %d %d %s" % (
            n, first, second, gap_ms * 1000, resp, hold_s * 1000, ",".join(clean)), "P %d " % n, 10).split()
        t1, _, e1, t2, _, e2 = [int(x) for x in p]
        near = self.board.last_t
        acks = sorted(self.acks) + [(None, None)] * 2
        return {"t": (self.board.clock.host(t1, near), self.board.clock.host(t2, near)),
                "err": (e1, e2), "acks": acks[:2] if resp else [(None, None)] * 2}

    def scan(self):
        return json.loads(self._ask("scan 4000", "V ", 10))

    def connect(self, i, interval_ms=None):
        extra = " %d %d" % (interval_ms * 1000, interval_ms * 1000) if interval_ms else ""
        return self._ask("conn %d%s" % (i, extra), "J ", 45)

    def drop(self):
        self._ask("disc", "J ", 10)

    def fake(self, mode, tap, gap, n, vol):
        return json.loads(self._ask("fake %s %d %d %d %d" % (mode, tap, gap, n, vol), "X ",
                                    30 + n * (tap + 1.5 * gap) / 1000))

    def look(self):
        self.board.send("look")
        while True:
            line = self.board.wait(("U ", "E look"), 40)
            if line.startswith("E "):
                raise BenchError(line)
            if line == "U done":
                return
            yield line[2:]

    def sync(self):
        self.board.sync()

    def close(self, hold=False):
        """hold: the C6 stays connected and keeps the Splat awake by itself."""
        if hold:
            self.board.close("hold", "J holding")
        else:
            self.board.close()


def mpremote_reset(port):
    """Plain reset, no `resume`: HARDWARE_PROTOCOL.md."""
    import subprocess
    try:
        subprocess.run([sys.executable, "-m", "mpremote", "connect", port, "reset"],
                       capture_output=True, timeout=90)
    except subprocess.TimeoutExpired:
        raise BenchError("The board on %s did not reset." % port)
    time.sleep(3)


def check_board(port):
    """MicroPython v1.28.0 and no program of its own, or stop."""
    out = mpremote(port, "exec", "import os; print('SSB', os.uname().release, os.uname().machine, "
                                 "'|', os.listdir('/'))")
    m = re.search(r"SSB (\S+) (.*?) \| (.*)", out)
    if not m:
        raise BenchError("Unexpected answer from the board: %r" % out)
    release, machine, files = m.groups()
    print("Board: %s, MicroPython %s" % (machine, release))
    if "C6" not in machine.upper():
        raise BenchError("This is not an ESP32-C6. Check the port.")
    if release != "1.28.0":
        raise BenchError("The bench needs MicroPython v1.28.0 (v1.29.0 has a known Splat fault).")
    if "'main.py'" in files:
        raise BenchError("This board has its own main.py, which would use the radio too. "
                         "Use a XIAO C6 with only MicroPython on it. Nothing was changed.")


def setup(port):
    check_board(port)
    mpremote(port, "exec", "import os\ntry:\n os.mkdir('%s')\nexcept OSError as e:\n print(e)" % ON_BOARD)
    files = [os.path.join(HERE, "c6_tester.py")] + [
        os.path.join(DRIVER, n) for n in ("ble_splat.py", "splat_link.py", "splat_api.py")]
    mpremote(port, "fs", "cp", *files, ":%s/" % ON_BOARD)
    print("Copied %s to %s on the board." % (", ".join(os.path.basename(f) for f in files), ON_BOARD))


def choose_splat(c6, interval_ms=None):
    """Light one Splat after another until the user says yes."""
    print("Looking for Splats...")
    found = c6.scan()
    if not found:
        raise BenchError("No Splat found. Switch it on, and switch off any companion that is using it.")
    print("Found %d." % len(found))
    for s in found:
        got = c6.connect(s["i"], interval_ms)
        if got != "ok":
            print("  Splat %d: %s" % (s["i"] + 1, got))
            continue
        c6.write(leds((255, 255, 255)))
        mine = yes("Is the Splat you want to test lit white now?")
        c6.write(ALL_OFF)
        if mine:
            return
        c6.drop()
    raise BenchError("No Splat was chosen.")


# ─── Pair runs ────────────────────────────────

def plan_run(gaps, resps, trials, controls, rng):
    """[(phase, gap_ms, resp)] with the 500 ms controls first and last, the rest shuffled."""
    main = [("main", g, r) for g in gaps for r in resps for _ in range(trials)]
    rng.shuffle(main)
    ctl = [(scoring.CONTROL_GAP, r) for r in resps for _ in range(controls)]
    return [("start",) + c for c in ctl] + main + [("end",) + c for c in ctl]


class PairRun:
    """Sends pairs and scores each one. kind: "colours" or "notes"."""

    def __init__(self, kind, c6, sense, now=time.perf_counter, sleep=time.sleep, rng=None):
        self.kind, self.c6, self.sense = kind, c6, sense
        self.now, self.sleep = now, sleep
        self.rng = rng or random.Random()
        self.t = TIMING[kind]
        self.names = list(COLOURS if kind == "colours" else NOTES)
        self.stream = "colours" if kind == "colours" else "chunks"
        self.trials = []

    def _on(self, name):
        return leds(COLOURS[name]) if self.kind == "colours" else note_on(name)

    def quiet(self):
        """Everything dark or silent, sent twice so one skipped write does not matter."""
        for _ in range(2):
            for d in [ALL_OFF] if self.kind == "colours" else [note_off(n) for n in self.names]:
                self.c6.write(d)
                self.sleep(0.1)

    def _window(self, t0, t1):
        self.sense.wait_past(self.stream, t1)
        if self.kind == "colours":
            return self.sense.colour(t0, t1)
        return self.sense.audio(t0, t1)[0]

    def calibrate(self):
        print("Calibrating: each %s alone. Keep the room dark and quiet." % self.kind[:-1])
        self.sleep(1.5)                     # microphone warm-up
        if self.kind == "notes":
            # Undoes a mute left by an earlier soundOff (known issue 2026-12-03).
            self.c6.write("00201300")
            self.sleep(1.5)
            self.c6.write(volume(VOLUME))
            self.sleep(0.1)
        self.quiet()
        self.sleep(1.0)
        end = self.now()
        rest = [self._window(end - 0.5, end - 0.25), self._window(end - 0.25, end)]
        refs = {n: [] for n in self.names}
        for _ in range(2):
            for n in self.names:
                t, err = self.c6.write(self._on(n))
                if err:
                    raise BenchError("The Bluetooth stack refused a write (%d)." % err)
                self.sleep(0.9 if self.kind == "notes" else 0.6)
                if self.kind == "notes":
                    refs[n] += [self._window(t + 0.15, t + 0.4), self._window(t + 0.6, t + 0.85)]
                else:
                    refs[n] += self._window(t + 0.3, t + 0.55)
                self.quiet()
                self.sleep(self.t["rest"])
        if self.kind == "colours" and max(r[1] for v in refs.values() for r in v) >= SENSOR_FULL:
            raise BenchError("The Splat is too bright for the sensor. Add --gain 1 (or 0), or move it away.")
        try:
            if self.kind == "colours":
                self.scorer = scoring.ColourScorer(refs, rest[0] + rest[1])
            else:
                self.rate = self.sense.audio(end - 0.2, end)[1] or 16000
                self.scorer = scoring.NoteScorer(refs, rest, self.rate)
        except scoring.CalibrationError as e:
            raise BenchError("Calibration failed: %s." % e)
        print("Calibration passed.")

    def _seen(self, t0, t1):
        """Set of names in a window; None when unclear."""
        w = self._window(t0, t1)
        if self.kind == "notes":
            return self.scorer.heard(w, self.rate)
        n = self.scorer.name(w)
        return None if n is None else set() if n == "off" else {n}

    def one(self, i, phase, gap, resp):
        first, second = self.rng.sample(self.names, 2)
        clean = [ALL_OFF] * 2 if self.kind == "colours" else [note_off(first), note_off(second)] * 2
        self.sleep(self.t["rest"])
        p = self.c6.pair(i, self._on(first), self._on(second), gap, resp, self.t["hold"], clean)
        t1, t2 = p["t"]
        before = self._seen(t1 - 0.25, t1 - 0.01)
        after = self._seen(t2 + self.t["after"], t2 + self.t["hold"] - 0.01)
        result = scoring.outcome(first, second, before, after, any(p["err"]),
                                 (t2 - t1) * 1000 - gap)
        glimpse = None
        if self.kind == "colours":
            glimpse = self.scorer.glimpsed(self._window(t1, t2 + self.t["after"]), first)
        trial = {"trial": i, "phase": phase, "gap_ms": gap, "resp": resp, "first": first,
                 "second": second, "outcome": result, "real_gap_ms": (t2 - t1) * 1000,
                 "first_seen": glimpse, "after": None if after is None else "+".join(sorted(after)) or "none",
                 "sent": p["t"], "err": p["err"], "acks": p["acks"]}
        self.trials.append(trial)
        if result == scoring.DIRTY:
            self.quiet()
        return trial

    def run(self, plan, on_trial=lambda t: None):
        synced = self.now()
        for i, (phase, gap, resp) in enumerate(plan):
            if self.now() - synced > 20:
                self.c6.sync()
                self.sense.sync()
                synced = self.now()
            on_trial(self.one(i, phase, gap, resp))

    def summary(self, plan):
        planned = {}
        for p in plan:
            planned[p] = planned.get(p, 0) + 1
        return scoring.summarise(self.trials, planned)


CSV_HEAD = ["trial", "phase", "asked_gap_ms", "real_gap_ms", "with_response", "position", "name",
            "command", "sent_s", "write_error", "answered_after_ms", "answer_status", "seen", "outcome"]


def csv_rows(run, trial, t0):
    """One line per command."""
    for k, name in enumerate((trial["first"], trial["second"])):
        ack_t, status = trial["acks"][k]
        if k == 0:
            seen = "" if trial["first_seen"] is None else "yes" if trial["first_seen"] else "no"
        else:
            seen = {scoring.OK: "yes", scoring.MISSED: "no", scoring.MISSED_BOTH: "no"}.get(trial["outcome"], "")
        yield [trial["trial"], trial["phase"], trial["gap_ms"], "%.2f" % trial["real_gap_ms"],
               trial["resp"], k + 1, name, run._on(name), "%.4f" % (trial["sent"][k] - t0),
               trial["err"][k], "" if ack_t is None else "%.1f" % ((ack_t - trial["sent"][k]) * 1000),
               "" if status is None else status, seen, trial["outcome"]]


def pairs(a, kind):
    if not a.stick and not (kind == "notes" and a.laptop_mic):
        raise BenchError("Add --stick PORT" + (" or --laptop-mic" if kind == "notes" else "") + ".")
    resps = {"both": [0, 1], "without": [0], "with": [1]}[a.response]
    rng = random.Random(a.seed)
    plan = plan_run(a.gaps, resps, a.trials, a.controls, rng)
    t = TIMING[kind]
    each = t["rest"] + t["hold"] + (0.2 if kind == "colours" else 0.4) + 0.15
    print("%d pairs, about %.0f minutes." % (len(plan), len(plan) * each / 60 + 0.5))
    mic = LaptopMic() if kind == "notes" and a.laptop_mic else None
    out = new_run_dir(kind)
    c6 = C6(a.c6, os.path.join(out, "raw_c6.txt"))
    sense = mic or StickSense(a.stick, os.path.join(out, "raw_stick.txt"))
    run = PairRun(kind, c6, sense, rng=rng)
    stopped = None
    try:
        sense_info = sense.start()
        if kind == "colours":
            if not yes("Is the sensor's data-line voltage checked (see README, Tool 1)?"):
                raise BenchError("Stopped before switching Grove power on.")
            sense.grove(1)
            if not sense.find()["found"]:
                raise BenchError("The colour sensor was not found. Run stick_check.py first.")
            sense.board.ask("colour 2 %d" % a.gain, "O colour")
        info = c6.start()
        choose_splat(c6, a.interval_ms)
        input("Put the %s in place, then press Enter." % (
            "sensor over the Splat and cover both" if kind == "colours" else "microphone beside the Splat"))
        sense.stream("c" if kind == "colours" else "a")
        run.calibrate()
        with open(os.path.join(out, "commands.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(CSV_HEAD)
            t0 = time.perf_counter()

            def show(trial):
                w.writerows(csv_rows(run, trial, t0))
                f.flush()
                n = trial["trial"] + 1
                if n % 25 == 0 or n == len(plan):
                    bad = sum(x["outcome"] in (scoring.MISSED, scoring.MISSED_BOTH) for x in run.trials)
                    print("  %d of %d pairs, %d with the second command missing" % (n, len(plan), bad))
            try:
                run.run(plan, show)
            except (BenchError, KeyboardInterrupt) as e:
                stopped = str(e) or "stopped by the user"
                print("STOPPED: " + stopped)
        s = run.summary(plan)
        seen = [x["first_seen"] for x in run.trials if x["first_seen"] is not None]
        notes = ["Run on %s, C6 MicroPython %s, seed %s." % (
            time.strftime("%Y-%m-%d %H:%M"), info["micropython"], a.seed),
            "Sensor: %s." % sense_info["machine"],
            "Radio interval: %s. Two writes closer together than this can reach the Splat together." % (
                "%d ms asked" % a.interval_ms if a.interval_ms else "MicroPython's default, 30-50 ms"),
            "Link events: %s." % ("; ".join(x for _, x in c6.links) or "none"),
            "Times in `commands.csv` are laptop seconds. Clock matching: C6 round trip %.1f ms."
            % (c6.board.clock.rtt * 1000)]
        if seen:
            notes.append("The first colour was seen, even briefly, in %d of %d pairs. A miss here can also "
                         "mean both writes arrived together." % (sum(seen), len(seen)))
        if sense.underruns or sense.errors:
            notes.append("Sensor stream: %d audio gaps, %d damaged lines." % (sense.underruns, sense.errors))
        if stopped:
            notes.append("STOPPED EARLY: " + stopped)
        text = scoring.report(kind[:-1], s, notes)
        with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
            f.write(text)
        print("\n" + text)
    finally:
        close_all(c6, sense)
        print("Saved in %s" % out)


def close_all(*things):
    for x in things:
        try:
            x.close()
        except Exception as e:
            print("  close failed: %s" % e)


# ─── Look, presses, extras ────────────────────

def watch(c6, label, data, wait=0.6):
    """Send one command and return a line with every reply that followed."""
    c6.replies = []
    t, err = c6.write(data)
    time.sleep(wait)
    got = ["%s (handle %d, %.0f ms)" % (h, handle, (when - t) * 1000) for when, handle, h in list(c6.replies)]
    line = "| %s | `%s` | %s | %s |" % (label, data, "refused %d" % err if err else "sent",
                                        "; ".join(got) or "none")
    print("  " + line)
    return line


TABLE = ["| Command | Bytes | Write | Replies |", "|---|---|---|---|"]


def with_splat(a, kind, body):
    out = new_run_dir(kind)
    c6 = C6(a.c6, os.path.join(out, "raw_c6.txt"))
    try:
        c6.start()
        choose_splat(c6, a.interval_ms)
        text = body(c6)
        with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(["# Splat %s" % kind, "", "Bag3 experiment: super splat companion bench.", ""]
                              + text) + "\n")
    finally:
        close_all(c6)
        print("Saved in %s" % out)


def look(c6, real=True):
    lines = ["## Services and characteristics", "", "```"]
    for line in c6.look():
        print("  " + line)
        lines.append(line)
    lines += ["```", "", "## Replies to commands we already use", ""] + TABLE
    known = [("readSwitches", READ_SWITCHES), ("readSwitches", READ_SWITCHES),
             ("readSwitches", READ_SWITCHES), ("keepAlive", KEEP_ALIVE), ("keepAlive", KEEP_ALIVE),
             ("setVolume 255", volume(255)), ("setLEDs green", leds(COLOURS["green"])),
             ("allLEDsOff", ALL_OFF), ("noteOn C", note_on("note_c")), ("noteOff C", note_off("note_c"))]
    lines += [watch(c6, *k) for k in known]
    if not real:
        return lines
    c6.replies = []
    print("Press and release the Splat a few times in the next 10 seconds.")
    time.sleep(10)
    lines += ["", "## Real presses, 10 s", ""] + [
        "- %.3f s: `%s`" % (when - c6.replies[0][0], h) for when, _, h in list(c6.replies)]
    print("  %d notifications" % len(c6.replies))
    return lines


def press_lines(c6, taps, vol):
    lines = ["Made-up button changes fed to the shipped driver, unmodified, with the radio live. "
             "The real button was ignored.", "",
             "| Game reaction | Tap (ms) | Average rest (ms) | Taps sent | Presses the game saw | Lost | "
             "Longest loop (ms) | Writes refused |", "|---|---|---|---|---|---|---|---|"]
    for tap, gap in ((60, 300), (120, 1000)):
        for mode in ("none", "colour", "piano"):
            r = c6.fake(mode, tap, gap, taps, vol)
            lost = 100 * (1 - r["seen"] / r["sent"]) if r["sent"] else 0
            lines.append("| %s | %d | %d | %d | %d | %.0f %% | %d | %d |" % (
                mode, tap, gap, r["sent"], r["seen"], lost, r["longest_loop_ms"], r["writes_refused"]))
            print("  " + lines[-1])
            if not r["link_up"]:
                lines.append("\nSTOPPED: the Splat link dropped.")
                print("STOPPED: the Splat link dropped.")
                return lines
    c6.write(volume(VOLUME))
    return lines


def presses(a):
    with_splat(a, "presses", lambda c6: press_lines(c6, a.taps, a.volume))


# Bytes from ble_splat.py's own functions. The units of duration, and what the
# index and identify numbers mean, are not known.
EXTRAS = [("readBattery", "0600", 1.5), ("identifySplat, data byte 1", "001001", 3),
          ("flashLEDs, all red, duration 10, 3 flashes", "0170ff3fff00000a03", 4),
          ("playLEDSequence 1, blue, duration 10, 1 loop", "0160010000ff0a01", 4),
          ("playRecordedSound 1, volume 100", "01200164", 4)]


def extras(a):
    if not a.user_confirmed:
        raise BenchError("These commands have never been tested. Run this only after the user has agreed, "
                         "with --user-confirmed.")

    def body(c6):
        c6._ask("unlock", "U ", 5)
        lines = list(TABLE)
        seen = []
        for name, data, wait in EXTRAS:
            if not yes("Send %s?" % name):
                continue
            lines.append(watch(c6, name, data, wait))
            seen.append("- **%s:** %s" % (name, input("What did the Splat do? ")))
            # Health check: light, sound and button still work.
            c6.write(ALL_OFF)
            time.sleep(0.1)
            c6.write(volume(VOLUME))
            time.sleep(0.1)
            c6.write(leds(COLOURS["green"]))
            time.sleep(0.1)
            c6.write(note_on("note_c"))
            time.sleep(0.4)
            c6.write(note_off("note_c"))
            lines.append(watch(c6, "check: readSwitches", READ_SWITCHES))
            ok = yes("Health check: is it green, and did it play a note?")
            c6.write(ALL_OFF)
            if not ok:
                seen.append("- **STOPPED:** health check failed after %s" % name)
                print("Stopping here. Don't send more commands to this Splat.")
                break
        return lines + ["", "## What the user saw", ""] + seen
    with_splat(a, "extras", body)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["ports", "setup", "look", "colours", "notes", "presses", "extras"])
    p.add_argument("--c6", metavar="PORT")
    p.add_argument("--stick", metavar="PORT")
    p.add_argument("--laptop-mic", action="store_true")
    p.add_argument("--trials", type=int, default=5, help="pairs per setting (default 5; real run 300)")
    p.add_argument("--controls", type=int, default=10, help="500 ms pairs at each end, per write type")
    p.add_argument("--gaps", type=lambda s: [int(x) for x in s.split(",")], default=GAPS)
    p.add_argument("--response", choices=["both", "with", "without"], default="both")
    p.add_argument("--interval-ms", type=int, help="ask for this radio interval instead of the default")
    p.add_argument("--gain", type=int, choices=range(4), default=2,
                   help="colours: sensor gain 0-3 (1x, 4x, 16x, 60x)")
    p.add_argument("--seed", type=int, default=random.randrange(10 ** 6))
    p.add_argument("--taps", type=int, default=50, help="presses: taps per row")
    p.add_argument("--volume", type=int, default=60, help="presses: animal sound volume, 0-255")
    p.add_argument("--user-confirmed", action="store_true", help="extras: the user agreed to them")
    a = p.parse_args()
    if a.what == "ports":
        print("\n".join(benchlib.list_ports()) or "No USB boards found.")
        return
    if not a.c6:
        p.error("add --c6 PORT")
    if a.what == "setup":
        setup(a.c6)
    elif a.what == "look":
        with_splat(a, "look", look)
    elif a.what == "presses":
        presses(a)
    elif a.what == "extras":
        extras(a)
    else:
        pairs(a, a.what)


if __name__ == "__main__":
    try:
        main()
    except BenchError as e:
        sys.exit("STOPPED: %s" % e)
    except KeyboardInterrupt:
        sys.exit("Stopped by you.")
