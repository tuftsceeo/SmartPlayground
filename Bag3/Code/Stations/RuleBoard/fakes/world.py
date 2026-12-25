"""
Stand-ins for the hardware: one wand, two panels, a knob and the radio between
them. The tests and the web page both run the real wand and board files on this.

world.now is the clock (ms). Import this before any wand or board file: it puts
its own `time`, `machine` and `neopixel` in sys.modules.
"""

import json
import math
import random
import sys


class Clock:
    def __init__(self):
        self.now = 1000

    def ticks_ms(self):
        return int(self.now)

    def ticks_us(self):
        return int(self.now) * 1000

    def ticks_diff(self, a, b):
        return a - b

    def ticks_add(self, a, b):
        return a + b

    def sleep_ms(self, ms):
        self.now += ms


clock = Clock()


class _Module:
    pass


# ── the wand's body ──

class Body:
    """What a hand and a room do to the wand."""

    def __init__(self):
        self.tilt = (0, 0, -1)    # gravity seen by the wand: flat, lights up
        self.shake = 0            # g
        self.noise = 0            # g
        self.spike = 0            # chance of one wild sample
        self.lux = 300
        self.lux_noise = 0        # fraction
        self.button = False
        self.tag = None           # text of the tag under the wand
        self.raw = [(0, 0, 0)] * 25
        self.freq = 0
        self.duty = 0

    def pose(self, pitch=0, roll=0):
        """Tip up by pitch degrees, leaning right by roll degrees."""
        p, r = math.radians(pitch), math.radians(roll)
        self.tilt = (-math.sin(p), math.cos(p) * math.sin(r), -math.cos(p) * math.cos(r))

    def read(self):
        if self.spike and random.random() < self.spike:
            return (3.9, -3.9, 3.9)
        g = list(self.tilt)
        if self.shake:
            t = clock.now * 0.04
            g[0] += self.shake * math.sin(t)
            g[1] += self.shake * math.cos(t * 1.3)
        if self.noise:
            g = [v + random.uniform(-self.noise, self.noise) for v in g]
        return tuple(g)


body = Body()


class Pin:
    IN, OUT, PULL_UP = 0, 1, 2

    def __init__(self, n, *a, **k):
        self.n = n

    def value(self, v=None):
        return 0 if body.button else 1


class PWM:
    def __init__(self, pin, *a, **k):
        pass

    def freq(self, f):
        body.freq = f

    def duty_u16(self, d):
        body.duty = d

    def deinit(self):
        body.duty = 0


class NeoPixel:
    def __init__(self, pin, n, *a, **k):
        self.buf = [(0, 0, 0)] * n

    def __setitem__(self, i, c):
        self.buf[i] = tuple(c)

    def __getitem__(self, i):
        return self.buf[i]

    def __len__(self):
        return len(self.buf)

    def fill(self, c):
        self.buf = [tuple(c)] * len(self.buf)

    def write(self):
        body.raw = list(self.buf)


class I2C:
    """The wand's bus: only the light sensor answers."""

    def writeto_mem(self, addr, reg, data):
        pass

    def readfrom_mem(self, addr, reg, n):
        if reg == 0x7E:
            return b"\x54\x49"
        lux = body.lux * (1 + random.uniform(-1, 1) * body.lux_noise)
        e = 0
        while lux / (0.01 * (1 << e)) > 4095:
            e += 1
        v = e << 12 | int(lux / (0.01 * (1 << e)))
        return bytes([v >> 8, v & 255])


class TwistBus:
    """The knob's bus: a Qwiic Twist's registers."""

    def __init__(self):
        self.count = 0
        self.clicked = False
        self.rgb = (0, 0, 0)
        self.gone = False

    def writeto(self, addr, b):
        if self.gone:
            raise OSError(19)
        if len(b) == 2 and b[0] == 1:
            self.clicked = False
        elif len(b) == 4 and b[0] == 0x0D:
            self.rgb = tuple(b[1:])

    def readfrom(self, addr, n):
        if self.gone:
            raise OSError(19)
        c = self.count & 0xFFFF
        return bytes([4 if self.clicked else 0, 0, 0, 0, c & 255, c >> 8])


class Nfc:
    """A PN532 with whatever tag get() says is in front of it (an NTAG)."""

    def __init__(self, get, miss_ms=0):
        self.get, self.miss_ms = get, miss_ms
        self.text = None

    def read_passive_target(self, timeout=500, baud=0):
        self.text = self.get()
        if not self.text:
            clock.now += min(self.miss_ms, timeout)
            return None
        t = self.text.encode()
        uid = bytes([sum(t) & 255, (sum(t) * 7 + len(t)) & 255, t[-1], t[0]])
        return {"uid": uid, "uid_hex": "".join(["%02x" % b for b in uid]), "sak": 0}

    def ntag_read_page(self, page):
        t = self.text.encode()
        rec = b"\xd1\x01" + bytes([len(t) + 3]) + b"T\x02en" + t
        data = b"\x03" + bytes([len(rec)]) + rec + b"\xfe" + bytes(64)
        return data[(page - 4) * 4:(page - 4) * 4 + 4]


# ── the radio ──

class Air:
    def __init__(self):
        self.inbox = {}
        self.lose = 0             # drop this many of the next rb_rule messages
        self.loss = 0             # chance of losing any message
        self.off = False          # nothing gets through
        self.log = []

    def send(self, src, dst, d):
        s = json.dumps(d)
        assert len(s) <= 240, s
        self.log.append((clock.ticks_ms(), src, dst, d))
        if len(self.log) > 60:
            self.log.pop(0)
        if self.off or random.random() < self.loss:
            return False
        if d.get("type") == "rb_rule" and self.lose > 0:
            self.lose -= 1
            return False
        for mac in self.inbox:
            if mac != src and dst in (None, mac):
                self.inbox[mac].append((src, s))
        return True


air = Air()


class Radio:
    """poll/broadcast/send_to/add_peer/remove_peer, as espnow_manager and
    NativeManager have them."""

    def __init__(self, mac):
        self.mac = mac
        self.peers = set()
        air.inbox[mac] = []

    def add_peer(self, mac):
        self.peers.add(mac)

    def remove_peer(self, mac):
        self.peers.discard(mac)

    def broadcast(self, d):
        return air.send(self.mac, None, d)

    def send_to(self, mac, d):
        assert mac in self.peers, "send_to without add_peer"
        return air.send(self.mac, mac, d)

    def poll(self, timeout_ms=0):
        q = air.inbox[self.mac]
        if not q:
            return None, None, None
        src, s = q.pop(0)
        d = json.loads(s)
        kind = d.get("type") if d.get("type") in ("stop", "start_game") else "raw"
        return kind, d, src


# ── a panel's display ──

class Paper:
    """Shows a picture only once its refresh ends, and counts broken limits."""

    FULL_MS, PARTIAL_MS = 6000, 300

    def __init__(self):
        self.shown = None         # bytes on the glass
        self.next = None
        self.until = 0
        self.started = 0
        self.how = None
        self.jam = False
        self.partials = 0
        self.most_partials = 0
        self.fulls = 0
        self.changes = 0          # goes up each time the glass changes

    def busy(self):
        if self.next is not None and not self.jam and clock.now >= self.until:
            self.shown, self.next = self.next, None
            self.changes += 1
        return self.next is not None

    def start(self, buf, how):
        assert not self.busy(), "refresh started while busy"
        self.next = bytes(buf)
        self.how = how
        self.started = clock.ticks_ms()
        self.until = clock.now + (self.FULL_MS if how == "full" else self.PARTIAL_MS)
        if how == "full":
            self.partials = 0
            self.fulls += 1
        else:
            self.partials += 1
            self.most_partials = max(self.most_partials, self.partials)

    def finish(self, buf, how):
        pass

    def reset(self):
        self.next = None


def _install():
    for name, things in (
            ("time", {"ticks_ms": clock.ticks_ms, "ticks_us": clock.ticks_us,
                      "ticks_diff": clock.ticks_diff, "ticks_add": clock.ticks_add,
                      "sleep_ms": clock.sleep_ms}),
            ("machine", {"Pin": Pin, "PWM": PWM, "SoftI2C": I2C, "I2C": I2C}),
            ("neopixel", {"NeoPixel": NeoPixel})):
        m = _Module()
        for k in things:
            setattr(m, k, things[k])
        sys.modules[name] = m


_install()


class World:
    """The board, its two sliders, the knob, and one wand."""

    WAND, IN, OUT = "02:00:00:00:00:01", "02:00:00:00:00:02", "02:00:00:00:00:03"

    def __init__(self, ends="show", nfc_miss_ms=0):
        import framebuf
        import config
        from epaper import Plan, W, H
        from nfc_reader import read_ndef_text
        from readers import SliderReader, Twist
        from station import Station
        from leds import Leds
        self.clock, self.body, self.air = clock, body, air
        config.ENDS = ends
        self.cfg = config
        self.slide = {"in": None, "out": None}   # the tag text under each reader
        self.knob = TwistBus()
        self.panels = {}
        for name, mac in (("in", self.IN), ("out", self.OUT)):
            buf = bytearray(W * H // 8)
            fb = framebuf.FrameBuffer(buf, W, H, framebuf.MONO_HLSB)
            nfc = Nfc(lambda n=name: self.slide[n])
            self.panels[name] = Station(
                config, name, Radio(mac), Paper(), fb, buf,
                SliderReader(nfc, read_ndef_text), Plan(config),
                Twist(self.knob) if name == "out" else None)
        self.radio = Radio(self.WAND)
        self.leds = Leds()
        self.nfc = Nfc(lambda: body.tag, nfc_miss_ms)
        self.i2c = I2C()
        self.game = None

    def set_ends(self, ends):
        for p in self.panels.values():
            p.rules.ends = ends

    def launch(self):
        """The wand has the game file and starts it."""
        import ruleboard
        ruleboard.HOST = self.cfg.BOARD_ID
        self.game = ruleboard.Engine(self.nfc, self.leds, body, self.i2c, self.radio)

    def end(self):
        self.game.close()
        self.game = None

    def step(self):
        for p in self.panels.values():
            while True:
                kind, d, mac = p.mgr.poll()
                if kind is None:
                    break
                p.heard(d, mac)
            p.step()
        if self.game and self.game.step():
            self.end()

    def run(self, ms):
        """Virtual time: one 20 ms pass after another."""
        end = clock.now + ms
        while clock.now < end:
            self.step()
            clock.now += 20
