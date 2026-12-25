"""
ab_tester.py -- Bag3 experiment: super splat companion bench, old driver against new
====================================================================================
Runs on a XIAO ESP32-C6 with MicroPython v1.28.0, connected to 1-4 Splats through
one unmodified copy of our Splat driver. Started by ab_test.py through ab_boot.py.

The driver gets Radio in place of ubluetooth.BLE(), so nothing here depends on
names inside the driver:
- Silent: only LED, readSwitches and keepAlive commands pass. Every other one
  (notes, sounds, volume, mute) is sent as a keepAlive: same slot, no sound.
  Only `real` lets notes and the volume through; soundOff and allTasksOff never pass.
- Made-up taps: button announcements come from a timer. A Splat's own answers to
  readSwitches pass with the made-up state, as it was when the question was sent.
  The real button is ignored.

Line commands in, and the line that ends each one:
  hello                      I {json}
  clock <n>                  K <n> <ticks_us>
  load <folder> <hub> <group> <n>    J {json}    connect up to n Splats, e.g.
                             load old splat_hub.SplatHub splat_api.SplatGroup 4
  show <unit> <colour>       O show
  case <game> <n> <tap_ms> <gap_ms> <taps> <seed> <watch>    X {json}
                             game: pauses, piano or lights; n: Splats in the game;
                             after T <ticks_us> (tap) and R <ticks_us> <colour>
                             (reaction) lines for the Splat <watch>, -1 for none
  sides                      O sides     light the two to press, blue left, yellow right
  real <game> <quiet_s> <first_s> <max_s> <volume>    X {json}    a person presses (press_test.py).
                             After B <ms> <unit> <3, 5 or 6> <0 or 1> (the Splat's own
                             message, before the driver; see PressLog) and G <ms> <unit> (press seen by
                             the game) lines. Ends quiet_s after the last press.
  quit                       Q           disconnects every Splat
"""

import gc
import json
import os
import random
import select
import sys
import time
from array import array

import machine
import ubluetooth

LED, ALL_BLACK = b"\x01\x50", b"\x03\x00"
READ, KEEP = b"\x05\x00", b"\x01\x00"
NOTE_ON, NOTE_OFF = b"\x00\x40", b"\x01\x40"
SILENT = (LED, ALL_BLACK, READ, KEEP)
LOUD = SILENT + (NOTE_ON, NOTE_OFF, b"\x01\x10")      # b"\x01\x10" is the volume
COLOURS = ("turnred", "turngreen", "turnblue")
HOST_QUIET_MS = 120000          # laptop gone: disconnect and stop
CONNECT_MS = 60000
NO_MORE_MS = 15000              # give up on further Splats this long after the last one


class PressLog:
    """The Splats' own button messages, noted in the Bluetooth interrupt before the
    driver sees them: every change of state, separately for 03 messages, 05 answers, and
    answers that two in a row agree on (6), with the time of the first. One answer can be
    old: asked before a release and delivered after it.
    All its memory is taken before a set starts."""

    def __init__(self, conns, size=2000):
        self.unit_of = {c: i for i, c in enumerate(conns)}
        self.size = size
        self.t = array("i", [0] * size)
        self.what = array("B", [0] * size)      # unit * 8 + (0: 03, 2: 05, 4: agreed) + down
        self.was = array("B", [0] * (4 * len(conns)))
        self.since = array("i", [0] * len(conns))       # when the present 05 state was first heard
        self.n = self.lost = self.presses = 0
        self.pressed_at = 0

    def note(self, c, kind, down):
        u = self.unit_of.get(c)
        if u is None:
            return
        now = time.ticks_ms()
        if kind == 3:
            self.add(4 * u, now, down)
        elif self.was[4 * u + 1] == down:
            self.add(4 * u + 2, self.since[u], down)    # a second answer agrees
        else:
            self.since[u] = now
            self.add(4 * u + 1, now, down)

    def add(self, k, t, down):
        if self.was[k] == down:
            return
        self.was[k] = down
        if down and k & 3 != 1:
            self.presses += 1
            self.pressed_at = time.ticks_ms()
        if self.n >= self.size:
            self.lost += 1
            return
        self.t[self.n] = t
        self.what[self.n] = 2 * k + down
        self.n += 1


class Radio:
    """Stands in for ubluetooth.BLE(). See the top of the file."""

    def __init__(self):
        self.ble = ubluetooth.BLE()
        self.handler = None
        self.conns = []         # connections up, in order
        self.rx = {}            # connection -> handle its notifications come from
        self.down = {}          # connection -> made-up button state
        self.tx = {}            # connection -> handle commands go to
        self.asked = {}         # connection -> button state at each unanswered readSwitches
        self.addr = {}          # connection -> address, to keep left and right the same Splats
        self.passes = SILENT    # the commands let through
        self.real = None        # a PressLog while a person presses
        self.drops = 0          # links lost since load(): any one spoils the cases after it
        self.clear()

    def clear(self):
        self.count = {}         # command -> times accepted by the stack
        self.refused = 0
        self.recovered = 0      # refused, then accepted on another try
        self.pending = {}
        self.last = {}
        self.closest = None     # shortest ms between two commands to one Splat
        self.answers = 0

    def __call__(self):         # ubluetooth.BLE()
        return self

    def __getattr__(self, name):
        return getattr(self.ble, name)

    def irq(self, handler):
        self.handler = handler
        self.ble.irq(self._irq)

    def _irq(self, event, data):
        if event == 7:
            self.conns.append(data[0])
            self.addr[data[0]] = bytes(data[2])
            self.down[data[0]] = 0
            self.asked[data[0]] = []
        elif event == 8:
            if data[0] in self.conns:
                self.conns.remove(data[0])
                self.rx.pop(data[0], None)
                self.drops += 1
        elif event == 18:
            c, raw = data[0], bytes(data[2])
            if c not in self.asked:
                return
            if self.real:           # a person presses: the driver gets the message as it came
                for i in range(0, len(raw) - 2, 3):
                    if raw[i] == 3 or raw[i] == 5:
                        self.real.note(c, raw[i], 1 if raw[i + 2] & 0x0F else 0)
                return self.handler(event, data)
            out = b""
            for i in range(0, len(raw) - 2, 3):
                if raw[i] == 5:
                    self.rx[c] = data[1]
                    self.answers += 1
                    was = self.asked[c].pop(0) if self.asked[c] else self.down[c]
                    out += b"\x05\x00\x0f" if was else b"\x05\x00\x00"
            if not out:
                return          # the real button, or something else
            data = (c, data[1], out)
        return self.handler(event, data)

    def button(self, c, down):
        self.down[c] = down
        if c in self.rx:
            self.handler(18, (c, self.rx[c], b"\x03\x00\x0f" if down else b"\x03\x00\x00"))

    def gattc_write(self, c, handle, data, *mode):
        data = bytes(data)
        head = data[:2]
        if head == READ and c in self.asked:
            if len(self.asked[c]) > 4:      # answers were lost
                self.asked[c] = []
            self.asked[c].append(self.down[c])
        now = time.ticks_ms()
        try:
            self.ble.gattc_write(c, handle, data if head in self.passes else KEEP, *mode)
        except OSError:
            self.refused += 1
            self.pending[c] = data
            if head == READ and self.asked.get(c):
                self.asked[c].pop()
            raise
        if self.pending.get(c) == data:
            self.recovered += 1
            self.pending.pop(c)
        if c in self.last:
            gap = time.ticks_diff(now, self.last[c])
            if self.closest is None or gap < self.closest:
                self.closest = gap
        self.last[c] = now
        if head == READ:
            self.tx[c] = handle
        self.count[head] = self.count.get(head, 0) + 1


class Some:
    """The part of the hub a game group uses: some of its links."""

    def __init__(self, links):
        self.links = links


class Tester:
    def __init__(self):
        self.radio = Radio()
        fake = Some(None)
        fake.BLE, fake.UUID = self.radio, ubluetooth.UUID
        sys.modules["ubluetooth"] = sys.modules["bluetooth"] = fake     # what the driver imports
        self.hub = self.Group = self.game = None
        self.links = []
        self.conn_of = []       # unit -> connection
        self.done = False
        self.heard = time.ticks_ms()

    # ─── The game's view of the driver ────────

    def poll(self):
        """(unit, "press" or "release"), or None."""
        ev = self.game.poll()
        if not ev:
            return None
        if isinstance(ev, str):
            return self.game.last_index, ev
        return ev[1], ev[0]

    def spin(self, ms):
        end = time.ticks_add(time.ticks_ms(), ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            self.poll()
            time.sleep_ms(1)

    # ─── Connecting ───────────────────────────

    def load(self, folder, hub, group, n):
        sys.path.insert(0, "/ssbench/" + folder)

        def find(path):
            mod, name = path.split(".")
            return getattr(__import__(mod), name)
        Hub, self.Group = find(hub), find(group)
        self.hub = Hub(n)
        self.game = self.Group(self.hub)
        start = grew = time.ticks_ms()
        up = 0
        while up < n and time.ticks_diff(time.ticks_ms(), start) < CONNECT_MS:
            self.poll()
            time.sleep_ms(1)
            if len(self.radio.rx) > up:     # its answers arrive, so it is fully set up
                up, grew = len(self.radio.rx), time.ticks_ms()
            if up and time.ticks_diff(time.ticks_ms(), grew) > NO_MORE_MS:
                break
        self.radio.drops = 0
        # Tap each one once to learn which unit it is to the driver.
        pairs = []
        for c in list(self.radio.rx):
            self.radio.button(c, 1)
            t, unit = time.ticks_ms(), None
            while time.ticks_diff(time.ticks_ms(), t) < 1500:
                if time.ticks_diff(time.ticks_ms(), t) > 200 and self.radio.down[c]:
                    self.radio.button(c, 0)
                ev = self.poll()
                if ev and ev[1] == "press" and unit is None:
                    unit = ev[0]
                time.sleep_ms(1)
            if unit is None:
                raise ValueError("the driver did not report a test tap")
            pairs.append((unit, c))
        pairs.sort()
        self.links = [self.hub.links[u] for u, _ in pairs]
        self.conn_of = [c for _, c in pairs]
        self.group(len(pairs))
        print("J " + json.dumps({"up": len(pairs), "free": gc.mem_free() if hasattr(gc, "mem_free") else 0}))

    def group(self, n):
        self.game = self.Group(Some(self.links[:n]))

    # ─── One case ─────────────────────────────

    def case(self, mode, n, tap, gap, taps, seed, watch):
        if self.radio.drops or not 0 < n <= len(self.conn_of):
            raise ValueError("a Splat link dropped")
        self.group(n)
        random.seed(seed)
        plan = []               # (ms after the start, connection, down), in time order
        for c in self.conn_of[:n]:
            t = 1000 + int(random.random() * gap)
            for _ in range(taps):
                plan.append((t, c, 1))
                plan.append((t + tap, c, 0))
                t += tap + int(gap * (0.5 + random.random()))
        plan.sort()
        eye = self.conn_of[watch] if 0 <= watch < n else None
        unit = [self.game.unit(i) for i in range(n)]
        seen, turn = [0] * n, [0] * n
        asked = {"note": 0, "colour": 0}
        tapped, reacted = [], []
        pos = [0]
        self.spin(1000)
        gc.collect()
        self.radio.clear()
        timer = machine.Timer(0)
        t0 = time.ticks_ms()

        def edge(_):
            while pos[0] < len(plan):
                at, c, down = plan[pos[0]]
                left = at - time.ticks_diff(time.ticks_ms(), t0)
                if left > 0:
                    timer.init(mode=machine.Timer.ONE_SHOT, period=left, callback=edge)
                    return
                pos[0] += 1
                if down and c == eye:
                    tapped.append(time.ticks_us())
                self.radio.button(c, down)

        longest, last = 0, None
        try:
            edge(None)
            while not self.radio.drops:
                t = time.ticks_ms()
                ev = self.poll()
                if ev:
                    i, what = ev
                    u = unit[i]
                    if what == "press":
                        seen[i] += 1
                        asked["note"] += 1
                        asked["colour"] += 1
                        if mode == "pauses":        # Splat Piano before 2026-12-23
                            u.off()
                            time.sleep_ms(150)
                            u.note("note_c", hold=True)
                            time.sleep_ms(30)
                            u.color("turnred")
                        elif mode == "piano":       # Splat Piano now
                            u.note("note_c", hold=True)
                            u.color("turnred")
                        else:
                            colour = COLOURS[turn[i] % len(COLOURS)]
                            turn[i] += 1
                            if i == watch:
                                reacted.append((time.ticks_us(), colour))
                            u.note("note_c", hold=True)
                            u.color(colour)
                    elif mode == "piano":
                        u.note_off()
                        asked["colour"] += 1
                        u.color("turnoff", "outer")
                    elif mode == "lights":
                        u.note_off()
                time.sleep_ms(20)                   # Splat Piano's loop time
                longest = max(longest, time.ticks_diff(time.ticks_ms(), t))
                if pos[0] >= len(plan):
                    if last is None:
                        last = time.ticks_ms()
                    elif time.ticks_diff(time.ticks_ms(), last) > 2000:
                        break
        finally:
            timer.deinit()
        r = self.radio
        out = {"mode": mode, "splats": n, "sent": taps, "seen": seen, "longest_loop_ms": longest,
               "asked": asked, "notes": r.count.get(NOTE_ON, 0), "note_offs": r.count.get(NOTE_OFF, 0),
               "colours": r.count.get(LED, 0), "commands": sum(r.count.values()), "refused": r.refused,
               "recovered": r.recovered, "closest_ms": r.closest, "answers": r.answers, "drops": r.drops}
        for u in unit:
            u.note_off()
            u.color("turnoff")
        self.spin(500)
        for t in tapped:
            print("T %d" % t)
        for t, colour in reacted:
            print("R %d %s" % (t, colour))
        print("X " + json.dumps(out))

    # ─── A person presses ─────────────────────

    def react(self, mode, what, u, note, colour):
        """The same commands as Splat Piano in case(), but each side keeps its own colour."""
        if what == "press":
            if mode == "pauses":
                u.off()
                time.sleep_ms(150)
                u.note(note, hold=True)
                time.sleep_ms(30)
            else:
                u.note(note, hold=True)
            u.color(colour)
        elif mode == "piano":
            u.note_off()
            u.color("turnoff", "outer")

    def sides(self):
        """Light the two to press: blue left, yellow right. By address, so they stay the
        same two Splats with either driver. Returns the units, left first."""
        order = sorted(range(len(self.conn_of)), key=lambda i: self.radio.addr[self.conn_of[i]])
        for i, u in enumerate(order):
            self.game.unit(u).color(("turnblue", "turnyellow")[i] if i < 2 else "turnoff")
        self.spin(300)
        return order

    def real(self, mode, quiet_s, first_s, max_s, volume):
        n = len(self.conn_of)
        if self.radio.drops or n < 2:
            raise ValueError("a Splat link dropped, or fewer than 2 Splats")
        self.group(n)
        unit = [self.game.unit(i) for i in range(n)]
        order = self.sides()
        self.radio.passes = LOUD
        for link in self.links:
            (getattr(link, "set_volume", None) or link.setVolume)(volume)
        self.spin(500)
        notes = ["note_c_high" if i == order[0] else "note_c" for i in range(n)]
        colours = ["turnyellow" if i == order[1] else "turnblue" for i in range(n)]
        game_t, game_u, seen, missed = array("i", [0] * 1000), array("B", [0] * 1000), 0, 0
        log = PressLog(self.conn_of)
        gc.collect()
        self.radio.clear()
        longest, end = 0, "drop"
        t0 = first = time.ticks_ms()
        t0_us = time.ticks_us()
        self.radio.real = log
        try:
            while not self.radio.drops:
                t = time.ticks_ms()
                ev = self.poll()
                if ev:
                    if ev[1] == "press":
                        if seen < len(game_t):
                            game_t[seen], game_u[seen] = time.ticks_ms(), ev[0]
                            seen += 1
                        else:
                            missed += 1
                    self.react(mode, ev[1], unit[ev[0]], notes[ev[0]], colours[ev[0]])
                time.sleep_ms(20)                   # Splat Piano's loop time
                now = time.ticks_ms()
                longest = max(longest, time.ticks_diff(now, t))
                # Only the Splats' own messages count here: the driver may miss a press.
                if not log.presses:
                    first = now
                    if time.ticks_diff(now, t0) > first_s * 1000:
                        end = "nobody pressed"
                        break
                elif time.ticks_diff(now, log.pressed_at) > quiet_s * 1000:
                    end = "quiet"
                    break
                elif time.ticks_diff(now, first) > max_s * 1000:
                    end = "time limit"
                    break
        finally:
            self.radio.real = None
        r = self.radio
        out = {"mode": mode, "splats": n, "left": order[0], "right": order[1], "end": end, "t0_us": t0_us,
               "log_lost": log.lost + missed, "drops": r.drops, "longest_loop_ms": longest,
               "notes": r.count.get(NOTE_ON, 0), "colours": r.count.get(LED, 0),
               "commands": sum(r.count.values()), "refused": r.refused, "recovered": r.recovered,
               "closest_ms": r.closest}
        for u in unit:
            u.note_off()
        self.sides()
        self.spin(500)
        self.radio.passes = SILENT
        for i in range(log.n):
            w = log.what[i]
            print("B %d %d %d %d" % (time.ticks_diff(log.t[i], t0), w >> 3, (3, 5, 6)[(w >> 1) & 3], w & 1))
        for i in range(seen):
            print("G %d %d" % (time.ticks_diff(game_t[i], t0), game_u[i]))
        print("X " + json.dumps(out))

    # ─── Main loop ────────────────────────────

    def handle(self, line):
        a = line.split()
        if not a:
            return
        c = a[0]
        try:
            if c == "hello":
                u = os.uname()
                print("I " + json.dumps({"tool": "ab_tester", "period": time.ticks_add(0, -1) + 1,
                                         "micropython": u.release, "machine": u.machine}))
            elif c == "clock":
                print("K %s %d" % (a[1], time.ticks_us()))
            elif c == "load":
                self.load(a[1], a[2], a[3], int(a[4]))
            elif c == "show":
                self.game.unit(int(a[1])).color(a[2])
                self.spin(200)
                print("O show")
            elif c == "case":
                self.case(a[1], *[int(x) for x in a[2:8]])
            elif c == "sides":
                self.sides()
                print("O sides")
            elif c == "real":
                self.real(a[1], *[int(x) for x in a[2:6]])
            elif c == "quit":
                self.done = True
        except Exception as e:
            print("E %s: %s %s" % (c, type(e).__name__, e))
        self.heard = time.ticks_ms()

    def run(self):
        poll = select.poll()
        poll.register(sys.stdin, select.POLLIN)
        line = ""
        self.handle("hello")
        try:
            while not self.done and time.ticks_diff(time.ticks_ms(), self.heard) < HOST_QUIET_MS:
                while poll.poll(0):
                    ch = sys.stdin.read(1)
                    if ch in ("\n", "\r"):
                        self.handle(line)
                        line = ""
                    elif ch and ch >= " " and len(line) < 200:
                        line += ch
                if self.conn_of:
                    self.poll()
                time.sleep_ms(1)
        finally:
            r = self.radio
            for c in list(r.conns):         # a Splat left connected cannot be found again
                try:
                    r.ble.gattc_write(c, r.tx[c], ALL_BLACK)
                    time.sleep_ms(100)
                except (OSError, KeyError):
                    pass
                try:
                    r.ble.gap_disconnect(c)
                except OSError as e:
                    print("L disconnect failed: %s" % e)
            t = time.ticks_ms()
            while r.conns and time.ticks_diff(time.ticks_ms(), t) < 3000:
                time.sleep_ms(5)
            print("Q")
