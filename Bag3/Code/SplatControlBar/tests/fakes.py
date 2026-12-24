"""
fakes.py -- clock, LEDs, I2C bus, knob, card reader and serial wire
===================================================================
Off-device stand-ins for the control bar's hardware. Import this first: it
replaces `time` and `machine` for everything imported after it. Runs on CPython
and on MicroPython's unix port. The Twist follows SparkFun's firmware
(interrupts.ino); the PN532 answers the frames our driver sends. How long the
real chips take is a guess, marked GUESS.
"""

import sys
import time as _real

HERE = __file__.rpartition("/")[0] or "."
sys.path.insert(0, HERE + "/../../SplatCompanions/lib")
sys.path.insert(0, HERE + "/../lib")


class Time:
    """A clock that moves only when told to, in microseconds."""

    def __init__(self):
        self.us = 5_000_000

    def ticks_ms(self):
        return self.us // 1000

    def ticks_diff(self, a, b):
        return a - b

    def ticks_add(self, a, b):
        return a + b

    def sleep_ms(self, ms):
        self.us += int(ms * 1000)

    def sleep(self, s):
        self.us += int(s * 1_000_000)


clock = Time()
sys.modules["time"] = clock


class Reset(BaseException):
    """machine.reset(), or the watchdog running out."""


class WDT:
    now = None

    def __init__(self, id=0, timeout=5000):
        self.timeout = timeout
        WDT.now = self
        self.feed()

    def feed(self):
        self.fed = clock.ticks_ms()

    def expired(self):
        return clock.ticks_ms() - self.fed >= self.timeout


class Machine:
    WDT = WDT

    def reset(self):
        raise Reset()


machine = Machine()
sys.modules["machine"] = machine
if not hasattr(sys, "print_exception"):
    import traceback
    sys.print_exception = lambda e, f=None: traceback.print_exception(type(e), e, e.__traceback__, file=f)


# ─── LEDs ─────────────────────────────────────

class Pixels:
    def __init__(self, n=96):
        self.buf = bytearray(n * 3)
        self.shown = bytes(n * 3)
        self.writes = 0
        self.peak = 0            # brightest channel ever shown

    def write(self):
        clock.us += 2900         # 96 LEDs at 30 us each
        self.shown = bytes(self.buf)
        self.writes += 1
        self.peak = max(self.peak, max(self.shown))

    def led(self, i):
        g, r, b = self.shown[i * 3:i * 3 + 3]
        return r, g, b


# ─── I2C bus: PN532 and Twist ─────────────────

class Bus:
    """100 kHz: 9 bits per byte, 90 us, plus the address byte."""

    def __init__(self, *devices):
        self.devices = {d.addr: d for d in devices}

    def _device(self, addr, n):
        clock.us += 90 * (n + 1)
        d = self.devices.get(addr)
        if d is None or d.gone:
            raise OSError(19)
        if d.glitches:
            d.glitches -= 1
            raise OSError(19)
        return d

    def writeto(self, addr, data):
        self._device(addr, len(data)).i2c_write(bytes(data))

    def readfrom(self, addr, n):
        return self._device(addr, n).i2c_read(n)


class FakeTwist:
    addr = 0x3F

    def __init__(self):
        self.gone = False
        self.glitches = 0        # this many bus errors, then fine again
        self.regs = bytearray(27)
        self.regs[0], self.regs[1], self.regs[2], self.regs[3] = 0x5C, 0, 1, 2
        self.at = 0

    def i2c_write(self, d):
        self.at = d[0]
        for i, b in enumerate(d[1:]):
            r = self.at + i
            mask = 0b101 if r == 1 else 0 if r in (0, 2, 3) else 255
            self.regs[r] = (self.regs[r] & ~mask & 255) | (b & mask)

    def i2c_read(self, n):
        d = bytes(self.regs[self.at:self.at + n])
        return d + b"\xff" * (n - len(d))

    def turn(self, steps):
        c = (self.regs[5] | self.regs[6] << 8) + steps & 0xFFFF
        self.regs[5], self.regs[6] = c & 255, c >> 8
        self.regs[1] |= 1

    def press(self):
        self.regs[1] ^= 2

    def release(self):
        self.regs[1] ^= 2
        self.regs[1] |= 4

    def lose_edge(self):
        """An edge the Twist's interrupt missed."""
        self.regs[1] ^= 2

    def light(self):
        return tuple(self.regs[0x0D:0x10])


def ntag(text):
    """An NTAG card's pages 4-19 holding one NDEF text record."""
    t = b"\x02en" + text.encode()
    rec = b"\xD1\x01" + bytes([len(t)]) + b"T" + t
    d = b"\x03" + bytes([len(rec)]) + rec + b"\xFE"
    return d + bytes(64 - len(d))


class FakePN532:
    addr = 0x24
    PAGE_MS = 5                  # GUESS: time to answer one page read

    def __init__(self):
        self.gone = False
        self.glitches = 0        # this many bus errors, then fine again
        self.bad_pages = 0       # this many page reads fail: the card is still moving
        self.silent = False      # answers on the bus but never gets ready
        self.card = None         # (uid bytes, 64 bytes) lying on the reader
        self.begins = self.searches = self.pages = 0
        self._out = []           # frames waiting: (ready at us, bytes)
        self._searching = False

    def put(self, text, uid=b"\x04\x11\x22\x33"):
        self.card = (uid, ntag(text))

    def lift(self):
        self.card = None

    def _reply(self, cmd, data, ms=1):
        p = bytes([0xD5, cmd + 1]) + data
        f = b"\x00\x00\xFF" + bytes([len(p), -len(p) & 255]) + p + bytes([-sum(p) & 255, 0])
        self._out.append((clock.us + ms * 1000, f))

    def i2c_write(self, d):
        cmd = d[6]
        self._searching = False
        self._out = [(clock.us + 500, b"\x00\x00\xFF\x00\xFF\x00")]
        if cmd == 0x02:
            self.begins += 1
            self._reply(cmd, b"\x32\x01\x06\x07")
        elif cmd == 0x14:
            self._reply(cmd, b"")
        elif cmd == 0x4A:
            self.searches += 1
            self._searching = True
        elif cmd == 0x40 and d[8] == 0x30:
            self.pages += 1
            if self.card is None or self.bad_pages:
                self.bad_pages = max(0, self.bad_pages - 1)
                self._reply(cmd, b"\x01", 30)
            else:
                at = (d[9] - 4) * 4
                self._reply(cmd, b"\x00" + (self.card[1] + bytes(16))[at:at + 16], self.PAGE_MS)

    def _ready(self):
        if self.silent:
            return False
        if self._searching and self.card and not self._out:
            uid = self.card[0]
            self._searching = False
            self._reply(0x4A, b"\x01\x01\x00\x44\x00" + bytes([len(uid)]) + uid)
        return bool(self._out) and clock.us >= self._out[0][0]

    def i2c_read(self, n):
        if not self._ready():
            return bytes(n)
        if n == 1:
            return b"\x01"
        d = b"\x01" + self._out.pop(0)[1]
        return d[:n] + bytes(max(0, n - len(d)))


# ─── Serial wire ──────────────────────────────

class Wire:
    """One direction of the link. hurt(bytes) -> bytes damages what is sent."""

    def __init__(self):
        self.data = b""
        self.cut = False
        self.hurt = None
        self.sent = 0

    def put(self, d):
        self.sent += len(d)
        if self.hurt:
            d = self.hurt(d)
        if not self.cut:
            self.data += d


class FakeUART:
    def __init__(self, tx, rx):
        self.tx, self.rx = tx, rx

    def any(self):
        return len(self.rx.data)

    def read(self, n):
        d, self.rx.data = self.rx.data[:n], self.rx.data[n:]
        return d or None

    def write(self, d):
        self.tx.put(bytes(d))
        return len(d)


def uart_pair():
    a, b = Wire(), Wire()
    return FakeUART(a, b), FakeUART(b, a)


class Random:
    """Small repeatable random numbers, the same on every Python."""

    def __init__(self, seed):
        self.x = seed

    def below(self, n):
        self.x = (self.x * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.x >> 8) % n


# ─── Checks ───────────────────────────────────

_failed = []


def check(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        _failed.append(what)


def done(name):
    print(f"{name}: " + (f"{len(_failed)} FAILED" if _failed else "all passed"))
    sys.exit(1 if _failed else 0)
