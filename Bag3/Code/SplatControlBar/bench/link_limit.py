#!/usr/bin/env python3
"""
link_limit.py -- Splat Bar bench: how many Splats can one C6 hold?
==================================================================
Adds one Splat at a time and holds them all, up to 12. Stops at the first failure and
says what failed. Steps, and what a pass looks like: LINK_LIMIT.md. Flashes nothing,
plays no sound, never sends soundOff or allTasksOff.

  python3 -m mpremote connect list
  python3 link_limit.py --port C6PORT --pretend PORT1 PORT2 --real 0

--pretend: boards that act as Splats, --each of them (4; stock firmware allows no more).
--real: how many real Splats you add at the end, by tapping them when asked.
Results: runs/<date>_<time>_limit/summary.md, results.json, raw.txt, pretend_1.txt ...
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time

from four_splats import HERE, BenchError, Usb, mpremote, prepare

# What counts as a pass
MARKS = (5, 8, 12)      # held for HOLD_MARK_S; the others for HOLD_S
HOLD_MARK_S = 60
HOLD_S = 6
JOIN_S = 40             # for one more Splat to join
TAP_S = 120             # the same for a real one, which you must tap
WAIT_MS = 150           # press message to game, slowest (80 ms of it can be the debounce)
SLOWER_MS = 60          # question to answer: how much slower than with 4 Splats
TRIP_MS = 400           # question to answer, slowest
FREE_MIN = 20000        # Bluetooth memory left, bytes
LOOP_MS = 50            # slowest loop
REJOIN_S = 10           # one leaves and one joins, with all the others playing

ERRORS = {
    "12": "ENOMEM: the Bluetooth stack has no free connection. On stock firmware this is its limit of 4",
    "16": "EBUSY: the radio was still busy with something else",
    "-519": "HCI 0x07: the Bluetooth controller is out of memory",
    "-521": "HCI 0x09: the Bluetooth controller's own connection limit",
    "-525": "HCI 0x0D: refused, limited resources",
}


class Limit:
    def __init__(self, usb, pretend, target, log=None):
        self.usb, self.pretend, self.target, self.log = usb, pretend, target, log
        self.info = None
        self.t = self.quiet = 0
        self.up, self.fake = set(), {}
        self.links, self.starts, self.errors, self.missed = [], [], [], []
        self.game, self.seconds, self.trips, self.memory = [], [], [], []
        self.rows, self.checks, self.failure = [], [], None
        self.ended = False

    # ─── What the C6 says ─────────────────────

    def pump(self):
        got = self.usb.lines()
        self.quiet = 0 if got else self.quiet + 1
        if self.quiet > 200 and not self.ended:
            raise BenchError("The C6 went silent. The last lines are in raw.txt.")
        for line in got:
            if self.log:
                self.log.write(line + "\n")
            try:
                self.take(line)
            except (ValueError, IndexError):
                pass                                # a driver message, or a cut line

    def take(self, line):
        a = line.split()
        if not a:
            return
        k = a[0]
        if k == "Traceback":
            raise BenchError("The program on the C6 stopped with an error. See raw.txt.")
        if k == "I":
            self.info = json.loads(line[2:])
        elif k == "Q":
            self.ended = True
        elif k == "L":
            t, spot, what = int(a[1]), int(a[2]), a[3]
            self.links.append((t, spot, what))
            (self.up.discard if what == "lost" else self.up.add)(spot)
            self.t = max(self.t, t)
        elif k == "E" and len(a) > 3:
            self.errors.append((int(a[1]), int(a[2]), " ".join(a[3:])))
        elif len(k) == 1 and k in "CXPGRM":
            n = tuple(int(x) for x in a[1:])
            if k == "C":
                self.fake[n[1]] = n[2]
            {"C": self.starts, "X": self.missed, "P": self.game, "G": self.seconds,
             "R": self.trips, "M": self.memory}[k].append(n)
            self.t = max(self.t, n[0])

    def wait(self, ready, limit):
        start = self.t
        while not ready():
            self.usb.nap()
            self.pump()
            if self.t - start > limit * 1000:
                return False
        return True

    # ─── The test ─────────────────────────────

    def check(self, ok, what):
        self.checks.append((bool(ok), what))
        print(("   PASS  " if ok else "   FAIL  ") + what)
        return bool(ok)

    def stop_at(self, n, why):
        self.failure = f"at {n}: {why}"
        self.check(False, f"{n} Splats: {why}")

    def join(self, n):
        """One more. How long it took in ms, or None."""
        start = self.t
        real = n > self.pretend
        self.usb.send(f"want {n}")
        if real:
            print(f"   Tap ONE sleeping real Splat ({n - self.pretend} of {self.target - self.pretend}).")
        if self.wait(lambda: len(self.up) >= n, TAP_S if real else JOIN_S):
            return self.t - start
        errors = [e for e in self.errors if e[0] >= start]
        tries = sum(1 for c in self.starts if c[0] >= start)
        if errors:
            code = errors[-1][2]
            why = f"the Bluetooth stack refused the connect: error {code} ({ERRORS.get(code, 'meaning not known')})"
        elif len(self.up) < n - 1:
            why = "others dropped out while it tried to join"
        elif tries:
            why = f"{tries} connects were started and none completed. MicroPython does not report why"
        else:
            why = "no further Splat was heard. This is not the C6's limit: check the pretend boards"
        self.stop_at(n, why)
        return None

    def hold(self, n, seconds, joined_from):
        """Hold n Splats and measure. A Splat that dropped out while the last one
        joined counts too."""
        start = self.t
        self.wait(lambda: self.t - start > seconds * 1000, seconds + 10)

        def since(rows):
            return [r for r in rows if r[0] > start]
        trips = [r for r in since(self.trips) if r[2]]
        waits = [p[3] for p in since(self.game) if p[3] >= 0]
        memory = self.memory[-1] if self.memory else (0, 0, -1, -1, -1)
        lost = [x for x in self.links if x[2] == "lost" and x[0] > joined_from]
        row = dict(n=n, held_s=seconds, lost=len(lost), missed=sum(x[2] for x in since(self.missed)),
                   presses=sum(1 for p in since(self.game) if p[2]),
                   trip=round(statistics.median(r[3] for r in trips)) if trips else None,
                   trip_max=max(r[4] for r in trips) if trips else None,
                   wait_max=max(waits) if waits else None,
                   loop=max([g[3] for g in since(self.seconds)] or [0]),
                   python_free=memory[2], idf_free=memory[3], idf_block=memory[4],
                   failed=self.trips[-1][6] - self.failed_before if self.trips else 0)
        self.failed_before = self.trips[-1][6] if self.trips else 0
        return row

    failed_before = 0

    def judge(self, row, base):
        n = row["n"]
        ok = self.check(not row["lost"], f"{n} Splats for {row['held_s']} s: {row['lost']} dropped out, joining included")
        ok &= self.check(not row["missed"] and not row["failed"],
                         f"{n} Splats: {row['presses']} presses, {row['missed']} press messages missing, "
                         f"{row['failed']} commands given up")
        ok &= self.check(row["wait_max"] is None or row["wait_max"] <= WAIT_MS,
                         f"{n} Splats: slowest press message to game {row['wait_max']} ms")
        if row["trip"] is not None and base:
            ok &= self.check(row["trip"] - base <= SLOWER_MS and row["trip_max"] <= TRIP_MS,
                             f"{n} Splats: question to answer {row['trip']} ms, slowest {row['trip_max']} "
                             f"({base} ms with {min(4, n)})")
        if row["idf_free"] >= 0:                # -1: this firmware cannot say
            ok &= self.check(row["idf_free"] >= FREE_MIN,
                             f"{n} Splats: {row['idf_free']} bytes of Bluetooth memory free")
        ok &= self.check(row["loop"] <= LOOP_MS, f"{n} Splats: slowest loop {row['loop']} ms")
        return ok

    def run(self):
        self.wait(lambda: self.info or self.t, 1)       # its first line can be missed
        marks = [m for m in MARKS if m < self.target] + [self.target]
        base = None
        for n in range(1, self.target + 1):
            start = self.t
            took = self.join(n)
            if took is None:
                return
            mark = n in marks
            row = self.hold(n, HOLD_MARK_S if mark else HOLD_S, start)
            row["join_ms"] = took
            self.rows.append(row)
            print(f"   {n:2} connected after {took} ms, lost {row['lost']}, answer {row['trip']} ms, "
                  f"free {row['idf_free']}")
            if n <= 4 and row["trip"] is not None:
                base = row["trip"]
            if mark:
                if not self.judge(row, base):
                    self.failure = f"at {n}: held, but not good enough (see the checks)"
                    return
            elif row["lost"]:
                self.stop_at(n, f"{row['lost']} dropped out while the last one joined or {n} were held")
                return
        self.rejoin()

    def rejoin(self):
        """One leaves and one joins, with all the others playing."""
        n, start = self.target, self.t
        spot = min(self.up)
        self.usb.send(f"let {spot}")
        self.wait(lambda: any(x[0] >= start and x[1] == spot and x[2] == "lost" for x in self.links), 5)
        left = self.t
        self.usb.send("take")
        ok = self.wait(lambda: len(self.up) == n, REJOIN_S)
        took = self.t - left
        others = [x for x in self.links if x[0] >= start and x[2] == "lost" and x[1] != spot]
        if not self.check(ok and not others, f"{n} Splats, one leaves: a Splat was back on its spot "
                          f"{'after %d ms' % took if ok else 'never'}, {len(others)} others dropped out"):
            self.failure = f"at {n}: a Splat that leaves cannot be replaced during play"

    def finish(self):
        self.usb.send("quit")
        self.wait(lambda: self.ended, 5)

    # ─── Results ──────────────────────────────

    def held(self):
        return max([r["n"] for r in self.rows if not r["lost"]] or [0])

    def results(self):
        return dict(target=self.target, pretend=self.pretend, held=self.held(), failure=self.failure,
                    checks=[dict(ok=o, what=w) for o, w in self.checks], rows=self.rows,
                    links=self.links, starts=self.starts, errors=self.errors, missed=self.missed,
                    memory=self.memory, trips=self.trips, seconds=self.seconds, game=self.game)

    def summary(self, note):
        good = not self.failure and len(self.rows) == self.target and all(o for o, w in self.checks)
        s = ["# Splat Bar bench: how many Splats one C6 holds", "", note, "",
             f"**{'PASS' if good else 'FAIL'}: {self.held()} of {self.target} held.**"
             + (f" First failure {self.failure.rstrip('.')}." if self.failure else ""), ""]
        s += [f"- {'PASS' if o else '**FAIL**'}: {w}" for o, w in self.checks]
        s += ["", "| Splats | Joined after | Dropped | Press messages missing | Question to answer | "
              "Slowest | Slowest loop | Free Bluetooth memory | Largest block | Free Python memory |",
              "|" + "---|" * 10]
        for r in self.rows:
            s.append("| {n} | {join_ms} ms | {lost} | {missed} | {trip} ms | {trip_max} ms | {loop} ms | "
                     "{idf_free} | {idf_block} | {python_free} |".format(**r))
        return "\n".join(s) + "\n"


# ─── The pretend Splats ───────────────────────

class Board:
    """One board running pretend_splats.py from memory; its lines go to a file."""

    def __init__(self, port, count, path, folder, number):
        self.port, self.said, self.lines = port, threading.Event(), []
        src = os.path.join(folder, f"pretend_{number}.py")
        with open(os.path.join(HERE, "pretend_splats.py"), encoding="utf-8") as f:
            text = f.read()
        with open(src, "w", encoding="utf-8") as f:
            f.write(text.replace("COUNT = 4 ", f"COUNT = {count} "))
        self.log = open(path, "w", encoding="utf-8")
        self.p = subprocess.Popen([sys.executable, "-m", "mpremote", "connect", port, "resume", "run", src],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True,
                                  encoding="utf-8", errors="replace")
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.log.write(line)
            self.log.flush()
            if line.startswith("F "):
                print(f"   {self.port}: {line.strip()}")
            self.lines = (self.lines + [line.strip()])[-20:]
            if line.startswith("I "):
                self.said.set()

    def started(self):
        if not self.said.wait(90):
            raise BenchError(f"The pretend Splats on {self.port} did not start: "
                             + (" / ".join(self.lines[-4:]) or "no answer"))
        print(f"   {self.port}: {self.lines[0]}")

    def stop(self):
        self.p.terminate()
        self.p.wait(5)
        self.log.close()
        try:
            mpremote(self.port, "reset", resume=False, timeout=90)
        except BenchError as e:
            print(f"   {self.port}: {e}\n   Unplug it and plug it in again to bring its own program back.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", required=True, help="the C6 under test")
    p.add_argument("--pretend", nargs="*", default=[], metavar="PORT")
    p.add_argument("--each", type=int, default=4, help="pretend Splats per board (default 4)")
    p.add_argument("--real", type=int, default=0, help="real Splats to add at the end")
    p.add_argument("--target", type=int, help="stop at this many (default: all there are, 12 at most)")
    p.add_argument("--interval", type=int, default=0, metavar="MS",
                   help="connection interval; default is the stack's own, 30 to 50 ms")
    p.add_argument("--external-antenna", action="store_true", help="only for a C6 with a u.FL antenna fitted")
    a = p.parse_args()
    if a.port in a.pretend or len(set(a.pretend)) < len(a.pretend):
        p.error("every board needs its own port")
    pretend = len(a.pretend) * a.each
    target = min(12, a.target or pretend + a.real)
    if not 1 <= target <= pretend + a.real:
        p.error("not enough Splats: %d pretend and %d real" % (pretend, a.real))
    pretend = min(pretend, target)
    if a.real and target < pretend + a.real:
        pretend = target - a.real if target > a.real else 0
        print(f"Using {pretend} pretend Splats.")
    usb = bench = None
    boards = []
    folder = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S") + "_limit")
    note = "Stopped early."
    try:
        prepare(a.port, a.external_antenna, files=[os.path.join(HERE, "c6_limit.py")],
                start=f"import c6_limit\nc6_limit.run(12, {a.interval})\n")
        os.makedirs(folder)
        with tempfile.TemporaryDirectory() as d, \
                open(os.path.join(folder, "raw.txt"), "w", encoding="utf-8") as log:
            usb = Usb(a.port)
            left = pretend
            for i, port in enumerate(a.pretend):
                if left > 0:
                    path = os.path.join(folder, f"pretend_{i + 1}.txt")
                    boards.append(Board(port, min(a.each, left), path, d, i + 1))
                    left -= a.each
            for b in boards:
                b.started()
            bench = Limit(usb, pretend, target, log)
            try:
                bench.run()
                note = "Complete run. " + (f"{pretend} pretend and {target - pretend} real Splats, interval "
                                           f"{a.interval or '30 to 50'} ms.")
            finally:
                try:
                    bench.finish()                  # lets the Splats go
                except (BenchError, OSError) as e:
                    print("  " + str(e))
                usb.close()
                with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
                    json.dump(bench.results(), f)
                with open(os.path.join(folder, "summary.md"), "w", encoding="utf-8") as f:
                    f.write(bench.summary(note))
    except KeyboardInterrupt:
        print("\nStopped.")
    except (BenchError, OSError) as e:
        print("\nSTOPPED: " + str(e))
    finally:
        for b in boards:
            b.stop()
        if usb:
            usb.close()
            try:
                mpremote(a.port, "reset", resume=False)
            except BenchError as e:
                print("  " + str(e))
    if bench:
        print("\n" + bench.summary(note) + "\nSaved in " + folder)
    return 0 if bench and bench.checks and not bench.failure and note != "Stopped early." else 1


if __name__ == "__main__":
    sys.exit(main())
