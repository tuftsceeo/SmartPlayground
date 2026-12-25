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
  W t [spot missed refused longest]...
                        each second of a light show: colors that never went out and
                        writes the stack refused, both since the show began; longest
                        time between two colors, ms
Commands besides those of c6_four.py: "want 5" let Splats in until there are 5.
"mark 4" spot 4 white, the others dark. "show 200" all Splats the same color, a new one
every 200 ms. "show 0" back to normal.
"""

import time

import bar_config as cfg
import splat_link
from ble_splat import SET_LEDS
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
        self.colors = [[0, 0, 0, None, 0] for _ in range(n)]  # asked, sent, refused, last, longest
        for spot, link in enumerate(self.links):
            self._wrap(spot, link)

    def _wrap(self, spot, link):
        connect, send, write = link.connect_direct, link._send_now, link._write_command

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
            c = self.colors[spot]
            if not ok:
                c[2] += 1
            elif (data[0], data[1]) == SET_LEDS:
                c[1] += 1
                if c[3] is not None:
                    c[4] = max(c[4], time.ticks_diff(now, c[3]))
                c[3] = now
            return ok

        def write_command(data):
            if link.ready and (data[0], data[1]) == SET_LEDS:
                self.colors[spot][0] += 1
            return write(data)

        link.connect_direct, link._send_now = connect_direct, send_now
        link._write_command = write_command

    def _note_change(self, spot, link):
        if self._was_ready[spot] and not link.ready:
            self.colors[spot] = [0, 0, 0, None, 0]   # what waited for it is not a missed color
        super()._note_change(spot, link)

    def missed(self, spot):
        """Colors asked for that neither went out nor still wait."""
        c = self.colors[spot]
        return c[0] - c[1] - sum([1 for d, t in self.links[spot]._queue if (d[0], d[1]) == SET_LEDS])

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
        self.show = 0                # ms between two colors of the light show, or 0
        self.shown = 0
        super().__init__(usb)

    def command(self, line):
        super().command(line)
        if line.startswith("want "):
            self.want = int(line[5:])
        elif line.startswith("mark "):
            for spot, s in enumerate(self.bar.splats):
                s.color("turnwhite" if spot == int(line[5:]) else "turnoff")
            self.show = -1           # no other colors until the show
        elif line.startswith("show "):
            self.show, self.shown = int(line[5:]), time.ticks_ms()
            for spot, link in enumerate(self.bar.links):
                link.drop_waiting()
                self.bar.colors[spot] = [0, 0, 0, None, 0]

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
        now = time.ticks_ms()
        if self.show > 0 and time.ticks_diff(now, self.shown) >= self.show:
            self.shown = now
            self.turn += 1
            for s in bar.splats:
                s.color(COLORS[self.turn % 4])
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
        if self.show > 0:
            out = f"W {now}"
            for spot, link in enumerate(bar.links):
                c = bar.colors[spot]
                if link.ready:
                    # A color that is overdue counts already.
                    still = time.ticks_diff(now, c[3]) if c[3] is not None else 0
                    out += f" {spot} {bar.missed(spot)} {c[2]} {max(c[4], still)}"
                    c[4] = 0
            self.usb.write(out)
        if self.show:
            return
        self.turn += 1
        for spot, s in enumerate(bar.splats):
            if s.connected and not bar.links[spot].splat_pressed:
                s.color(COLORS[(spot + self.turn) % 4])

    def light(self, spot, color):
        if not self.show:                # a press does not disturb the show
            super().light(spot, color)


def run(limit, interval_ms):
    cfg.SPLAT_LIMIT = limit
    if interval_ms:
        splat_link.CONN_INTERVAL_US = (interval_ms * 1000, interval_ms * 1000)
    LimitTester().run()
