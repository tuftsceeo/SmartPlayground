#!/usr/bin/env python3
"""
two_boards.py -- Splat Bar bench: the whole program on two bare boards
======================================================================
Steps, and what a pass looks like: TWO_BOARDS.md. No rings, knob or reader needed.

  python3 two_boards.py --main PORT1 --bt PORT2              # about 15 minutes
  python3 two_boards.py --main PORT1 --bt PORT2 --minutes 60
  python3 two_boards.py --main PORT1 --bt PORT2 --remove     # take it all off again

It puts the bar's program on both boards, and it stays there until --remove.
Results: runs/<date>_<time>_boards/summary.md, results.json and raw.txt.
"""
import argparse
import ast
import json
import os
import re
import sys
import tempfile
import time

from four_splats import BenchError, mpremote

HERE = os.path.dirname(os.path.abspath(__file__))
BAR = os.path.dirname(HERE)
LIBS = [os.path.join(BAR, "lib"), os.path.join(os.path.dirname(BAR), "SplatCompanions", "lib")]
ENTRY = {"main": os.path.join(BAR, "boards", "main", "main.py"),
         "bt": os.path.join(BAR, "boards", "bluetooth", "main.py")}
NAME = {"main": "main board", "bt": "Bluetooth board"}
OURS = "# Splat control bar"     # how our main.py begins
CUSTOM = "Splat bar BT 12-link"
with open(os.path.join(BAR, "lib", "bar_config.py"), encoding="utf-8") as f:
    RESET_PIN = int(re.search(r"(?m)^RESET_PIN = (\d+)", f.read()).group(1))
OWN_FILES = ("/main.py", "/spots.json", "/crash.txt", "/games/barbench.py")

# What counts as a pass. My choice, not measured needs.
LOOP_MS = 150           # slowest pass of a loop, as for a press in the other benches
FREE_KB = 20            # ESP-IDF memory that stays free
BACK_S = 60             # after a restart every Splat is back
WAIT_S = 300            # for all Splats to join


def files_for(board):
    """Every file this board's program loads, from its import lines."""
    todo, got = [ENTRY[board], os.path.join(HERE, "bar_bench.py")], []
    while todo:
        path = todo.pop()
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module] if isinstance(node, ast.ImportFrom) else [])
            for n in names:
                for lib in LIBS:
                    p = os.path.join(lib, n + ".py")
                    if os.path.exists(p) and p not in got:
                        got.append(p)
                        todo.append(p)
                        break
    return sorted(got) + [os.path.join(HERE, "bar_bench.py")]


# ─── Putting it on, taking it off ─────────────

def look(port, board):
    """(MicroPython version, board name) of a board we may use."""
    out = mpremote(port, "exec", "\n".join([
        "import os, machine",
        # Stopped in the middle of a pulse, it would hold the Bluetooth board in reset.
        f"machine.Pin({RESET_PIN}, machine.Pin.IN)" if board == "main" else "",
        "try: head = open('/main.py').readline()",
        "except OSError: head = ''",
        "print('SB', os.uname().release, '|', os.uname().machine, '|', head)"]), timeout=120)
    m = re.search(r"SB (\S+) \| (.*?) \| ?(.*)", out)
    if not m:
        raise BenchError(f"Unexpected answer from the {NAME[board]}: {out!r}")
    release, machine, head = m.groups()
    print(f"{NAME[board]}: {machine}, MicroPython {release}")
    if "C6" not in machine or not release.startswith("1.28.0"):
        raise BenchError(f"The {NAME[board]} must be an ESP32-C6 with MicroPython v1.28.0. Nothing was changed.")
    if head.strip() and not head.startswith(OURS):
        raise BenchError(f"The {NAME[board]} has its own main.py. Use a board with only MicroPython on it. "
                         "Nothing was changed.")
    return release, machine


def quiet(port):
    """Before anything is done to the Bluetooth board: the main board would reset it over the
    wire, 12 s after the link went silent. look() has stopped its program; without main.py it
    does not start again, and after a reset the wire hangs free."""
    mpremote(port, "exec", "\n".join([
        "import os",
        "try: os.remove('/main.py')",
        "except OSError: pass"]), timeout=120)
    mpremote(port, "reset", resume=False)


def install(port, board, limit):
    with tempfile.TemporaryDirectory() as d:
        files = files_for(board)
        config = files[[os.path.basename(f) for f in files].index("bar_config.py")]
        with open(config, encoding="utf-8") as f:
            text = re.sub(r"(?m)^SPLAT_LIMIT = \d+", f"SPLAT_LIMIT = {limit}", f.read())
        files.remove(config)
        files.append(os.path.join(d, "bar_config.py"))
        with open(files[-1], "w", encoding="utf-8") as f:
            f.write(text)
        mpremote(port, "exec", "\n".join([
            "import os",
            "for p in ('/lib', '/games'):",
            "    try: os.mkdir(p)",
            "    except OSError: pass",
            "for p in ('/spots.json', '/crash.txt'):",
            "    try: os.remove(p)",
            "    except OSError: pass"]), timeout=120)
        mpremote(port, "fs", "cp", *files, ":/lib/", timeout=180)
        if board == "main":
            mpremote(port, "fs", "cp", os.path.join(HERE, "barbench.py"), ":/games/barbench.py")
        mpremote(port, "fs", "cp", ENTRY[board], ":/main.py")     # last: a half-copied board stays idle
    mpremote(port, "reset", resume=False)


def remove(port, board):
    names = list(OWN_FILES) + ["/lib/" + os.path.basename(f) for f in files_for(board)]
    mpremote(port, "exec", "\n".join([
        "import os",
        f"for p in {names!r}:",
        "    try: os.remove(p)",
        "    except OSError: pass"]), timeout=120)
    mpremote(port, "reset", resume=False)
    print(f"{NAME[board]}: the bar's program is off again.")


class Port:
    """A board's USB. It goes away when the board restarts, and is opened again."""

    def __init__(self, port):
        self.port, self.ser, self.buf, self.tried = port, None, b"", 0

    def lines(self):
        import serial
        if self.ser is None:
            if time.monotonic() - self.tried < 0.3:
                return []
            self.tried = time.monotonic()
            try:
                self.ser = serial.Serial(self.port, 115200, timeout=0, write_timeout=2)
            except (OSError, serial.SerialException):
                return []
        try:
            self.buf += self.ser.read(4096)
        except (OSError, serial.SerialException):
            self.close()
            return []
        *lines, self.buf = self.buf.split(b"\n")
        return [s.decode("utf-8", "replace").strip() for s in lines]

    def send(self, s):
        try:
            self.ser.write((s + "\n").encode())
            return True
        except Exception:
            return False

    def close(self):
        if self.ser:
            try:
                self.ser.close()
            except OSError:
                pass
        self.ser, self.buf = None, b""


# ─── The test ─────────────────────────────────

class Test:
    def __init__(self, ports, splats, minutes, rate, restarts=True, wire=True, now=None, nap=None):
        self.ports, self.want, self.minutes, self.rate = ports, splats, minutes, rate
        self.restarts, self.wire = restarts, wire
        self.now, self.nap = now or time.monotonic, nap or (lambda: time.sleep(0.02))
        self.began = self.now()
        self.raw = []
        self.events = []                 # [s, board, what, spot]
        self.boots = {"main": 0, "bt": 0}
        self.up = {"main": set(), "bt": set()}
        self.link = {"main": False, "bt": False}
        self.last = {}                   # board -> newest @S
        self.seconds = []                # every @S
        self.parts = []                  # (name, passed, what happened)

    def s(self):
        return round(self.now() - self.began, 1)

    def note(self, board, what, spot=None):
        self.events.append([self.s(), board, what, spot])
        if what != "press":
            m, s = divmod(int(self.s()), 60)
            print(f"  {m:3d}:{s:02d}  {NAME[board]}: {what}" + (f", spot {spot + 1}" if spot is not None else ""))

    def read(self):
        for board, port in self.ports.items():
            for line in port.lines():
                self.raw.append(f"{self.s()} {board} {line}")
                try:
                    self.line(board, line)
                except (ValueError, IndexError):
                    pass                 # cut off by a restart
        self.nap()

    def line(self, board, line):
        kind, _, rest = line.partition(" ")
        if kind == "@I":
            self.boots[board] += 1
            self.up[board] = set()
            self.link[board] = False
            why = json.loads(rest).get("cause")
            self.note(board, f"started (reset cause {why})")
        elif kind == "@S":
            d = dict(json.loads(rest), board=board, s=self.s())
            self.last[board] = d
            self.seconds.append(d)
        elif kind == "@L":
            self.link[board] = rest.split()[1] == "1"
            self.note(board, "serial link up" if self.link[board] else "serial link DOWN")
        elif kind in ("@J", "@D", "@P"):
            spot = int(rest.split()[1])
            if kind == "@P":
                self.events.append([self.s(), board, "press", spot])
                return
            (self.up[board].add if kind == "@J" else self.up[board].discard)(spot)
            self.note(board, "a Splat is here" if kind == "@J" else "a Splat is GONE", spot)
        elif kind == "@N":
            self.note(board, "no reset came")
        elif line.startswith("Traceback") or "[FAIL]" in line:
            self.note(board, line)

    def until(self, what, seconds):
        end = self.now() + seconds
        while self.now() < end:
            self.read()
            if what():
                return True
        return False

    def all_here(self):
        return all(self.link.values()) and len(self.up["main"]) >= self.want == len(self.up["bt"])

    def part(self, name, ok, text):
        self.parts.append((name, ok, text))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {text}")

    def count(self, what, board, since):
        return sum(1 for e in self.events if e[0] >= since and e[1] == board and e[2].startswith(what))

    def run(self):
        print("\n1. Start")
        ok = self.until(lambda: all(self.link.values()), 60)
        if not ok:
            silent = [NAME[b] for b in self.boots if b not in self.last]
            self.part("Start", False, "nothing from the " + " and the ".join(silent) if silent else
                      "both boards run, but the serial link stays down: check D6, D7 and GND")
            return
        self.part("Start", True, "both boards run and hear each other")
        print(f"\n2. Joining: switch {self.want} Splats on, and tap any that sleep")
        t = self.now()
        ok = self.until(self.all_here, WAIT_S)
        self.part("Joining", ok, f"{len(self.up['main'])} of {self.want} Splats after {self.now() - t:.0f} s")
        if not self.up["main"]:
            return
        self.want = min(self.want, len(self.up["main"]))
        print(f"\n3. A game for {self.minutes} minutes: blue, green while pressed. Press Splats now and then")
        t, boots = self.s(), dict(self.boots)        # before the start: a game can crash a board
        self.ports["main"].send(f"rate {self.rate}")
        self.ports["main"].send(f"game {self.want}")
        self.until(lambda: self.last.get("main", {}).get("game") == "barbench", 5)
        n = len(self.seconds)
        self.until(lambda: False, self.minutes * 60)
        gone = self.count("a Splat is GONE", "bt", t)
        down = self.count("serial link DOWN", "main", t)
        self.part("No drops", not gone, f"{gone} drops. Did you switch one off or carry it away? Then it counts here too"
                  if gone else "0 drops")
        self.part("No restarts", self.boots == boots, f"main board {self.boots['main'] - boots['main']}, "
                  f"Bluetooth board {self.boots['bt'] - boots['bt']}; serial link down {down} times")
        bt, main = self.count("press", "bt", t), self.count("press", "main", t)
        self.part("Presses", bt == main, f"the Bluetooth board counted {bt}, the main board got {main}")
        for b in ("main", "bt"):
            d = [x for x in self.seconds[n:] if x["board"] == b]
            if not d:
                self.part(f"Loop, {NAME[b]}", False, "no reports")
                continue
            slow, mean = max(x["longest"] for x in d), sum(x["mean"] for x in d) / len(d)
            self.part(f"Loop, {NAME[b]}", slow <= LOOP_MS, f"{mean:.1f} ms on average, slowest {slow} ms")
            least = min(x.get("least", 0) for x in d) / 1024
            self.part(f"Memory, {NAME[b]}", least >= FREE_KB,
                      f"ESP-IDF: at least {least:.0f} KB free, largest block {min(x.get('block', 0) for x in d) / 1024:.0f} KB; "
                      f"Python: at least {min(x['py'] for x in d) / 1024:.0f} KB free")
        d = self.last.get("main", {})
        self.part("ESP-NOW", d.get("sent", 0) > 0 and not d.get("refused"),
                  f"{d.get('sent', 0)} messages sent, {d.get('refused', 0)} refused by the radio")
        if self.restarts:
            print("\n4. Restarts: the script stops each board on purpose. Touch nothing")
            self.restart("bt", "hang", "Watchdog, Bluetooth board", 30)
            self.restart("main", "hang", "Watchdog, main board", 30)
            if self.wire:
                self.restart("bt", "quiet", "Reset wire", 30)

    def restart(self, board, how, name, seconds):
        n, t = self.boots[board], self.now()
        self.ports[board].send(how)
        if not self.until(lambda: self.boots[board] > n, seconds):
            self.part(name, False, f"the {NAME[board]} did not restart within {seconds} s")
            self.until(self.all_here, 60)
            return
        came = self.now() - t
        ok = self.until(self.all_here, BACK_S)
        self.part(name, ok, f"restarted after {came:.0f} s, {len(self.up['main'])} of {self.want} Splats back "
                            f"{self.now() - t - came:.0f} s later")

    def save(self, runs, facts):
        d = os.path.join(runs, time.strftime("%Y-%m-%d_%H%M%S") + "_boards")
        os.makedirs(d)
        drops = [e for e in self.events if e[2] != "press"]
        with open(os.path.join(d, "summary.md"), "w", encoding="utf-8") as f:
            f.write("# Two boards\n\n" + "".join(f"- {x}\n" for x in facts) + "\n| | Part | What happened |\n|---|---|---|\n")
            f.write("".join(f"| {'PASS' if ok else '**FAIL**'} | {a} | {b} |\n" for a, ok, b in self.parts))
            f.write("\n## Joins, drops and restarts\n\n| s | Board | What | Spot |\n|---|---|---|---|\n")
            f.write("".join(f"| {s} | {NAME[b]} | {w} | {'' if x is None else x + 1} |\n" for s, b, w, x in drops))
        with open(os.path.join(d, "results.json"), "w", encoding="utf-8") as f:
            json.dump({"parts": self.parts, "events": self.events, "seconds": self.seconds}, f)
        with open(os.path.join(d, "raw.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(self.raw) + "\n")
        return d


def main():
    a = argparse.ArgumentParser(description="The bar's whole program on two bare boards. Steps: TWO_BOARDS.md")
    a.add_argument("--main", required=True, metavar="PORT", help="the main board")
    a.add_argument("--bt", required=True, metavar="PORT", help="the Bluetooth board")
    a.add_argument("--splats", type=int, default=12, help="how many Splats you have (12)")
    a.add_argument("--minutes", type=float, default=10, help="length of the game (10)")
    a.add_argument("--rate", type=int, default=4, help="ESP-NOW messages a second (4)")
    a.add_argument("--stock", action="store_true", help="the Bluetooth board has stock firmware: 4 Splats at most")
    a.add_argument("--no-wire", action="store_true", help="the reset wire is not there yet")
    a.add_argument("--no-restarts", action="store_true", help="skip part 4")
    a.add_argument("--keep", action="store_true", help="the program is on the boards already")
    a.add_argument("--remove", action="store_true", help="take the program off both boards, nothing else")
    a = a.parse_args()
    ports = {"main": a.main, "bt": a.bt}
    try:
        found = {b: look(p, b) for b, p in ports.items()}
        if a.remove:
            for b, p in ports.items():
                remove(p, b)             # the main board first: then the reset wire is quiet
            return 0
        if CUSTOM not in found["bt"][1] and not a.stock:
            raise BenchError("The Bluetooth board doesn't have our firmware. Install it (../BUILD_FIRMWARE.md), swap the "
                             "two ports if you mixed them up, or use --stock for 4 Splats. Nothing was changed.")
        limit = 4 if a.stock else 12
        if not a.keep:
            quiet(a.main)
        for b in ("bt", "main"):         # the main board last, for the same reason
            if a.keep:
                mpremote(ports[b], "reset", resume=False)
            else:
                print(f"Copying to the {NAME[b]}...")
                install(ports[b], b, limit)
        t = Test({b: Port(p) for b, p in ports.items()}, min(a.splats, limit), a.minutes, a.rate,
                 not a.no_restarts, not a.no_wire)
        try:
            t.run()
        except KeyboardInterrupt:
            t.part("Whole run", False, "stopped with Ctrl-C")
        for p in t.ports.values():
            p.close()
        d = t.save(os.path.join(HERE, "runs"),
                   [f"{NAME[b]}: {found[b][1]}, {found[b][0]}" for b in ports]
                   + [f"{a.minutes:g} minutes, {a.rate} ESP-NOW messages a second"])
        bad = [x[0] for x in t.parts if not x[1]]
        print("\n" + ("FAILED: " + ", ".join(bad) if bad else "All parts passed.") + f"\nResults: {d}")
        print("The program stays on both boards. To take it off, run this again with --remove.")
        return 1 if bad else 0
    except BenchError as e:
        print(f"\n{e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
