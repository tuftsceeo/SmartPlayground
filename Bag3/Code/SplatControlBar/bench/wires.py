#!/usr/bin/env python3
"""
wires.py -- Splat Bar bench: card reader and knob on the same two wires (B3)
============================================================================
You tap a card and use the knob, first apart, then together. The board runs the bar's own
reader and knob code; this script checks that nothing is lost and nothing is made up.
Steps, and what a pass looks like: WIRES.md. About 3 minutes.

  python3 -m mpremote connect list
  python3 wires.py --port PORT

It copies 6 files into /barbench on the board and starts them from memory: after a reset
the board is as before. Results: runs/<date>_<time>_wires/summary.md, results.json, raw.txt
"""
import argparse
import json
import os
import sys
import time

from four_splats import BAR, DRIVER, HERE, ON_BOARD, BenchError, Usb, launch, mpremote

sys.path.insert(0, os.path.join(BAR, "lib"))
import bar_config as cfg

FILES = [os.path.join(BAR, "lib", n) for n in ("bar_config.py", "bar_knob.py", "bar_nfc.py")] + [
    os.path.join(DRIVER, n) for n in ("pn532.py", "nfc_reader.py")] + [os.path.join(HERE, "c6_wires.py")]
KNOB, READER = 0x3F, 0x24
TAPS = 10
PRESSES = 10
TURN = 24               # steps in one full turn of the Twist
QUIET_S = 20

# What counts as a pass. My choice, not a measured need.
UNREAD_MS = 100         # a finger holds the knob down about this long at least
TURN_OFF_BY = 1         # nobody stops exactly at the mark


class Bench:
    def __init__(self, usb, log=None):
        self.usb, self.log = usb, log
        self.t = 0                              # the board's time, ms
        self.events, self.cards = [], []        # (t, what, steps), (t, ms, knob reads, text)
        self.failed, self.seconds = [], []      # (t, address), (t, passes, gap, ok, ok, us, us)
        self.checks, self.parts = [], []
        self.quiet = 0

    def pump(self):
        got = self.usb.lines()
        self.quiet = 0 if got else self.quiet + 1
        if self.quiet > 200:                    # about 10 s; it speaks every second
            raise BenchError("The board went silent. The last lines are in raw.txt.")
        for line in got:
            if self.log:
                self.log.write(line + "\n")
            try:
                self.take(line)
            except (ValueError, IndexError):
                pass                            # a cut line, or a driver message

    def take(self, line):
        a = line.split(None, 4)
        if not a:
            return
        if a[0] == "Traceback":
            raise BenchError("The program on the board stopped with an error. See raw.txt.")
        if a[0] not in ("E", "C", "X", "S"):
            return
        t = int(a[1])
        if a[0] == "E":
            self.events.append((t, a[2], int(a[3])))
        elif a[0] == "C":
            self.cards.append((t, int(a[2]), int(a[3]), a[4]))
        elif a[0] == "X":
            self.failed.append((t, int(a[2])))
        else:
            row = [int(x) for x in line.split()[1:]]
            if len(row) == 7:
                self.seconds.append(tuple(row))
        self.t = max(self.t, t)

    def wait(self, ms):
        start = self.t
        while self.t - start < ms:
            self.usb.nap()
            self.pump()

    def check(self, ok, what):
        self.checks.append((bool(ok), what))
        print(("   PASS  " if ok else "   FAIL  ") + what)

    def count(self, what, usual):
        a = self.usb.ask(f"   How many {what} did you make? Enter for {usual}: ").strip()
        return int(a) if a.isdigit() else usual

    def part(self, name, text):
        """One thing for you to do. text None: only wait. Returns what the board saw."""
        self.pump()
        start = self.t
        if text:
            self.usb.ask(text + "\n   Then press Enter here. ")
            self.usb.nap()
            self.pump()
            self.wait(1200)
        else:
            self.wait(QUIET_S * 1000)

        def seen(rows):
            return [r for r in rows if start < r[0] <= self.t]
        ev, sec = seen(self.events), seen(self.seconds)
        p = dict(name=name, cards=len(seen(self.cards)), card_ms=[c[1] for c in seen(self.cards)],
                 reads=[c[2] for c in seen(self.cards)],
                 presses=sum(e[1] in ("down", "double") for e in ev),
                 steps=sum(e[2] for e in ev if e[1] == "turn"),
                 back=sum(-e[2] for e in ev if e[1] == "turn" and e[2] < 0),
                 holds=sum(e[1] == "hold" for e in ev),
                 knob_failed=sum(x[1] == KNOB for x in seen(self.failed)),
                 reader_failed=sum(x[1] == READER for x in seen(self.failed)),
                 unread=max([s[2] for s in sec] or [0]),
                 away=sum(not (s[3] and s[4]) for s in sec),
                 passes=min([s[1] for s in sec] or [0]),
                 knob_us=max([s[5] for s in sec] or [0]), reader_us=max([s[6] for s in sec] or [0]))
        self.parts.append(p)
        return p

    def wires(self, p):
        """The checks that hold for every part."""
        self.check(p["knob_failed"] == p["reader_failed"] == p["away"] == 0,
                   "%s: both answered every time (knob failed %d times, reader %d)"
                   % (p["name"], p["knob_failed"], p["reader_failed"]))
        self.check(0 < p["unread"] <= UNREAD_MS, "%s: the knob was never unread for more than %d ms (longest %d)"
                   % (p["name"], UNREAD_MS, p["unread"]))

    def run(self):
        for _ in range(200):
            self.usb.nap()
            self.pump()
            if len(self.seconds) >= 3:
                break
        s = self.seconds[-1] if self.seconds else (0,) * 7
        if not s[3] or not s[4]:
            raise BenchError(f"No answer from {'the knob' if s[4] else 'the reader' if s[3] else 'knob and reader'}. "
                             "Check the wires, the reader's two small switches (I2C), and --sda and --scl.")

        print(f"\n1. HANDS OFF. No card near the reader, don't touch the knob. {QUIET_S} seconds.")
        p = self.part("Hands off", None)
        self.check(p["cards"] == p["presses"] == p["steps"] == p["back"] == 0,
                   "Hands off: nothing was made up (%d cards, %d presses, %d steps)"
                   % (p["cards"], p["presses"], p["steps"]))
        self.wires(p)

        print("\n2. CARD ONLY")
        p = self.part("Card only", f"   Tap the card {TAPS} times. Lift it a hand's width and wait about 2 seconds"
                                   "\n   each time. Don't touch the knob.")
        made = self.count("taps", TAPS)
        self.check(p["cards"] == made, f"Card only: {made} taps, {p['cards']} read")
        self.check(p["presses"] == 0 and p["steps"] == 0, "Card only: the knob stayed quiet")
        self.wires(p)

        print("\n3. BOTH AT ONCE: PRESS")
        p = self.part("Card and presses", f"   Press the knob {PRESSES} times with one hand, any pace, while the other hand"
                                          "\n   keeps tapping the card. Don't turn the knob. Count only the presses.")
        made = self.count("presses", PRESSES)
        self.check(p["presses"] == made and not p["holds"], f"Card and presses: {made} presses, {p['presses']} counted")
        self.check(p["cards"] > 0, f"Card and presses: cards were read meanwhile ({p['cards']})")
        self.wires(p)

        print("\n4. BOTH AT ONCE: TURN")
        p = self.part("Card and turning", "   Turn the knob one full turn to the right, slowly, while the other hand keeps"
                                          "\n   tapping the card. A pencil mark on the knob helps. Don't press it.")
        self.check(abs(abs(p["steps"]) - TURN) <= TURN_OFF_BY,
                   f"Card and turning: a full turn is {TURN} steps, {abs(p['steps'])} counted")
        self.check(p["steps"] > 0, "Card and turning: right counts up" if p["steps"] > 0 else
                   "Card and turning: right counts DOWN, so the bar would go the wrong way")
        self.check(p["presses"] == 0 and p["cards"] > 0,
                   f"Card and turning: no press was made up, and cards were read meanwhile ({p['cards']})")
        self.wires(p)

    # ─── Results ──────────────────────────────

    def results(self):
        return dict(checks=[dict(ok=o, what=w) for o, w in self.checks], parts=self.parts, events=self.events,
                    cards=[c[:3] for c in self.cards], failed=self.failed, seconds=self.seconds)

    def summary(self, note):
        bad = sum(not o for o, w in self.checks)
        head = (f"FAIL: {bad} of {len(self.checks)} checks" if bad else
                f"PASS: all {len(self.checks)} checks" if self.checks else "NO RESULT")
        s = ["# Splat Bar bench: card reader and knob on the same wires (B3)", "", note, "", f"**{head}.**", ""]
        s += [f"- {'PASS' if o else '**FAIL**'}: {w}" for o, w in self.checks]
        s += ["", "| Part | Slowest card read | Knob reads during a card | Knob unread at most | Longest transfer "
              "knob / reader | Fewest loops in a second |", "|---|---|---|---|---|---|"]
        for p in self.parts:
            s.append("| %s | %s ms | %s | %d ms | %.1f / %.1f ms | %d |" % (
                p["name"], max(p["card_ms"] or ["-"], key=lambda x: x if x != "-" else 0),
                min(p["reads"] or ["-"], key=lambda x: x if x != "-" else 0), p["unread"],
                p["knob_us"] / 1000, p["reader_us"] / 1000, p["passes"]))
        return "\n".join(s) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", required=True)
    p.add_argument("--sda", type=int, default=cfg.I2C_SDA, help="GPIO number (default 22, XIAO C6 pad D4)")
    p.add_argument("--scl", type=int, default=cfg.I2C_SCL, help="GPIO number (default 23, XIAO C6 pad D5)")
    a = p.parse_args()
    usb = bench = None
    folder = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S") + "_wires")
    note = "Stopped early."
    try:
        out = mpremote(a.port, "exec", "import os; print('SB', os.listdir('/'))")
        if "SB " not in out:
            raise BenchError(f"Unexpected answer from the board: {out!r}")
        if "'main.py'" in out:
            raise BenchError("This board has its own main.py, which may use the same pins. "
                             "Use a board with only MicroPython on it. Nothing was changed.")
        if f"'{ON_BOARD[1:]}'" not in out:
            mpremote(a.port, "exec", f"import os; os.mkdir('{ON_BOARD}')")
        mpremote(a.port, "fs", "cp", *FILES, f":{ON_BOARD}/")
        launch(a.port, f"import sys\nsys.path.insert(0, '{ON_BOARD}')\nimport c6_wires\n"
                       f"c6_wires.Tester({a.sda}, {a.scl}).run()\n")
        os.makedirs(folder)
        with open(os.path.join(folder, "raw.txt"), "w", encoding="utf-8") as log:
            usb = Usb(a.port)
            bench = Bench(usb, log)
            bench.run()
            note = time.strftime("Complete run, %Y-%m-%d.")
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
    if not bench:
        return 1
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
        json.dump(bench.results(), f)
    with open(os.path.join(folder, "summary.md"), "w", encoding="utf-8") as f:
        f.write(bench.summary(note))
    print("\n" + bench.summary(note) + "\nSaved in " + folder)
    return 0 if note != "Stopped early." and all(o for o, w in bench.checks) else 1


if __name__ == "__main__":
    sys.exit(main())
