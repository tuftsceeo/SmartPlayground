"""Shared pieces for the traffic light station's simulated tests.

Virtual time and the fake radio come from tools/devtests/wandsim.py. This adds
a fake LED chain that records every write, and fake pins with interrupts.
Nothing here says anything about real hardware.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
CODE = os.path.dirname(os.path.dirname(SRC))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(CODE, "tools", "devtests"))
import wandsim  # noqa: E402

for _p in (wandsim.WAND_DIR, wandsim.WAND_LIB):
    while _p in sys.path:
        sys.path.remove(_p)
sys.path.insert(0, os.path.join(SRC, "lib"))
sys.path.insert(0, wandsim.STUBS)

import machine  # noqa: E402
import neopixel  # noqa: E402


class Pin:
    """Fake pin. Pin.drive(n, level) changes a level and runs the interrupt."""
    IN, OUT, PULL_UP = 0, 1, 2
    IRQ_FALLING, IRQ_RISING = 1, 2
    levels = {}
    handlers = {}
    used = set()

    def __init__(self, n, *a, **k):
        self.n = n
        Pin.used.add(n)

    def value(self, *a):
        if a:
            Pin.levels[self.n] = a[0]
        return Pin.levels.get(self.n, 1)

    def irq(self, handler=None, trigger=0):
        Pin.handlers[self.n] = (handler, self)

    @classmethod
    def drive(cls, n, level, irq=True):
        cls.levels[n] = level
        if irq and n in cls.handlers and cls.handlers[n][0]:
            cls.handlers[n][0](cls.handlers[n][1])

    @classmethod
    def reset(cls):
        cls.levels, cls.handlers, cls.used = {}, {}, set()


class Chain(neopixel.NeoPixel):
    """Fake LED chain: log holds (ms, bytes) for every write."""
    log = []
    made = 0

    def __init__(self, pin, n, timing=1):
        super().__init__(pin, n)
        Chain.made += 1

    def write(self):
        import time
        Chain.log.append((time.ticks_ms(), bytes(self.buf)))


machine.Pin = Pin
neopixel.NeoPixel = Chain


def fresh():
    """New virtual clock and radio bus, empty records."""
    Pin.reset()
    Chain.log = []
    Chain.made = 0
    sim, bus = wandsim.new_sim()
    sim.max_ms = 10 ** 9
    return sim, bus


def lights(raw=None):
    """{"a": [(r, g, b) top, middle, bottom], "b": [...]} of a chain write."""
    import tl_config as cfg
    raw = Chain.log[-1][1] if raw is None else raw
    o = cfg.ORDERS[cfg.LED_ORDER]
    return {s: [tuple(raw[k * 3 + o[c]] for c in range(3)) for k in cfg.CHAIN[s]]
            for s in ("a", "b")}


def lit(raw=None):
    """Which lights are on, e.g. "a:100 b:100" for both reds."""
    f = lights(raw)
    return " ".join("%s:%s" % (s, "".join("1" if any(v) else "0" for v in f[s])) for s in "ab")


def most_flashes(log=None):
    """Highest number of times any one light came on within one second. Counted
    from the raw writes, separately from the driver's own counting."""
    log = Chain.log if log is None else log
    worst = 0
    for at in range(18):
        ons, was = [], 0
        for ms, raw in log:
            if raw[at] and not was:
                ons.append(ms)
            was = raw[at]
        for t in ons:
            worst = max(worst, len([u for u in ons if t <= u < t + 1000]))
    return worst
