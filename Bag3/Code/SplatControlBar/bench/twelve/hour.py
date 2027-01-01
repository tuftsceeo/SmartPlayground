#!/usr/bin/env python3
"""
hour.py -- 12 Splat Test: the rehearsal and the hour
====================================================
  python3 hour.py --port BARPORT --who 1 2 3 4 5 6 7 8 9 10 --real 2 --minutes 60
Starts the bar's program, lets in only these stand-ins and real Splats, and runs until
all were connected for --minutes in total, or --max minutes are over. Asks nothing. Prints each join,
loss and return. Results: runs/<date>_<time>_<label>/raw.txt, summary.md, results.json.
"""
import argparse
import json
import os
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from four_splats import BenchError, Usb, prepare  # noqa: E402
from judge import judge, name, summary  # noqa: E402

START = "import c6_hour\nc6_hour.run()\n"
SILENT_S = 15


class Ear:
    """The bar's lines, into raw.txt and a list. Opens the port again if USB drops."""

    def __init__(self, port, path):
        self.port = port
        self.raw = open(path, "a", encoding="utf-8")
        self.lines = []                          # all but the G and A lines kept for judging
        self.usb = Usb(port)
        self.heard = time.monotonic()
        self.breaks = 0

    def note(self, text):
        self.raw.write(f"{time.strftime('%H:%M:%S')} # {text}\n")
        self.raw.flush()

    def pump(self):
        """New lines. Raises BenchError when the bar stays silent."""
        try:
            got = self.usb.lines()
        except BenchError as e:
            got = []
            self.note(str(e))
            self._open_again()
        if got:
            self.heard = time.monotonic()
        elif time.monotonic() - self.heard > SILENT_S:
            self.note("silent")
            self._open_again()
        for line in got:
            self.raw.write(f"{time.strftime('%H:%M:%S')} {line}\n")
            if line.startswith("Traceback"):
                raise BenchError("The bar's program stopped with an error. See raw.txt.")
        self.raw.flush()
        self.lines += [x for x in got if x[:2] not in ("A ", "P ", "M ", "H ")]
        return got

    def _open_again(self):
        self.breaks += 1
        if self.breaks > 5:
            raise BenchError("The bar went silent and did not come back: a bar restart, or its USB cable.")
        try:
            self.usb.close()
        except Exception:
            pass
        for _ in range(10):
            time.sleep(2)
            try:
                self.usb = Usb(self.port)
                break
            except Exception as e:
                self.note(f"port not back: {e}")
        else:
            raise BenchError("The bar's USB port did not come back.")
        self.heard = time.monotonic()
        self.usb.send("")
        self.usb.send("again")

    def close(self):
        self.usb.close()
        self.raw.close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", required=True)
    p.add_argument("--who", nargs="+", type=int, required=True, help="numbers of the stand-ins")
    p.add_argument("--real", type=int, default=2)
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--max", type=float, default=90, help="minutes after the last one joined")
    p.add_argument("--gather", type=float, default=20, help="minutes for all to join")
    p.add_argument("--label", default="hour")
    a = p.parse_args()
    need = len(set(a.who)) + a.real
    if need > 12:
        p.error("the bar holds 12")
    folder = os.path.join(HERE, "runs", f"{time.strftime('%Y-%m-%d_%H%M%S')}_{a.label}")
    signal.signal(signal.SIGTERM, lambda *x: sys.exit("stopped"))
    print(f"Needs {need}: stand-ins {a.who}, {a.real} real", flush=True)
    prepare(a.port, False, files=[os.path.join(HERE, "c6_hour.py")], start=START)
    os.makedirs(folder)
    ear = Ear(a.port, os.path.join(folder, "raw.txt"))
    ear.note(f"need {need}, stand-ins {a.who}, real {a.real}, minutes {a.minutes}")
    only = "only " + " ".join(str(n) for n in a.who + ([0] if a.real else []))
    begun = time.monotonic()
    told = judged = asked = 0
    r, problem = judge([], need, a.real, a.minutes), None
    try:
        while True:
            time.sleep(0.2)
            got, now = ear.pump(), time.monotonic()
            changes = [x.split() for x in got if x.startswith("L ") and len(x.split()) == 4]
            if not r["devices"] and now - asked > 3:
                asked = now
                ear.usb.send(only)
            if not changes and now - judged < 5:
                continue
            judged = now
            r = judge(ear.lines, need, a.real, a.minutes)
            clock = time.strftime("%H:%M:%S")
            for x in changes:
                who = r["who"].get(int(x[2]))
                print(f"{clock} {name(who) if who else 'spot ' + x[2]} {x[3]}, {r['up']} connected", flush=True)
            if now - told > 60:
                told = now
                print(f"{clock} {r['up']} connected, {r['full_ms'] / 60000:.1f} min with all, "
                      f"drops {r['drops']}, restarts {r['restarts']}", flush=True)
            if r["full_ms"] >= a.minutes * 60000:
                break
            if r["full_at"] is None and now - begun > a.gather * 60:
                print("They did not all join.")
                break
            if r["full_at"] is not None and r["end"] - r["full_at"] > a.max * 60000:
                print("Time is up.")
                break
    except (BenchError, KeyboardInterrupt, SystemExit) as e:
        problem = str(e) or type(e).__name__
        ear.note(problem)
        print("STOPPED: " + problem, flush=True)
    lines = list(ear.lines)
    try:
        ear.usb.send("quit")
        time.sleep(3)
    except Exception:
        pass
    ear.close()
    r = judge(lines, need, a.real, a.minutes)
    if problem:
        r["why"].append(problem)
        if r["verdict"] == "PASS":
            r["verdict"] = "UNANSWERED"
    with open(os.path.join(folder, "summary.md"), "w", encoding="utf-8") as f:
        f.write(summary(r, need, a.minutes))
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, indent=1)
    print(summary(r, need, a.minutes) + "Saved in " + folder)


if __name__ == "__main__":
    main()
