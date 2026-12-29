"""
A fake of the 5.79" panel: two SSD1683 chips, addressed as the datasheet says
(entry mode, window, counters), and which of their pixels reach the glass.

The first chip drives glass columns 0-395 left to right. The second drives
396-791 and is mounted mirrored: its column 0 is the far right. Each has four
columns that go nowhere. Glass position 0,0 is the first chip's column 0 at its
LAST row, as in Elecrow's code. Upright is this glass turned half way round.

The mirroring is worked out from Elecrow's code, not seen on a panel.
"""

XB, ROWS = 50, 300


class Chip:
    def __init__(self):
        self.ram = {0x24: bytearray(b"\x55" * (XB * ROWS)), 0x26: bytearray(b"\x55" * (XB * ROWS))}
        self.p = {0x11: b"\x03", 0x44: b"\x00\x31", 0x45: b"\x00\x00\x2B\x01",
                  0x4E: b"\x00", 0x4F: b"\x00\x00"}
        self.x = self.y = 0
        self.wrote = 0

    def param(self, reg, data):
        self.p[reg] = data
        if reg == 0x4E:
            self.x = data[0]
        elif reg == 0x4F and len(data) == 2:
            self.y = data[0] | data[1] << 8

    def put(self, reg, data):
        mode = self.p[0x11][0]
        xs, xe = self.p[0x44]
        a, b, c, d = self.p[0x45]
        ys, ye = a | b << 8, c | d << 8
        right, down, y_first = mode & 1, mode & 2, mode & 4
        assert (xs <= xe) == bool(right) and (ys <= ye) == bool(down), "window against direction"
        ram = self.ram[reg]
        for v in data:
            assert min(xs, xe) <= self.x <= max(xs, xe) and min(ys, ye) <= self.y <= max(ys, ye), "outside"
            if not right:             # counting down also reverses the 8 pixels
                v = REV[v]
            ram[self.y * XB + self.x] = v
            if y_first:
                self.step_y(down, ys, ye) and self.step_x(right, xs, xe)
            else:
                self.step_x(right, xs, xe) and self.step_y(down, ys, ye)
        self.wrote += len(data)

    def step_x(self, up, first, last):
        wrap = self.x == last
        self.x = first if wrap else self.x + (1 if up else -1)
        return wrap

    def step_y(self, up, first, last):
        wrap = self.y == last
        self.y = first if wrap else self.y + (1 if up else -1)
        return wrap

    def bit(self, reg, col, row):
        return self.ram[reg][row * XB + (col >> 3)] >> (7 - (col & 7)) & 1


REV = bytes(sum(((v >> i) & 1) << (7 - i) for i in range(8)) for v in range(256))


class Glass:
    """Also the SPI bus. now() is the time in ms. Busy after each refresh."""

    FULL, PARTIAL = (0xF7,), (0xFF, 0xDC)

    def __init__(self, now):
        self.now = now
        self.cs, self.dc = 1, 0
        self.chips = [Chip(), Chip()]
        self.reg = None
        self.data = b""
        self.common = {}              # settings sent to both chips
        self.log = []                 # the 0x22 value of every refresh
        self.seen = None              # the 0x24 memories last put on the glass
        self.until = 0

    def busy(self):
        return self.now() < self.until

    def select(self, v):
        self.cs = v

    def write(self, b):
        assert self.cs == 0, "SPI write with the display not selected"
        assert not self.busy(), "written to while busy"
        if self.dc == 0:
            self.reg = b[0]
            self.data = b""
            if self.reg == 0x20:
                self.refresh()
            return
        chip, reg = self.chips[self.reg >> 7], self.reg & 0x7F
        if reg in (0x24, 0x26):
            chip.put(reg, b)
        elif reg in chip.p:
            self.data += bytes(b)
            chip.param(reg, self.data)
        else:
            assert self.reg < 0x80, hex(self.reg)
            self.common[reg] = bytes(b)

    def refresh(self):
        how = self.common[0x22][0]
        assert how in self.FULL + self.PARTIAL, hex(how)
        old = [bytes(c.ram[0x26]) for c in self.chips]
        if how in self.PARTIAL:
            assert self.seen is not None, "partial before any full refresh"
            assert self.same(old, self.seen), "partial: old picture is not what the glass shows"
        else:
            assert self.same(old, [bytes(XB * ROWS)] * 2), "full: old picture not cleared"
        self.seen = [bytes(c.ram[0x24]) for c in self.chips]
        self.log.append(how)
        self.until = self.now() + (6000 if how in self.FULL else 300)

    @staticmethod
    def same(a, b):
        return all(p[:XB * 272] == q[:XB * 272] for p, q in zip(a, b))

    def black(self, x, y, reg=0x24):
        """Is this place on the glass black?"""
        if x < 396:
            return not self.chips[0].bit(reg, x, 271 - y)
        return not self.chips[1].bit(reg, 791 - x, 271 - y)
