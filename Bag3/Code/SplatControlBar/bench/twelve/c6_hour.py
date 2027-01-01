"""
c6_hour.py -- the bar's side of the 12 Splat Test
=================================================
Runs lib/bar_splats.py as it is, with the work of ../c6_limit.py: a new color on every
Splat each second. Unlike that one it treats a stand-in as a real Splat: its spot stays
its own when it drops. Runs on when the laptop goes quiet.
Lines besides those of ../c6_four.py, t = ms:
  B t spot addr number starts      who has this spot; number 0 = real Splat. Before each new/back
  D t spot | s:ms s:ms ...         a loss: how long ago each spot was last heard
  T t spot number starts seconds lost colors cause faults      a stand-in's own state
  X t spot n                       press messages that never arrived (stand-ins count them)
  S t number dBm                   how strong its advert was; 0 = real Splat. Before each new/back
  R t connected retried failed errors     each second: commands the stack refused or gave up
  K line                           a kept line, after "again"
Commands besides those of ../c6_four.py: "only 1 2 0" let in stand-ins 1 and 2 and real
Splats (0), nobody else. "again" repeat all B, D and L lines so far.
"""

import struct
import time

import bar_config as cfg
import c6_four
from c6_four import COLORS, Tester, Watched

ASK_STATE = b"\x7e\x01"
STATE = "<BBHHHHBB"
ASK_MS = 20_000          # each stand-in's state this often
KEEP_MAX = 400
KEPT = "/barbench/kept.txt"
QUIET_MS = 15_000        # kept lines go to flash this long after the last one


def who(adv):
    """(number, starts) of a stand-in's advert, or None."""
    i = bytes(adv).find(b"\xff\xff\xffSI")
    if i < 0 or len(adv) < i + 8:
        return None
    return struct.unpack("<BH", bytes(adv)[i + 5:i + 8])


class Known(Watched):
    def __init__(self):
        self.ids = {}                        # address -> (number, starts)
        self.only = ()
        self.signal = {}                     # address -> dBm of its last advert
        self.lines = []
        n = cfg.SPLAT_LIMIT
        self.heard_at = [None] * n
        self.count = [None] * n
        super().__init__()

    def _irq(self, event, data):
        if event == 5:
            me = who(data[4])
            if len(self.signal) < 60 or bytes(data[1]) in self.signal:
                self.signal[bytes(data[1])] = data[3]
            if me:
                self.ids[bytes(data[1])] = me
            elif bytes(data[1]) in self.ids:
                me = self.ids[bytes(data[1])]
            if (me[0] if me else 0) not in self.only:
                return
        elif event == 18:
            for spot, link in enumerate(self.links):
                if link._conn_handle == data[0]:
                    now = time.ticks_ms()
                    self.heard_at[spot] = now
                    d = bytes(data[2])
                    if d[0] == 0x7E and len(d) == struct.calcsize(STATE):
                        s = struct.unpack(STATE, d)
                        self.ids[link.addr] = (s[1], s[2])
                        self.lines.append(f"T {now} {spot} " + " ".join([str(x) for x in s[1:]]))
                    elif d[0] == 3 and link.addr in self.ids:
                        last, self.count[spot] = self.count[spot], d[1]
                        if last is not None and (d[1] - last - 1) & 255:
                            self.lines.append(f"X {now} {spot} {(d[1] - last - 1) & 255}")
        super()._irq(event, data)


class Told:
    """The USB lines; the tester sees each loss and return before it goes out."""

    def __init__(self, usb, change):
        self.usb, self.change = usb, change
        self.read = usb.read

    def write(self, line):
        if line.startswith("L "):
            a = line.split()
            self.change(int(a[1]), int(a[2]), a[3], line)
        else:
            self.usb.write(line)


class HourTester(Tester):
    Bar = Known

    def __init__(self, usb=None):
        c6_four.LAPTOP_GONE_MS = 1 << 28     # never: the hour does not need the laptop
        self.turn = 0
        self.kept = []
        self.saved = 0
        self.kept_at = time.ticks_ms()
        n = cfg.SPLAT_LIMIT
        self.was_up = [False] * n
        self.ask_at = [0] * n
        super().__init__(Told(usb or c6_four.Usb(), self._change))

    def _keep(self, line):
        self.usb.usb.write(line)
        if len(self.kept) < KEEP_MAX:
            self.kept.append(line)
        self.kept_at = time.ticks_ms()

    def _change(self, now, spot, what, line):
        bar = self.bar
        if what == "lost":
            out = f"D {now} {spot} |"
            for s, t in enumerate(bar.heard_at):
                if t is not None and self.was_up[s]:
                    out += f" {s}:{time.ticks_diff(now, t)}"
            self._keep(out)
            self.was_up[spot] = False
        else:
            addr = bar.links[spot].addr
            number, starts = bar.ids.get(addr, (0, 0))
            self._keep(f"B {now} {spot} {''.join(['%02X' % b for b in addr])} {number} {starts}")
            self.usb.usb.write(f"S {now} {number} {bar.signal.get(addr, 0)}")
            bar.heard_at[spot] = now
            self.was_up[spot] = True
            self.ask_at[spot] = time.ticks_add(now, 1000)
        bar.count[spot] = None
        self._keep(line)

    def command(self, line):
        super().command(line)
        if line.startswith("only "):
            self.bar.only = tuple([int(x) for x in line.split()[1:]])
        elif line == "again":
            for k in self.kept:
                self.usb.write("K " + k)

    def step(self):
        super().step()
        bar, now = self.bar, time.ticks_ms()
        for spot, link in enumerate(bar.links):
            if (link.ready and link.addr in bar.ids
                    and time.ticks_diff(now, self.ask_at[spot]) >= 0):
                self.ask_at[spot] = time.ticks_add(now, ASK_MS)
                link._write_command(ASK_STATE)
        while bar.lines:
            self.usb.write(bar.lines.pop(0))
        if (len(self.kept) > self.saved
                and time.ticks_diff(now, self.kept_at) > QUIET_MS):
            new, self.saved = self.kept[self.saved:], len(self.kept)
            try:
                with open(KEPT, "a") as f:
                    f.write("\n".join(new) + "\n")
            except OSError as e:
                self.usb.write(f"  kept lines not saved: {e}")
            self.last = time.ticks_ms()      # the write is not the bar's own work

    def each_second(self, now):
        super().each_second(now)
        bar = self.bar
        self.usb.write(f"R {now} {self.connected()} {sum([k.stats['retried'] for k in bar.links])}"
                       f" {sum([k.stats['failed'] for k in bar.links])} {bar.errors}")
        self.turn += 1
        for spot, s in enumerate(bar.splats):
            if s.connected and not bar.links[spot].splat_pressed:
                s.color(COLORS[(spot + self.turn) % 4])


def run():
    cfg.SPLAT_LIMIT = 12
    HourTester().run()
