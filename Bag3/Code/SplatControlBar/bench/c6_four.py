"""
c6_four.py -- Splat Bar bench, the C6 side of four_splats.py
============================================================
Runs lib/bar_splats.py as it is and reports over USB. Plays no sound. Each spot has
its own color; a pressed Splat is white. Lines sent, t = ms:
  I {..}                    ready
  A t spot down             the Splat announced a change (noted before the driver)
  P t spot down wait        the game got it, `wait` ms after the announcement;
                            -1 = never announced, found by asking
  H t spot                  first advert of a missing Splat
  L t spot new|back|lost
  G t connected search loop_ms [spot n longest mean]...   each second: search 0 none,
                            1 light, 2 full; time between a Splat's answers
  M t connected python idf idf_block      free bytes, after each change
Commands: "." still here, "let 0 2" let go of spots and leave them, "fresh" report the
next advert again, "take" let them come back, "quit".
"""

import gc
import json
import sys
import time

import bar_config as cfg
from bar_splats import BarSplats

COLORS = ("turnred", "turngreen", "turnpurple", "turnyellow")
LAPTOP_GONE_MS = 20000


class Watched(BarSplats):
    """BarSplats, plus notes of what the radio delivers."""

    def __init__(self):
        n = cfg.SPLAT_LIMIT
        self.told = []                   # (ms, spot, down)
        self.answers = [[None, 0, 0, 0] for _ in range(n)]    # last, count, longest, sum
        self.advert = [None] * n         # ms of the last advert
        self.held = ()                   # spots to leave alone
        super().__init__(n)

    def _irq(self, event, data):
        now = time.ticks_ms()
        if event == 5:
            addr = bytes(data[1])
            for spot, link in enumerate(self.links):
                if link.addr == addr:
                    self.advert[spot] = now
                    if spot in self.held:
                        return
        elif event == 18:
            for spot, link in enumerate(self.links):
                if link._conn_handle == data[0]:
                    d = data[2]
                    for i in range(0, len(d) - 2, 3):
                        if d[i] == 3 and len(self.told) < 32:
                            self.told.append((now, spot, 1 if d[i + 2] & 15 else 0))
                        elif d[i] == 5:
                            a = self.answers[spot]
                            if a[0] is not None:
                                gap = time.ticks_diff(now, a[0])
                                a[1] += 1
                                a[2] = max(a[2], gap)
                                a[3] += gap
                            a[0] = now
        super()._irq(event, data)


class Usb:
    """Lines to and from the laptop."""

    def __init__(self):
        import select
        self.poll = select.poll()
        self.poll.register(sys.stdin, select.POLLIN)
        self.line = ""

    def read(self):
        while self.poll.poll(0):
            ch = sys.stdin.read(1)
            if ch in ("\n", "\r"):
                line, self.line = self.line, ""
                return line
            if ch and ch >= " " and len(self.line) < 80:
                self.line += ch
        return None

    def write(self, s):
        print(s)


class Tester:
    Bar = Watched

    def __init__(self, usb=None):
        self.usb = usb or Usb()
        self.bar = self.Bar()
        now = time.ticks_ms()
        self.heard = self.second = self.last = now
        self.slowest = 0
        self.waiting = []                # announcements the game has not got yet
        self.seen = set()                # missing spots whose advert was reported
        self.done = False
        self.usb.write("I " + json.dumps({"limit": cfg.SPLAT_LIMIT, "light": cfg.SEARCH_LIGHT}))
        self.memory(now)

    def memory(self, now):
        gc.collect()
        free = largest = -1
        try:
            import esp32
            heaps = esp32.idf_heap_info(esp32.HEAP_DATA)
            free = sum([h[1] for h in heaps])
            largest = max([h[2] for h in heaps])
        except (ImportError, AttributeError):
            pass
        self.usb.write(f"M {now} {self.connected()} {gc.mem_free() if hasattr(gc, 'mem_free') else -1}"
                       f" {free} {largest}")

    def connected(self):
        return sum([1 for k in self.bar.links if k.ready])

    def command(self, line):
        a = line.split()
        self.heard = time.ticks_ms()
        if not a or a[0] == ".":
            return
        if a[0] == "let":
            self.bar.held = tuple([int(x) for x in a[1:]])
            for spot in self.bar.held:
                self.bar.links[spot].close()
        elif a[0] == "take":
            self.bar.held = ()
            self.listen_anew()
        elif a[0] == "fresh":
            self.listen_anew()
        elif a[0] == "quit":
            self.done = True

    def listen_anew(self):
        self.seen = set()
        self.bar.advert = [None] * len(self.bar.links)

    def step(self):
        bar = self.bar
        now = time.ticks_ms()
        self.slowest = max(self.slowest, time.ticks_diff(now, self.last))
        self.last = now
        line = self.usb.read()
        if line is not None:
            self.command(line)
        bar.service()
        while bar.told:
            t, spot, down = bar.told.pop(0)
            self.waiting.append((t, spot, down))
            self.usb.write(f"A {t} {spot} {down}")
        while True:
            ev = bar.next_press()
            if ev is None:
                break
            self.pressed(now, ev[0], 1 if ev[1] else 0)
        while bar.changes:
            spot, what = bar.changes.pop(0)
            if what != "lost":
                bar.splats[spot].color(COLORS[spot % 4])
                self.seen.discard(spot)
            bar.answers[spot][0] = None
            self.waiting = [w for w in self.waiting if w[1] != spot]
            self.usb.write(f"L {now} {spot} {what}")
            self.memory(now)
            self.last = time.ticks_ms()      # the memory check is not the bar's own work
        for spot in bar.missing:
            t = bar.advert[spot]
            if t is not None and time.ticks_diff(now, t) < 500 and spot not in self.seen:
                self.seen.add(spot)
                self.usb.write(f"H {t} {spot}")
        if time.ticks_diff(now, self.second) >= 1000:
            self.each_second(now)
        if time.ticks_diff(now, self.heard) > LAPTOP_GONE_MS:
            self.done = True

    def pressed(self, now, spot, down):
        wait = -1
        for w in self.waiting:
            if w[1] == spot and w[2] == down:
                wait = time.ticks_diff(now, w[0])
                # This one, and older ones of the same Splat, are dealt with.
                at = self.waiting.index(w)
                self.waiting = [x for i, x in enumerate(self.waiting) if i > at or x[1] != spot]
                break
        self.usb.write(f"P {now} {spot} {down} {wait}")
        self.light(spot, "turnwhite" if down else COLORS[spot % 4])

    def light(self, spot, color):
        self.bar.splats[spot].color(color)

    def each_second(self, now):
        self.second = now
        s = self.bar._scan
        out = f"G {now} {self.connected()} {0 if not s else 1 if s == cfg.SEARCH_LIGHT else 2} {self.slowest}"
        for spot, a in enumerate(self.bar.answers):
            if a[1]:
                out += f" {spot} {a[1]} {a[2]} {a[3] // a[1]}"
                a[1] = a[2] = a[3] = 0
        self.slowest = 0
        self.usb.write(out)

    def stop(self):
        for s in self.bar.splats:
            if s.connected:
                s.color("turnoff")
                s.flush(300)
        self.bar.close_all()
        self.usb.write("Q")

    def run(self):
        try:
            while not self.done:
                self.step()
                time.sleep_ms(1)
        finally:
            self.stop()
