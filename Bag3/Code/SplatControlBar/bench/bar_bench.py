"""
bar_bench.py -- Splat Bar bench, the boards' side of two_boards.py
==================================================================
NOT VERIFIED ON HARDWARE. Lies in /lib of both boards; bar_main.py and bar_bluetooth.py
load it if it is there, after the radio is up. The bar's program runs as it is, and this
prints what it does. Lines, t = ms since this board started:
  @I {..}             started: which board, why (machine.reset_cause()), free memory
  @L t 0|1            the serial link is down or up
  @J t spot  @D t spot     a Splat is here, is gone
  @P t spot           a press
  @S {..}             each second: loop, memory, messages
Commands: "rate 4" ESP-NOW messages a second (main), "game 12" start the bench game with 12 Splats (main),
"hang" stop for good: the watchdog has to help, "quiet" (Bluetooth board) no word on the
serial link, but fed: the reset wire has to help.
"""

import gc
import json
import select
import sys
import time

import esp32
import machine

QUIET_MS = 60_000


def _stdin():
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    buf = bytearray()

    def read():
        """A line, or None. Takes everything that waits, so Ctrl-C works."""
        for _ in range(64):
            if not poll.poll(0):
                return None
            b = sys.stdin.buffer.read(1)
            if b in (b"\n", b"\r"):
                line = bytes(buf).decode()
                buf[:] = b""
                return line
            if b and len(buf) < 64:
                buf.extend(b)
        return None
    return read


def memory():
    """Python's free bytes, and ESP-IDF's: free, largest block, least free ever."""
    gc.collect()
    heap = esp32.idf_heap_info(esp32.HEAP_DATA)
    return {"py": gc.mem_free(), "idf": sum([x[1] for x in heap]), "block": max([x[2] for x in heap]),
            "least": sum([x[3] for x in heap])}


class Bench:
    def __init__(self, board, read=None, say=print):
        self.board = board
        self.main = hasattr(board, "far")
        self.read, self.say = read or _stdin(), say
        self._step, board.step = board.step, self.step
        board._tick = None               # this reads USB now
        self.start = self.last = self.second = time.ticks_ms()
        self.up = set()
        self.link_up = False
        self.counts = bytes(0 if self.main else board.n)
        self.rate = 0
        self.next = self.start
        self.n = self.sent = self.refused = 0
        self.loops = self.longest = self.total = 0
        self.skip = True                 # the first pass, and the one after memory()
        if self.main:
            press, board.far._on_press = board.far._on_press, self.press
            self._press = press
        say("@I " + json.dumps(dict(memory(), board="main" if self.main else "bt",
                                    cause=machine.reset_cause())))

    def t(self):
        return time.ticks_diff(time.ticks_ms(), self.start)

    def press(self, spot, down):
        if down:
            self.say(f"@P {self.t()} {spot}")
        self._press(spot, down)

    def step(self):
        now = time.ticks_ms()
        gap = time.ticks_diff(now, self.last)
        self.last = now
        if not self.skip:
            self.loops += 1
            self.total += gap
            self.longest = max(self.longest, gap)
        self.skip = False
        self._step()
        b = self.board
        if b.link.up != self.link_up:
            self.link_up = b.link.up
            self.say(f"@L {self.t()} {1 if self.link_up else 0}")
        up = set(b.far.up) if self.main else {i for i, x in enumerate(b.bar.links) if x.ready}
        if up != self.up:
            for spot in sorted(up - self.up):
                self.say(f"@J {self.t()} {spot}")
            for spot in sorted(self.up - up):
                self.say(f"@D {self.t()} {spot}")
            self.up = up
        if not self.main and bytes(b.counts) != self.counts:
            for spot in range(b.n):
                for _ in range((b.counts[spot] - self.counts[spot]) & 255):
                    self.say(f"@P {self.t()} {spot}")
            self.counts = bytes(b.counts)
        if self.rate and time.ticks_diff(now, self.next) >= 0:
            self.next = time.ticks_add(now, 1000 // self.rate)
            self.n += 1
            # As long as the messages of a bar with many wands.
            if b._send(json.dumps({"type": "bar_bench", "n": self.n, "x": "-" * 130})):
                self.sent += 1
            else:
                self.refused += 1
        if time.ticks_diff(now, self.second) >= 1000:
            self.second = now
            self.say("@S " + json.dumps(dict(
                memory(), t=self.t(), up=len(self.up), longest=self.longest,
                mean=round(self.total / max(1, self.loops), 1), resends=b.link.resends,
                sent=self.sent, refused=self.refused, game=b.running if self.main else None)))
            self.loops = self.longest = self.total = 0
            self.skip = True
        line = self.read()
        if line:
            self.command(line)

    def command(self, line):
        what, _, x = line.strip().partition(" ")
        if what == "rate" and self.main:
            self.rate = int(x)
        elif what == "game" and self.main:
            import game_store
            with open(game_store.path("barbench")) as f:
                lines = f.read().split("\n")
            with open(game_store.path("barbench"), "w") as f:
                f.write("\n".join([f"BAR_SPLATS = {int(x)}" if s.startswith("BAR_SPLATS") else s for s in lines]))
            self.board._start("barbench")
        elif what == "hang":
            self.say("@H")
            while True:
                time.sleep_ms(100)
        elif what == "quiet" and not self.main:
            self.say("@Q")
            end = time.ticks_add(time.ticks_ms(), QUIET_MS)
            while time.ticks_diff(end, time.ticks_ms()) > 0:
                self.board.dog.feed()
                time.sleep_ms(50)
            self.say("@N")               # no reset came
            self.last = time.ticks_ms()
