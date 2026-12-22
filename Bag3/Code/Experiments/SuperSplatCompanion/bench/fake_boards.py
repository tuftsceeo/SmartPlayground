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

    def __init__(self, path, modules, board):
        self.board = board
        self.q = queue.Queue()
        src = open(path).read()
        fake_sys = types.SimpleNamespace(stdin=self, path=[], modules={},
                                         print_exception=lambda e: self.print(repr(e)))
        names = dict(modules, time=device_time(), sys=fake_sys,
                     select=types.SimpleNamespace(poll=lambda: self, POLLIN=1))

        def imp(name, *a, **k):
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
