"""Runs board/main.py itself on fakes: node tests/mp.mjs tests/test_main.py

Real: main.py, station.py, epaper.py, the Dial's code_sender.py.
Fake: pins, SPI, I2C, the radio, the readers.
"""

import sys
import world

clock, air = world.clock, world.air


class Stop(Exception):
    pass


class Glass:
    """Two SSD1683s: keeps what each was sent, and stays busy after a refresh."""

    def __init__(self):
        self.cs = self.dc = 0
        self.reg = None
        self.ram = {}
        self.log = []
        self.until = 0

    def write(self, b):
        assert self.cs == 0, "SPI write with the display not selected"
        if self.dc == 0:
            self.reg = b[0]
            if self.reg in (0x24, 0x26, 0xA4, 0xA6):
                assert clock.now >= self.until, "written to while busy"
                self.ram[self.reg] = bytearray()
            if self.reg == 0x20:
                self.until = clock.now + (6000 if self.log[-1] == 0xF7 else 300)
        elif self.reg in self.ram:
            self.ram[self.reg].extend(b)
        elif self.reg == 0x22:
            self.log.append(b[0])


def run(panel, ms, slide):
    """slide: the tag under the reader, then the one it moves to near the end.
    Boot main.py as one panel; the other panel is a voice on the radio."""
    glass, mac = Glass(), {"in": world.World.IN, "out": world.World.OUT}
    air.inbox.clear()
    air.log.clear()
    friend = world.Radio(mac["out" if panel == "in" else "in"])
    order, keys, pressed = [], {}, set()

    class DPin(world.Pin):
        def __init__(self, n, *a, value=None, **k):
            self.n = n

        IRQ_FALLING, IRQ_RISING = 1, 2

        def irq(self, handler, trigger):
            keys[self.n] = (self, handler)

        def value(self, v=None):
            import config
            if self.n in (config.BTN_LEFT, config.BTN_RIGHT):
                return 0 if self.n in pressed else 1
            if v is None:
                return 1 if self.n == config.EPD_BUSY and clock.now < glass.until else 0
            if self.n == config.EPD_CS:
                glass.cs = v
            elif self.n == config.EPD_DC:
                glass.dc = v

    class Mgr(world.Radio):
        def __init__(self):
            world.Radio.__init__(self, mac[panel])

        def init(self):
            order.append("radio")
            assert "framebuf" not in sys.modules or panel == "out"

        def poll(self):
            if clock.now > end:
                raise Stop()
            return world.Radio.poll(self)

    class Bus(world.Nfc):
        def __init__(self, i2c, addr):
            order.append("reader")
            world.Nfc.__init__(self, lambda: slide[clock.now > end - 2000])

        def start(self):
            pass

    m = sys.modules["machine"]
    m.Pin, m.SPI = DPin, lambda *a, **k: glass
    amps = []
    m.I2S = type("I2S", (world.I2S,), {"__init__": lambda s, *a, **k: (world.I2S.__init__(s, *a, **k), amps.append(s))[0]})
    for name, attr, thing in (("code_link", "NativeManager", Mgr), ("pn532_bus", "PN532Bus", Bus)):
        sys.modules[name] = type(name, (), {attr: thing})
    import config
    config.PANEL = panel
    end = clock.now + ms
    sent = 0
    step = clock.sleep_ms

    def finger(n, down):
        (pressed.add if down else pressed.discard)(n)
        keys[n][1](keys[n][0])
    clock.later.append((end - 1500, lambda: finger(config.BTN_RIGHT, True)))
    clock.later.append((end - 1300, lambda: finger(config.BTN_RIGHT, False)))

    def beat(t):                  # the other panel's heartbeat
        nonlocal sent
        step(t)
        if clock.now - sent > 1000:
            sent = clock.now
            half = ({"p": "out", "v": "number", "e": [0, 9]} if panel == "in"
                    else {"p": "in", "v": "pitch", "e": [0, 10]})
            half.update({"type": "rb_pick", "h": config.BOARD_ID})
            friend.broadcast(half)
    sys.modules["time"].sleep_ms = beat
    try:
        exec(open("/app/main.py").read(), {"__name__": "__main__"})
    except Stop:
        pass
    sys.modules["time"].sleep_ms = step
    assert order[0] == "radio", order
    return glass, amps


glass, amps = run("in", 9000, ("rbi:pitch", "rbi:roll"))
assert glass.log[0] == 0xF7 and 0xFF in glass.log, glass.log
for reg in (0x24, 0xA4, 0x26, 0xA6):
    assert len(glass.ram[reg]) == 50 * 272, (reg, len(glass.ram[reg]))
assert "HOST = 'rule1'" in open("/games/ruleboard.py").read()
assert not amps
print("ok   main.py as the input panel: radio first, game installed, both halves drawn")


glass, amps = run("out", 9000, ("rbo:color", "rbo:number"))
picks = [d for _t, src, _dst, d in air.log if src == world.World.OUT]
assert len(amps) == 1 and len(amps[0].played) == 1, amps       # one click
assert picks[-1]["v"] == "number" and picks[-1]["e"] == [0, 1], picks[-1]
print("ok   main.py as the output panel: reads its slider and buttons, and tells the other panel")
