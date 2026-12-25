#!/usr/bin/env python3
"""
knob_log.py -- Splat Bar bench: does the knob's switch bounce? (B2)
===================================================================
Press the knob 50 times. The board sends what the knob says every 10 ms; this script
counts the bounces and plays the same log through lib/bar_knob.py, which must find 50
presses. Steps, and what a result means: KNOB_LOG.md. Saves nothing on the board.

  python3 -m mpremote connect list
  python3 knob_log.py --port PORT
  python3 knob_log.py --again runs/<folder>/raw.txt --made 50     # judge an old log anew

Results: runs/<date>_<time>_knob/summary.md, results.json, raw.txt
"""
import argparse
import json
import os
import sys
import time

from four_splats import BAR, HERE, BenchError, Usb, launch, mpremote

sys.path.insert(0, os.path.join(BAR, "lib"))
import bar_config as cfg
import bar_knob

PRESSES = 50
SHORT_MS = 30           # no finger presses or lets go this fast: the switch bounced
LATE_MS = 25            # a read this late could have missed something


class Clock:
    """The time in the log, for bar_knob."""
    t = 0

    def ticks_ms(self):
        return self.t

    def ticks_diff(self, a, b):
        return a - b


class Log:
    """Every read: (ms, status, count), or (ms, None, 0) when the knob did not answer."""

    def __init__(self):
        self.reads = []
        self.gaps = 0           # reads lost between two lines

    def take(self, line):
        a = line.split()
        if not a or a[0] != "K":
            return
        t = int(a[1])
        rows = []
        for x in a[2:]:
            n = x.split(".")
            t += int(n[0])
            rows.append((t, None, 0) if n[1] == "x" else (t, int(n[1]), int(n[2])))
        if self.reads and int(a[1]) != self.reads[-1][0]:
            self.gaps += 1
        self.reads += rows

    def bounces(self):
        """(ms, what, status) for each thing a clean switch cannot do."""
        out = []
        rest = was = None
        edge = None                             # ms of the last clean edge
        for t, status, count in self.reads:
            if status is None:
                was = None
                continue
            pressed, clicked = bool(status & 2), bool(status & 4)
            if rest is None:
                rest = was = pressed
            if was is None:
                was = pressed
            down, before = pressed != rest, was != rest
            if clicked and not before:
                out.append((t, "clicked and pressed" if down else "clicked", status))
            elif clicked and down:
                out.append((t, "let go and pressed again", status))
            elif down != before and not clicked and edge is not None and t - edge < SHORT_MS:
                out.append((t, "pressed again at once", status))
            elif before and not down and not clicked:
                out.append((t, "let go without a click", status))
                rest, down = was, True          # an edge was missed: the bit is inverted since
            if down != before or clicked:
                edge = t
            was = pressed
        return out

    def clicks(self):
        """What a driver without a filter would count."""
        return sum(1 for r in self.reads if r[1] is not None and r[1] & 4)

    def replay(self):
        """What lib/bar_knob.py makes of it: (event, ms)."""
        clock, real = Clock(), bar_knob.time
        now = [None]

        class Bus:
            def writeto(self, addr, data):
                pass

            def readfrom(self, addr, n):
                t, status, count = now[0]
                if status is None:
                    raise OSError(19)
                return bytes((status, 0, 0, 0, count & 255, count >> 8))
        out = []
        bar_knob.time = clock
        try:
            knob = bar_knob.Knob(bar_knob.Twist(Bus()))
            for now[0] in self.reads:
                clock.t = now[0][0]
                out += [(ev, clock.t) for ev, n in knob.poll()]
        finally:
            bar_knob.time = real
        return out

    def results(self, made):
        b = self.bounces()
        ev = [e for e, t in self.replay()]
        waits = [y[0] - x[0] for x, y in zip(self.reads, self.reads[1:])]
        return dict(made=made, reads=len(self.reads), clicks=self.clicks(),
                    bounces=[dict(ms=t, what=w, status=s) for t, w, s in b],
                    late=sum(w > LATE_MS for w in waits), slowest=max(waits or [0]),
                    no_answer=sum(r[1] is None for r in self.reads), gaps=self.gaps,
                    presses=ev.count("down") + ev.count("double"), doubles=ev.count("double"),
                    holds=ev.count("hold"))


def summary(r, note):
    bounced = len(r["bounces"])
    if r["reads"] == 0 or r["no_answer"] > r["reads"] // 10 or r["gaps"]:
        head = "NO RESULT: the knob or the USB link dropped out too often"
    elif r["presses"] != r["made"]:
        head = f"FAIL: you pressed {r['made']} times, the bar's knob code found {r['presses']}"
    elif bounced:
        head = f"PASS: the switch bounces, and the bar's knob code still found all {r['made']} presses"
    else:
        head = f"PASS: no bounce seen, and the bar's knob code found all {r['made']} presses"
    kinds = {}
    for b in r["bounces"]:
        kinds[b["what"]] = kinds.get(b["what"], 0) + 1
    s = ["# Splat Bar bench: does the knob's switch bounce? (B2)", "", note, "", f"**{head}.**", "",
         f"- Bounces: {bounced}" + "".join(f"; {n} x {k}" for k, n in kinds.items()),
         f"- Clicks the knob reported: {r['clicks']}. Without the filter each would count as a press.",
         f"- Taken as part of a double press: {r['doubles']}. As a hold: {r['holds']}.",
         f"- Reads: {r['reads']}, slowest gap {r['slowest']} ms, {r['late']} over {LATE_MS} ms, "
         f"{r['no_answer']} without an answer."]
    return "\n".join(s) + "\n"


def record(usb, log, raw):
    """Until you press Enter. Everything the board sends goes to raw."""
    def pump():
        for line in usb.lines():
            raw.write(line + "\n")
            if line.startswith("Traceback"):
                raise BenchError("The program on the board stopped with an error. See raw.txt.")
            try:
                log.take(line)
            except (ValueError, IndexError):
                log.gaps += 1                       # a cut line
    for _ in range(200):
        usb.nap()
        pump()
        if log.reads:
            break
    else:
        raise BenchError("Nothing from the board.")
    if all(r[1] is None for r in log.reads):
        raise BenchError("The knob does not answer. Check its cable, and --sda and --scl.")
    usb.ask(f"Press the knob {PRESSES} times, the way you normally would, and count. Don't turn it.\n"
            "Then press Enter here. ")
    for _ in range(20):                             # what is still on its way
        usb.nap()
    pump()
    a = usb.ask(f"How many presses did you make? Enter for {PRESSES}: ").strip()
    return int(a) if a.isdigit() else PRESSES


def save(folder, log, made, note):
    r = log.results(made)
    text = summary(r, note)
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
        json.dump(r, f)
    with open(os.path.join(folder, "summary.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print("\n" + text + "\nSaved in " + folder)
    return 0 if "**PASS" in text else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port")
    p.add_argument("--sda", type=int, default=cfg.I2C_SDA, help="GPIO number (default 22, XIAO C6 pad D4)")
    p.add_argument("--scl", type=int, default=cfg.I2C_SCL, help="GPIO number (default 23, XIAO C6 pad D5)")
    p.add_argument("--again", metavar="RAW", help="judge the raw.txt of an earlier run anew")
    p.add_argument("--made", type=int, default=PRESSES, help="with --again: how many presses it holds")
    a = p.parse_args()
    log = Log()
    if a.again:
        with open(a.again, encoding="utf-8") as f:
            for line in f:
                try:
                    log.take(line)
                except (ValueError, IndexError):
                    log.gaps += 1
        print(summary(log.results(a.made), "From " + a.again))
        return 0
    if not a.port:
        p.error("--port is needed")
    usb, code = None, 1
    try:
        out = mpremote(a.port, "exec", "import os; print('SB', os.listdir('/'))")
        if "SB " not in out:
            raise BenchError(f"Unexpected answer from the board: {out!r}")
        if "'main.py'" in out:
            raise BenchError("This board has its own main.py, which may use the knob's pins too. "
                             "Use a board with only MicroPython on it. Nothing was changed.")
        with open(os.path.join(HERE, "knob_reads.py"), encoding="utf-8") as f:
            text = f.read().replace("SDA, SCL, EVERY_MS = 22, 23,", f"SDA, SCL, EVERY_MS = {a.sda}, {a.scl},")
        launch(a.port, text)
        folder = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S") + "_knob")
        os.makedirs(folder)
        with open(os.path.join(folder, "raw.txt"), "w", encoding="utf-8") as raw:
            usb = Usb(a.port)
            made = record(usb, log, raw)
        code = save(folder, log, made, time.strftime("Pressed by hand, %Y-%m-%d."))
    except KeyboardInterrupt:
        print("\nStopped.")
    except (BenchError, OSError) as e:
        print("\nSTOPPED: " + str(e))
    finally:
        if usb:
            usb.close()
            try:
                mpremote(a.port, "reset", resume=False)
            except BenchError as e:
                print("  " + str(e))
    return code


if __name__ == "__main__":
    sys.exit(main())
