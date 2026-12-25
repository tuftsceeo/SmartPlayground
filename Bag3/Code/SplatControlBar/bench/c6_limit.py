"""
c6_limit.py -- Splat Bar bench, the C6 side of link_limit.py
============================================================
How many Splats can one C6 hold? Runs lib/bar_splats.py as it is, lets one more Splat in
each time the laptop says so, and gives the links work: a color change each second.
Lines besides those of c6_four.py, t = ms:
  C t spot pretend      a connect starts (1 = pretend Splat)
  E t spot error        the Bluetooth stack refused it
  X t spot missed       press messages that never arrived (pretend Splats count them)
  R t connected n median longest retried failed
                        each second: the pretend Splats' time from question to answer,
                        and commands the stack refused so far
Commands besides those of c6_four.py: "want 5" let Splats in until there are 5.
"""

import time

import bar_config as cfg
import splat_link
from c6_four import COLORS, Tester, Watched


class Counted(Watched):
    def __init__(self):
        super().__init__()
        n = len(self.links)
        self.lines = []              # for the laptop
        self.fakes = set()           # addresses of pretend Splats
        self.asked = [None] * n
        self.trips = []              # question to answer, ms
        self.count = [None] * n      # the last counter in a press message
        for spot, link in enumerate(self.links):
            self._wrap(spot, link)

    def _wrap(self, spot, link):
        connect, send = link.connect_direct, link._send_now

        def connect_direct(*a):
            now = time.ticks_ms()
            fake = link.addr in self.fakes
            self.count[spot] = self.asked[spot] = None
            self.lines.append(f"C {now} {spot} {1 if fake else 0}")
            try:
                if fake:
                    # A board may refuse a second connection from the same address.
                    self._ble.config(addr_mode=1)
                connect(*a)
            except OSError as e:
                self.lines.append(f"E {now} {spot} {e.args[0] if e.args else e}")
                raise

        def send_now(data):
            now = time.ticks_ms()
            ok = send(data)
            if ok and data[0] == 5 and self.asked[spot] is None:
                self.asked[spot] = now
            return ok

        link.connect_direct, link._send_now = connect_direct, send_now

    def _irq(self, event, data):
        if event == 5:
            if b"PRET" in bytes(data[4]):
                self.fakes.add(bytes(data[1]))
        elif event == 18:
            for spot, link in enumerate(self.links):
                if link._conn_handle == data[0] and link.addr in self.fakes:
                    self._heard_from(spot, bytes(data[2]))
        super()._irq(event, data)

    def _heard_from(self, spot, d):
        if d[0] == 5:
            t = self.asked[spot]
            if t is not None and len(self.trips) < 200:
                self.trips.append(time.ticks_diff(time.ticks_ms(), t))
            self.asked[spot] = None
        elif d[0] == 3:
            last, self.count[spot] = self.count[spot], d[1]
            if last is not None and (d[1] - last - 1) & 255:
                self.lines.append(f"X {time.ticks_ms()} {spot} {(d[1] - last - 1) & 255}")


class LimitTester(Tester):
    Bar = Counted

    def __init__(self, usb=None):
        self.want = 0
        self.turn = 0
        super().__init__(usb)

    def command(self, line):
        super().command(line)
        if line.startswith("want "):
            self.want = int(line[5:])

    def step(self):
        bar = self.bar
        bar.pairing = sum([1 for k in bar.links if k.addr]) < self.want
        for spot, link in enumerate(bar.links):
            # A pretend Splat never returns with its old address, so its spot is freed.
            if (link.addr in bar.fakes and not link.connected and bar._worked[spot]
                    and link.state == splat_link.ST_IDLE):
                bar.fakes.discard(link.addr)
                link.addr = link.mac_address = None
                bar._worked[spot] = False
        super().step()
        while bar.lines:
            self.usb.write(bar.lines.pop(0))

    def each_second(self, now):
        super().each_second(now)
        bar = self.bar
        t, bar.trips = sorted(bar.trips), []
        retried = sum([k.stats["retried"] for k in bar.links])
        failed = sum([k.stats["failed"] for k in bar.links])
        self.usb.write(f"R {now} {self.connected()} {len(t)} {t[len(t) // 2] if t else -1}"
                       f" {t[-1] if t else -1} {retried} {failed}")
        self.turn += 1
        for spot, s in enumerate(bar.splats):
            if s.connected and not bar.links[spot].splat_pressed:
                s.color(COLORS[(spot + self.turn) % 4])


def run(limit, interval_ms):
    cfg.SPLAT_LIMIT = limit
    if interval_ms:
        splat_link.CONN_INTERVAL_US = (interval_ms * 1000, interval_ms * 1000)
    LimitTester().run()
