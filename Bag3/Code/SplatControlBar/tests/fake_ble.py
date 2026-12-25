"""
fake_ble.py -- Splats and the radio, as the stock firmware's Bluetooth behaves
==============================================================================
Import after fakes. Rules taken from MicroPython v1.28.0
(extmod/nimble/modbluetooth_nimble.c) and NimBLE's ble_gap.c:
no search while a connect is pending, one connect at a time, a failed connect is
reported with an all-zero address, 4 connections at most, a lost Splat is noticed
after 2.56 s, an error in the callback removes the callback for good. The Splats' own times (adverts, answers, sleep) are GUESSES or
bench values, marked so. It cannot show how a busy radio slows real links.
"""

import errno
import sys
from fakes import Random, clock

ADVERT_MS = 100          # GUESS
ANSWER_MS = 130          # bench: 120-145
LINK_LOST_MS = 2560      # NimBLE's default supervision timeout
SLEEP_MS = 120_000       # about 2 min without a connection (known issue 2026-12-04)
RECV, WRITE = 16, 13


class UUID:
    def __init__(self, v):
        self.v = v

    def __eq__(self, o):
        return isinstance(o, UUID) and o.v == self.v


class Splat:
    def __init__(self, n, awake=True):
        self.addr = bytes([0xAB, 0x42, 0, 0, 0, n])
        self.awake = awake
        self.here = True         # switched on and in range
        self.refuses = False     # advertises, but no connect ever completes
        self.conn = None
        self.listening = False
        self.down = False
        self.quiet_since = clock.ticks_ms()
        self.advert_at = clock.ticks_ms() + n * 7
        self.color = None
        self.skip = 0            # announcements (03) to leave out
        self.sleeps = True
        self.sounding = False
        self.lost_at = None

    def tap(self):
        self.awake = True
        self.quiet_since = clock.ticks_ms()


class BLE:
    one = None

    def __new__(cls):
        if BLE.one is None:
            BLE.one = object.__new__(cls)
            BLE.one.setup()
        return BLE.one

    def __init__(self):
        pass

    def setup(self):
        self.on = False
        self.handler = None
        self.splats = []
        self.scan = None         # (interval us, window us, end ms)
        self.scans = []          # (start ms, interval, window)
        self.pending = None      # (addr, end ms, first possible ms)
        self.connects = 0        # connects asked for
        self.connect_to = []
        self.limit = 4
        self.deaf = 0            # refuse this many subscribe requests
        self.clings = 0          # refuse this many disconnects
        self.late = False        # finish the next connect as it is cancelled
        self.handle = 1
        self.queue = []          # (due ms, number, event, data)
        self.n = 0
        self.rnd = Random(5)
        self.writes = []

    def later(self, ms, event, data):
        self.n += 1
        self.queue.append((clock.ticks_ms() + ms, self.n, event, data))

    def of(self, conn):
        for s in self.splats:
            if s.conn is not None and s.conn == conn:
                return s

    # ── what the driver calls ──
    def active(self, v=None):
        if v is not None:
            self.on = bool(v)
        return self.on

    def irq(self, handler):
        self.handler = handler

    def tell(self, event, data):
        if not self.handler:
            return
        try:
            self.handler(event, data)
        except Exception as e:
            print(f"fake: the Bluetooth callback is gone: {e!r}")
            self.handler = None

    def gap_scan(self, ms, interval=1280000, window=11250):
        if ms is None:
            if self.scan:
                self.scan = None
                self.tell(6, ())
            return
        if self.pending:
            raise OSError(16)
        if self.scan:
            raise OSError(114)
        self.scan = (interval, window, clock.ticks_ms() + ms if ms else 1 << 60)
        self.scans.append((clock.ticks_ms(), interval, window))

    def gap_connect(self, kind, addr=None, ms=2000, *interval):
        if kind is None:
            if not self.pending:
                raise OSError(114)
            a, self.pending = self.pending[0], None
            s = self.at(a)
            if self.late and s:
                self.late = False
                self.join(s)
            else:
                self.later(2, 8, (65535, 255, bytes(6)))
            return
        if self.pending:
            raise OSError(114)
        self.gap_scan(None)
        if sum(1 for s in self.splats if s.conn is not None) >= self.limit:
            raise OSError(12)
        self.connects += 1
        self.connect_to.append(bytes(addr))
        self.pending = (bytes(addr), clock.ticks_ms() + ms)

    def at(self, addr):
        for s in self.splats:
            if s.addr == addr:
                return s

    def join(self, s):
        s.conn = self.handle
        s.listening = False
        self.handle += 1
        self.later(1, 7, (s.conn, 0, memoryview(s.addr)))

    def gap_disconnect(self, conn):
        s = self.of(conn)
        if not s:
            raise OSError(errno.ENOTCONN)
        if self.clings:
            self.clings -= 1
            raise OSError(12)
        self.part(s, 5)

    def part(self, s, ms):
        s.lost_at = None
        conn, s.conn = s.conn, None
        s.quiet_since = clock.ticks_ms()
        self.later(ms, 8, (conn, 0, memoryview(s.addr)))

    def gattc_discover_services(self, conn):
        self.later(60, 9, (conn, 10, 20, UUID(0xFFF0)))
        self.later(80, 10, (conn, 0))

    def gattc_discover_characteristics(self, conn, a, b):
        self.later(60, 11, (conn, 12, WRITE, 12, UUID(0xFFF3)))
        self.later(60, 11, (conn, 15, RECV, 16, UUID(0xFFF4)))
        self.later(80, 12, (conn, 0))

    def gattc_write(self, conn, handle, data, mode=0):
        s = self.of(conn)
        if not s:
            raise OSError(errno.ENOTCONN)
        d = bytes(data)
        if handle == RECV + 1:
            if self.deaf:
                self.deaf -= 1
                raise OSError(12)
            s.listening = True
            return
        assert not (d[0] in (2, 4) and d[1] == 0), "a mute command was sent"
        if d[:2] == b"\x05\x00":
            if s.listening and s.here:
                self.later(ANSWER_MS, 18, (conn, RECV, bytes([5, 0, 15 if s.down else 0])))
        elif d[:2] == b"\x01\x50":
            s.color = tuple(d[-3:])
        elif d[1] == 0x40 and s.here:
            s.sounding = d[0] == 0
        self.writes.append(d[:2])
        del self.writes[:-50]

    # ── what a child does ──
    def press(self, s, down):
        s.tap()
        s.down = down
        if s.conn is not None and s.here and s.listening:
            if s.skip:
                s.skip -= 1
            else:
                self.later(3 + self.rnd.below(12), 18, (s.conn, RECV, bytes([3, 0, 15 if down else 0])))

    def leave(self, s):
        """Switched off or out of range: noticed later."""
        s.here = False
        s.down = False
        if s.conn is not None:
            s.lost_at = clock.ticks_ms() + LINK_LOST_MS      # writes are taken until then

    def come_back(self, s):
        s.here = True
        s.tap()

    # ── time ──
    def run(self):
        now = clock.ticks_ms()
        for s in self.splats:
            if s.lost_at is not None and now >= s.lost_at:
                s.lost_at = None
                if s.conn is not None:
                    self.part(s, 1)
            if s.sleeps and s.conn is None and s.awake and now - s.quiet_since > SLEEP_MS:
                s.awake = False
            if now >= s.advert_at:
                s.advert_at = now + ADVERT_MS + self.rnd.below(10)
                if s.here and s.awake and s.conn is None:
                    self.advert(s)
        if self.scan and now >= self.scan[2]:
            self.scan = None
            self.tell(6, ())
        if self.pending and now >= self.pending[1]:
            self.pending = None
            self.later(1, 8, (65535, 255, bytes(6)))
        due = [e for e in self.queue if e[0] <= now]
        if due:
            due.sort(key=lambda e: (e[0], e[1]))
            self.queue = [e for e in self.queue if e[0] > now]
            for t, n, event, data in due:
                # Nothing more comes from a connection that is gone.
                if event == 18 and not (self.of(data[0]) and self.of(data[0]).here):
                    continue
                self.tell(event, data)

    def advert(self, s):
        if self.pending:
            if self.pending[0] == s.addr and not s.refuses:
                self.pending = None
                self.join(s)
        elif self.scan and self.rnd.below(self.scan[0]) < self.scan[1]:
            self.tell(5, (0, memoryview(s.addr), 0, -50, memoryview(b"\x02\x01\x06\x06\x09Splat")))


class Module:
    UUID = UUID
    BLE = BLE


sys.modules["ubluetooth"] = Module()
