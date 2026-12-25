#!/usr/bin/env python3
"""
four_splats.py -- Splat Bar bench: sleeping, lost and returning Splats
======================================================================
Runs the bar's Bluetooth code on one XIAO C6 with stock MicroPython v1.28.0 and 4 real
Splats. Steps, and what a pass looks like: README.md. No sounds; never sends soundOff
or allTasksOff.

  python3 -m mpremote connect list             # find the C6's port
  python3 four_splats.py --port PORT           # about 8 minutes, 3 to 5 of them waiting
  python3 four_splats.py --port PORT --no-sleep     # skip the waiting part

It copies 6 files into /barbench on the C6 and starts them from memory: after a reset the
C6 is as before. Results: runs/<date>_<time>/summary.md, results.json and raw.txt.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BAR = os.path.dirname(HERE)
DRIVER = os.path.join(os.path.dirname(BAR), "SplatCompanions", "lib")
FILES = [os.path.join(BAR, "lib", "bar_config.py"), os.path.join(BAR, "lib", "bar_splats.py"),
         os.path.join(HERE, "c6_four.py")] + [
             os.path.join(DRIVER, n) for n in ("ble_splat.py", "splat_link.py", "splat_api.py")]
ON_BOARD = "/barbench"
NAMES = ("red", "green", "purple", "yellow")

# What counts as a pass
RETURN_MS = 5000        # from the first advert heard to playing again
WAIT_MEDIAN_MS = 30     # announcement to game
WAIT_SLOWEST_MS = 150   # the 80 ms debounce can hold back a quick second change
SLOWER_MS = 50          # how much a search may add to a Splat's usual answer time
GIVE_UP_S = 180
ASLEEP_S = 15           # no advert for this long: asleep
ASLEEP_MAX_S = 360


class BenchError(Exception):
    """A problem the user needs to read; printed without a traceback."""


# ─── The C6 over USB ──────────────────────────

def mpremote(port, *args, resume=True, timeout=60):
    cmd = [sys.executable, "-m", "mpremote", "connect", port] + ["resume"] * resume + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise BenchError(f"No answer on {port}. Is Thonny or a browser tab using it?")
    if p.returncode:
        raise BenchError(f"mpremote failed on {port}:\n{(p.stderr or p.stdout).strip()}")
    return p.stdout


def prepare(port, external, files=(), start=None):
    """files: more files for the C6. start: what runs there instead of the last two lines of c6_boot.py."""
    out = mpremote(port, "exec", "import os; print('SB', os.uname().release, '|', "
                                 "os.uname().machine, '|', os.listdir('/'))")
    m = re.search(r"SB (\S+) \| (.*?) \| (.*)", out)
    if not m:
        raise BenchError(f"Unexpected answer from the board: {out!r}")
    release, machine, there = m.groups()
    print(f"Board: {machine}, MicroPython {release}")
    if "C6" not in machine:
        raise BenchError("This is not an ESP32-C6. Nothing was changed.")
    if release != "1.28.0":
        raise BenchError("The bench needs MicroPython v1.28.0 (v1.29.0 holds only 2 Splats). "
                         "Nothing was changed.")
    if "'main.py'" in there:
        raise BenchError("This board has its own main.py, which would use the radio too. "
                         "Use a XIAO C6 with only MicroPython on it. Nothing was changed.")
    if f"'{ON_BOARD[1:]}'" not in there:
        mpremote(port, "exec", f"import os; os.mkdir('{ON_BOARD}')")
    mpremote(port, "fs", "cp", *FILES, *files, f":{ON_BOARD}/")
    with open(os.path.join(HERE, "c6_boot.py"), encoding="utf-8") as f:
        boot = f.read()
    if external:
        boot = boot.replace("ANTENNA = 0", "ANTENNA = 1")
    if start:
        boot = boot[:boot.index("import c6_four")] + start
    launch(port, boot)


def launch(port, boot):
    """Restart the board and run this text on it, from memory."""
    mpremote(port, "reset", resume=False)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "boot.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(boot)
        for left in (3, 2, 1, 0):
            time.sleep(2)
            try:
                mpremote(port, "run", "--no-follow", path)
                return
            except BenchError:
                if not left:
                    raise


class Usb:
    """The C6's lines, read in the background. Tells it every 2 s that we are here,
    unless talk is False: then it only listens."""

    def __init__(self, port, talk=True):
        import serial
        self.ser = serial.Serial(port, 115200, timeout=0.05, write_timeout=2)
        self.got, self.lock, self.dead, self.open = [], threading.Lock(), None, True
        threading.Thread(target=self._read, args=(talk,), daemon=True).start()

    def _read(self, talk):
        buf, said = b"", 0
        while self.open:
            try:
                buf += self.ser.read(self.ser.in_waiting or 1)
                if talk and time.monotonic() - said > 2:
                    said = time.monotonic()
                    self.ser.write(b".\n")
            except Exception as e:
                self.dead = str(e) or type(e).__name__
                return
            *lines, buf = buf.split(b"\n")
            if lines:
                with self.lock:
                    self.got += [s.decode("utf-8", "replace").strip() for s in lines]

    def lines(self):
        if self.dead and self.open:
            raise BenchError(f"The USB link to the C6 dropped: {self.dead}")
        with self.lock:
            got, self.got = self.got, []
        return got

    def send(self, s):
        self.ser.write((s + "\n").encode())

    def nap(self):
        time.sleep(0.05)

    def ask(self, text):
        return input(text)

    def close(self):
        self.open = False
        time.sleep(0.2)
        self.ser.close()


# ─── The test ─────────────────────────────────

class Bench:
    def __init__(self, usb, log=None):
        self.usb, self.log = usb, log
        self.info = None
        self.t = 0                                  # C6 time, ms
        self.told, self.game = [], []               # (t, spot, down), (t, spot, down, wait)
        self.links, self.adverts = [], []           # (t, spot, what), (t, spot)
        self.seconds, self.memory = [], []
        self.up = set()
        self.order = []
        self.steps, self.checks = [], []
        self.naps = self.quiet = 0
        self.ended = False

    def pump(self):
        got = self.usb.lines()
        self.quiet = 0 if got else self.quiet + 1
        if self.quiet > 200 and not self.ended:     # about 10 s; it speaks every second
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
        elif k in "APHLGM" and len(k) == 1:
            t = int(a[1])
            if k == "L":
                spot, what = int(a[2]), a[3]
                self.links.append((t, spot, what))
                if what == "lost":
                    self.up.discard(spot)
                else:
                    self.up.add(spot)
                    if what == "new":
                        self.order.append(spot)
            else:
                n = [int(x) for x in a[2:]]
                {"A": self.told, "P": self.game, "H": self.adverts, "G": self.seconds,
                 "M": self.memory}[k].append((t, *n))
            self.t = max(self.t, t)

    def wait(self, ready, hint=None, limit=GIVE_UP_S):
        """Until ready(), by the C6's clock. False after `limit` seconds."""
        start = self.t
        told = False
        while not ready():
            self.usb.nap()
            self.pump()
            if hint and not told and self.t - start > 30000:
                print("   " + hint)
                told = True
            if self.t - start > limit * 1000:
                return False
        return True

    def ask(self, text):
        a = self.usb.ask(text)
        self.usb.nap()
        self.pump()
        return a.strip().lower()

    def check(self, ok, what):
        self.checks.append((bool(ok), what))
        print(("   PASS  " if ok else "   FAIL  ") + what)

    def presses(self, name, text, count):
        self.pump()
        start = self.t
        self.ask(f"{text} Then press Enter here. ")
        self.wait(lambda s=self.t: self.t - s > 1200)
        a = self.ask(f"   How many presses did you make in all? Enter for {count}: ")
        made = int(a) if a.isdigit() else count
        step = dict(name=name, start=start, end=self.t, made=made)
        step["game"] = sum(1 for p in self.game if start < p[0] <= self.t and p[2])
        step["told"] = sum(1 for p in self.told if start < p[0] <= self.t and p[2])
        step["asked"] = sum(1 for p in self.game if start < p[0] <= self.t and p[2] and p[3] < 0)
        waits = [p[3] for p in self.game if start < p[0] <= self.t and p[3] >= 0]
        step["median"] = statistics.median(waits) if waits else None
        step["slowest"] = max(waits) if waits else None
        self.steps.append(step)
        why = ""
        if step["game"] < made:
            why = (": the Splats announced only %d, so look at the taps, not at the bar" % step["told"]
                   if step["told"] <= step["game"] else ": the bar lost some, tell me")
        self.check(step["game"] == made, f"{name}: {made} pressed, the game got {step['game']}{why}")
        self.check(waits and step["median"] <= WAIT_MEDIAN_MS and step["slowest"] <= WAIT_SLOWEST_MS,
                   f"{name}: message to game {step['median']} ms, slowest {step['slowest']} ms")

    def back(self, spots, since):
        """Did they come back, how fast, and to the right color?"""
        for s in spots:
            ready = [t for t, spot, what in self.links if spot == s and what == "back" and t > since]
            heard = [t for t, spot in self.adverts if spot == s and t > since]
            took = ready[-1] - heard[0] if ready and heard else None
            self.check(took is not None and took <= RETURN_MS,
                       f"{NAMES[s]}: " + ("did not come back" if not ready else
                                          "came back, but its first advert was not noted" if not heard else
                                          f"playing {took} ms after it was first heard"))

    def same_colors(self, what):
        self.check(self.ask(f"   {what} the same color as before? Enter = yes, n = no: ")[:1] != "n",
                   f"{what} the same color as before (you said)")

    def run(self, sleep=True):
        self.wait(lambda: self.info or self.t, limit=1)     # its first line can be missed
        print("\n1. JOINING. Touch nothing but what is asked.")
        for n in range(4):
            if len(self.up) <= n:
                print("   Tap ONE sleeping Splat. It should turn %s." % NAMES[n])
            if not self.wait(lambda: len(self.up) > n, "Nothing yet. Tap it again, or try another."):
                raise BenchError("No further Splat joined in %d s." % GIVE_UP_S)
            self.wait(lambda s=self.t: self.t - s > 4000)
        self.check(self.order == [0, 1, 2, 3], "four Splats on four spots, in order")
        print("\n2. ALL FOUR")
        self.presses("All four", "   Press each Splat 3 times, any pace. It turns white while pressed.", 12)
        print("\n3. TWO GO MISSING\n   Switch the RED and the GREEN Splat off.")
        off = self.t
        self.wait(lambda: self.up == {2, 3}, "Red or green still answers. Is it off?")
        self.check(self.up == {2, 3}, "red and green are reported lost, the others stay")
        self.presses("Two missing", "   Press PURPLE 5 times and YELLOW 5 times, any pace.", 10)
        print("\n4. THEY COME BACK\n   Switch GREEN on, then RED. Tap them if nothing happens.")
        self.wait(lambda: len(self.up) == 4, "Still waiting. Tap the dark one.")
        self.back((1, 0), off)
        self.same_colors("Red and green are")
        if sleep:
            self.sleep()
        self.compare()

    def sleep(self):
        print("\n5. FALLING ASLEEP. The C6 lets PURPLE and YELLOW go. Touch nothing; this takes"
              "\n   about 3 minutes, 6 at most.")
        start = self.t
        self.usb.send("let 2 3")
        self.wait(lambda: self.up == {0, 1}, limit=20)
        # The C6 reports only the first advert, so ask it anew every ASLEEP_S.
        while True:
            mark = self.t
            self.usb.send("fresh")
            self.wait(lambda: self.t - mark > ASLEEP_S * 1000, limit=ASLEEP_S + 5)
            if not [1 for t, s in self.adverts if s in (2, 3) and t > mark]:
                break
            if self.t - start > ASLEEP_MAX_S * 1000:
                print("   They did not fall asleep, so this part says nothing about sleep.")
                break
        asleep = self.t
        slept = self.t - start < ASLEEP_MAX_S * 1000
        if slept:
            print("   Both are asleep: silent for %d s, after %d s." % (ASLEEP_S, (asleep - start) // 1000))
        self.usb.send("take")
        print("   Tap PURPLE, then YELLOW.")
        self.wait(lambda: len(self.up) == 4, "Still waiting. Tap the dark one again.")
        self.check(slept, "purple and yellow fell asleep")
        self.back((2, 3), asleep)
        self.same_colors("Purple and yellow are")

    def compare(self):
        """Do connected Splats answer more slowly while the bar searches?"""
        mean = {}
        worst = {}
        for g in self.seconds:
            search, rest = g[2], g[4:]
            for i in range(0, len(rest) - 3, 4):
                spot, n, longest, avg = rest[i:i + 4]
                if spot in (2, 3) and g[1] >= 2:
                    mean.setdefault(search, []).append(avg)
                    worst[search] = max(worst.get(search, 0), longest)
        self.answers = {k: (statistics.mean(v), worst[k]) for k, v in mean.items()}
        a, b = self.answers.get(0), self.answers.get(1)
        self.check(a and b and b[0] - a[0] <= SLOWER_MS,
                   "searching does not slow the others: an answer every %s ms, %s while searching"
                   % (a and round(a[0]), b and round(b[0])))

    def finish(self):
        self.usb.send("quit")
        self.wait(lambda: self.ended, limit=5)

    # ─── Results ──────────────────────────────

    def by_count(self):
        """For each number of connected Splats: free memory, answers, slowest loop."""
        out = {}
        for t, n, py, idf, block in self.memory:
            out.setdefault(n, {}).update(python_free=py, idf_free=idf, idf_block=block)
        for g in self.seconds:
            d = out.setdefault(g[1], {})
            d["slowest_loop"] = max(d.get("slowest_loop", 0), g[3])
            for i in range(4, len(g) - 3, 4):
                d.setdefault("gaps", []).append(g[i + 3])
        for d in out.values():
            if "gaps" in d:
                d["answer_every"] = round(statistics.mean(d.pop("gaps")))
        return dict(sorted(out.items()))

    def results(self):
        return dict(checks=[dict(ok=o, what=w) for o, w in self.checks], steps=self.steps,
                    links=self.links, adverts=self.adverts, game=self.game, told=self.told,
                    seconds=self.seconds, memory=self.memory,
                    by_connected={str(k): v for k, v in self.by_count().items()})

    def summary(self, note):
        bad = sum(1 for o, w in self.checks if not o)
        s = ["# Splat Bar bench: four Splats", "", note, "",
             f"**{'FAIL: %d of %d checks' % (bad, len(self.checks)) if bad else 'PASS: all %d checks' % len(self.checks)}**", ""]
        s += [f"- {'PASS' if o else '**FAIL**'}: {w}" for o, w in self.checks]
        s += ["", "Presses found only by asking (never announced): "
              + str(sum(x["asked"] for x in self.steps)), "",
              "| Splats connected | Free Python memory | Free Bluetooth memory | Largest block | "
              "An answer every | Slowest loop |", "|---|---|---|---|---|---|"]
        for n, d in self.by_count().items():
            s.append("| %d | %s | %s | %s | %s ms | %s ms |" % (n, *[d.get(k, "-") for k in (
                "python_free", "idf_free", "idf_block", "answer_every", "slowest_loop")]))
        return "\n".join(s) + "\n"


def save(bench, folder, note):
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
        json.dump(bench.results(), f)
    with open(os.path.join(folder, "summary.md"), "w", encoding="utf-8") as f:
        f.write(bench.summary(note))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", required=True)
    p.add_argument("--no-sleep", action="store_true", help="skip part 5")
    p.add_argument("--external-antenna", action="store_true", help="only for a C6 with a u.FL antenna fitted")
    a = p.parse_args()
    usb = bench = None
    folder = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S"))
    note = "Stopped early."
    try:
        prepare(a.port, a.external_antenna)
        os.makedirs(folder)
        with open(os.path.join(folder, "raw.txt"), "w", encoding="utf-8") as log:
            usb = Usb(a.port)
            bench = Bench(usb, log)
            try:
                bench.run(sleep=not a.no_sleep)
                note = "Complete run" + (", without the sleep part." if a.no_sleep else ".")
            finally:
                try:
                    bench.finish()                  # lets the Splats go
                except (BenchError, OSError) as e:
                    print("  " + str(e))
                usb.close()
                save(bench, folder, note)
    except KeyboardInterrupt:
        print("\nStopped.")
    except (BenchError, OSError) as e:
        print("\nSTOPPED: " + str(e))
    finally:
        if usb:
            try:
                mpremote(a.port, "reset", resume=False)
            except BenchError as e:
                print("  " + str(e))
    if bench:
        print("\n" + bench.summary(note) + "\nSaved in " + folder)
    return 0 if bench and bench.checks and all(o for o, w in bench.checks) and note != "Stopped early." else 1


if __name__ == "__main__":
    sys.exit(main())
