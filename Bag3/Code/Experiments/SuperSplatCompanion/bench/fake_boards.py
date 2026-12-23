"""Bag3 experiment: super splat companion bench. Fakes for the off-device tests.

Runs the real device programs in a thread, on fake MicroPython modules, and
connects them to the real laptop code in place of USB.
"""
import builtins
import queue
import sys
import threading
import time
import types

PERIOD = 1 << 30
BOOT = time.perf_counter() - (PERIOD / 1e6 - 3)     # ticks_us wraps 3 s into the tests


def ticks_us():
    return int((time.perf_counter() - BOOT) * 1e6) % PERIOD


def ticks_diff(a, b):
    return (a - b + PERIOD // 2) % PERIOD - PERIOD // 2


def device_time():
    t = types.ModuleType("time")
    t.ticks_us = ticks_us
    t.ticks_ms = lambda: int((time.perf_counter() - BOOT) * 1e3) % PERIOD
    t.ticks_diff = ticks_diff
    t.ticks_add = lambda a, b: (a + b) % PERIOD
    t.sleep_ms = lambda ms: time.sleep(ms / 1e3)
    t.sleep_us = lambda us: time.sleep(us / 1e6)
    t.sleep = time.sleep
    t.time = time.time
    return t


class Loopback:
    """Stands in for serial.Serial; the device program is on the other end."""

    def __init__(self, path, modules, board, sources=None):
        """sources: name -> path of a device module to load with the same fakes."""
        self.board = board
        self.q = queue.Queue()
        with open(path) as f:
            src = f.read()
        fake_sys = types.SimpleNamespace(stdin=self, path=[], modules={},
                                         print_exception=lambda e: self.print(repr(e)))
        names = dict(modules, time=device_time(), sys=fake_sys,
                     select=types.SimpleNamespace(poll=lambda: self, POLLIN=1))

        def imp(name, *a, **k):
            if name not in names and name in (sources or {}):
                m = names[name] = types.ModuleType(name)
                m.__dict__.update(env, __name__=name)
                with open(sources[name]) as f:
                    exec(compile(f.read(), sources[name], "exec"), m.__dict__)
            return names[name] if name in names else builtins.__import__(name, *a, **k)
        env = {"__name__": "__main__", "print": self.print,
               "__builtins__": dict(vars(builtins), __import__=imp)}
        self.env = env
        self.thread = threading.Thread(target=lambda: exec(compile(src, path, "exec"), env), daemon=True)
        self.thread.start()

    # device side
    def print(self, *a):
        self.board.feed(time.perf_counter(), " ".join(str(x) for x in a))

    def register(self, *a):
        pass

    def poll(self, t=0):
        return [1] if not self.q.empty() else []

    def read(self, n=1):
        return self.q.get()

    # laptop side
    def write(self, data):
        for ch in data.decode():
            self.q.put(ch)

    def close(self):
        pass


class FakeOS:
    @staticmethod
    def uname():
        return types.SimpleNamespace(release="fake", version="fake", machine="fake")

    @staticmethod
    def listdir(p="/"):
        return []


class FakeStick:
    """M5 and I2C fakes. colour() and level() give the sensor and microphone values."""

    def __init__(self, sda=9, colour=lambda: (400, 200, 100, 50), mic=True, slow_ms=0):
        self.grove = False
        self.regs = {0x12: 0x44}
        self.pca = None
        me = self

        class Pin(int):
            pass

        class SoftI2C:
            def __init__(self, sda, scl, freq, timeout):
                self.ok = sda == me.sda and me.grove

            def scan(self):
                return [0x24, 0x29] if self.ok else []

            def writeto(self, addr, data):
                assert addr == 0x24
                me.pca = data[0]

            def writeto_mem(self, addr, reg, data):
                me.regs[reg & 0x1F] = data[0]

            def readfrom_mem(self, addr, reg, n):
                if n == 1:
                    return bytes([me.regs[reg & 0x1F]])
                if me.mic_on:
                    time.sleep(slow_ms / 1e3)
                return b"".join(int(v).to_bytes(2, "little") for v in me.colour())
        self.sda, self.colour, self.mic_on = sda, colour, False

        class Mic:
            def __init__(self):
                self.ends = []

            def begin(self):
                me.mic_on = mic
                return mic

            def end(self):
                me.mic_on = False
                self.ends = []

            def record(self, buf, rate, stereo):
                start = max([time.perf_counter()] + self.ends[-1:])
                n = len(buf) // 2
                import math
                import struct
                buf[:] = struct.pack("<%dh" % n, *(int(8000 * math.sin(i * 0.3)) for i in range(n)))
                self.ends.append(start + n / rate)
                return True

            def isRecording(self):
                return min(2, sum(e > time.perf_counter() for e in self.ends))
        power = types.SimpleNamespace(getExtOutput=lambda: self.grove,
                                      setExtOutput=lambda v: setattr(self, "grove", bool(v)))
        m5 = types.SimpleNamespace(begin=lambda: None, Mic=Mic(), Power=power,
                                   Speaker=types.SimpleNamespace(end=lambda: None),
                                   Lcd=types.SimpleNamespace(setBrightness=lambda v: None))
        import binascii
        self.modules = {"M5": m5, "machine": types.SimpleNamespace(Pin=Pin, SoftI2C=SoftI2C),
                        "ubinascii": binascii, "os": FakeOS}


class FakeSplat:
    """A Splat behind a fake ubluetooth module. It ignores a light or note command
    arriving less than deaf_ms after the previous one it took."""

    def __init__(self, deaf_ms=0):
        self.deaf_ms = deaf_ms
        self.sent = []              # (time, bytes) of every write
        self.lights = [(0, (0, 0, 0))]
        self.notes = []             # [note bytes, on, off]
        self.last = 0
        self.up = False
        self.down, self.answers = False, True
        self.timers = []
        me = self

        class UUID:
            def __init__(self, v):
                self.v = v.v if isinstance(v, UUID) else v

            def __eq__(self, other):
                return self.v == other.v

            def __str__(self):
                return "UUID(0x%x)" % self.v

        class BLE:
            _one = None

            def __new__(cls):
                cls._one = cls._one or object.__new__(cls)
                return cls._one

            def active(self, *a):
                return True

            def irq(self, handler):
                me.irq = handler

            def gap_scan(self, ms, *a):
                adv = b"\x02\x01\x06\x06\x09Splat"
                me.irq(5, (0, b"\x01\x02\x03\x04\x05\x06", 0, -70, adv))
                me.irq(5, (0, b"\x01\x02\x03\x04\x05\x07", 0, -40, b"\x04\x09Pen"))

            def gap_connect(self, addr_type, addr, ms, *interval):
                me.up = True
                me.interval = interval
                me.irq(7, (0, addr_type, addr))

            def gap_disconnect(self, conn):
                me.up = False
                me.irq(8, (0, 0, bytes(6)))

            def gattc_discover_services(self, c):
                me.irq(9, (0, 1, 9, UUID(0x1800)))
                me.irq(9, (0, 10, 20, UUID(0xFFF0)))
                me.irq(10, (0, 0))

            def gattc_discover_characteristics(self, c, a, b):
                if a == 10:
                    me.irq(11, (0, 13, 12, 12, UUID(0xFFF3)))
                    me.irq(11, (0, 20, 15, 16, UUID(0xFFF4)))
                else:
                    me.irq(11, (0, 9, 3, 2, UUID(0x2A00)))
                me.irq(12, (0, 0))

            def gattc_discover_descriptors(self, c, a, b):
                me.irq(13, (0, b, UUID(0x2902)))
                me.irq(14, (0, 0))

            def gattc_read(self, c, h):
                me.irq(15, (0, h, b"Splat"))
                me.irq(16, (0, h, 0))

            def gattc_write(self, c, h, data, resp=0):
                if not me.up:
                    raise OSError(128)
                if h == 12:
                    me.take(bytes(data))
                if resp:
                    me.irq(17, (0, h, 0))

        class Timer:
            ONE_SHOT = 0

            def __init__(self, n):
                self.t = None

            def init(self, mode, period, callback):
                self.t = threading.Timer(period / 1e3, callback, (self,))
                self.t.daemon = True
                self.t.start()

            def deinit(self):
                self.t.cancel()
        self.modules = {"ubluetooth": types.SimpleNamespace(BLE=BLE, UUID=UUID), "os": FakeOS,
                        "micropython": types.SimpleNamespace(),
                        "machine": types.SimpleNamespace(Timer=Timer)}

    def press(self, down):
        """The button itself: the Splat reports a change once, with 03."""
        if down != self.down:
            self.down = down
            self.irq(18, (0, 15, b"\x03\x00\x0f" if down else b"\x03\x00\x00"))

    def take(self, d):
        now = time.perf_counter()
        self.sent.append((now, d))
        if d[:2] == b"\x05\x00":
            if self.answers:            # a real Splat answers with 05, see runs/2026-12-23_160932_auto
                self.irq(18, (0, 15, b"\x05\x00\x0f" if self.down else b"\x05\x00\x00"))
            return
        # Note-offs and lights-off always work, so a deaf Splat still starts each pair clean.
        if d[:2] == b"\x03\x00":
            self.lights.append((now, (0, 0, 0)))
        elif d[:2] == b"\x01\x40":
            for n in self.notes:
                if n[0] == d[2:] and n[2] is None:
                    n[2] = now
        elif d[:2] in (b"\x01\x50", b"\x00\x40"):
            if (now - self.last) * 1000 < self.deaf_ms:
                return
            self.last = now
            if d[:2] == b"\x01\x50":
                self.lights.append((now, tuple(d[4:7])))
            else:
                self.notes.append([d[2:], now, None])
