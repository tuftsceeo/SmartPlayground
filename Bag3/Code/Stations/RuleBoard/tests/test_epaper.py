"""Which pixel lands where, on a fake of the display's two chips:
node tests/mp.mjs tests/test_epaper.py

The driver is compared with a second path: the same picture sent the way
Elecrow's example does it (800-wide buffer turned 180 degrees, 8 columns skipped
at the join, column by column). Both must leave the chips' memories the same.
"""

import sys
import framebuf
import world
from epaper import Epaper, W, H
from glass import Glass

clock = world.clock


class Line:
    def __init__(self, get=None, put=None):
        self.get, self.put = get, put

    def value(self, v=None):
        if v is None:
            return self.get()
        if self.put:
            self.put(v)


def panel(**k):
    g = Glass(lambda: clock.now)

    def dc(v):
        g.dc = v
    return g, Epaper(g, Line(put=g.select), Line(put=dc), Line(), Line(get=lambda: int(g.busy())), Line(), **k)


def picture(seed):
    """Nothing in it repeats or is symmetric; corners and the join are marked."""
    buf = bytearray(W * H // 8)
    for i in range(len(buf)):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        buf[i] = seed >> 16 & 255
    fb = framebuf.FrameBuffer(buf, W, H, framebuf.MONO_HLSB)
    fb.text("RULE", 380, 100, 1)
    for x, y, c in ((0, 0, 1), (791, 0, 0), (0, 271, 0), (791, 271, 1), (395, 0, 1), (396, 0, 0)):
        fb.pixel(x, y, c)
    return buf, fb


def elecrow(fb):
    """The same picture through Elecrow's steps, into a second fake."""
    g = Glass(lambda: clock.now)
    big = bytearray(b"\xff" * (100 * H))
    for y in range(H):
        for x in range(W):
            if fb.pixel(x, y):
                a = 799 - (x + 8 if x >= 396 else x)
                big[(271 - y) * 100 + (a >> 3)] &= ~(0x80 >> (a & 7)) & 255
    g.cs = 0

    def send(reg, data):
        g.dc = 0
        g.write(bytes([reg]))
        g.dc = 1
        g.write(data)
    for s, mode, x in ((0, 5, b"\x00\x31"), (0x80, 4, b"\x31\x00")):
        send(0x11 | s, bytes([mode]))
        send(0x44 | s, x)
        send(0x45 | s, b"\x0f\x01\x00\x00")
        send(0x4E | s, x[:1])
        send(0x4F | s, b"\x0f\x01")
        first = 50 if s else 0
        send(0x24 | s, bytes(big[r * 100 + c] for c in range(first, first + 50) for r in range(H)))
    return g


def wired(g, reg=0x24):
    """Both memories without the four columns that go nowhere."""
    out = []
    for c in g.chips:
        ram = bytearray(c.ram[reg][:50 * H])
        for r in range(H):
            ram[r * 50 + 49] &= 0xF0
        out.append(bytes(ram))
    return out


def wait():
    clock.now += 7000


one, fb1 = picture(1)
two, fb2 = picture(2)

g, e = panel()
e.start(one, "full")
assert e.busy()
assert wired(g) == wired(elecrow(fb1))
print("ok   every pixel lands where Elecrow's code puts it")

for y in range(H):
    for x in range(W):
        assert g.black(791 - x, 271 - y) == bool(fb1.pixel(x, y)), (x, y)
print("ok   upright, not mirrored, black is black, no gap or repeat at the join")

wait()
e.finish(one, "full")
e.start(two, "partial")
wait()
e.finish(two, "partial")
e.start(one, "partial")
wait()
e.finish(one, "partial")
e.start(two, "full")
assert g.log == [0xF7, 0xFF, 0xFF, 0xF7]
assert all(c.wrote == 50 * H * 9 for c in g.chips), [c.wrote for c in g.chips]
print("ok   each partial starts from the picture that is showing, each full from empty")

g, e = panel(upside_down=True)
e.start(one, "full")
for y in range(H):
    for x in range(W):
        assert g.black(x, y) == bool(fb1.pixel(x, y)), (x, y)
print("ok   UPSIDE_DOWN turns the picture half way round")


g = Glass(lambda: clock.now)


class DPin(world.Pin):
    def __init__(self, n, *a, value=None, **k):
        self.n = n

    def value(self, v=None):
        import config
        if v is None:
            return int(g.busy()) if self.n == config.EPD_BUSY else 0
        if self.n == config.EPD_CS:
            g.cs = v
        elif self.n == config.EPD_DC:
            g.dc = v


m = sys.modules["machine"]
m.Pin, m.SPI = DPin, lambda *a, **k: g
exec(open("/app/one_panel.py").read(), {"__name__": "__main__"})
assert g.log == [0xF7, 0xFF, 0xFF]
assert g.black(791, 271) and not g.black(791 - 110, 271 - 110)
print("ok   one_panel.py, the first test for a real panel, runs on the fake")
