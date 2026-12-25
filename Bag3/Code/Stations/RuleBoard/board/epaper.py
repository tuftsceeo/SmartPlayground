"""
The 5.79" e-paper: when to refresh (Plan) and how (Epaper).

Epaper is a DRAFT. The register values are the usual SSD1683 ones, written from
general knowledge of the chip and not checked against its datasheet or the
maker's example code. Two SSD1683 chips each drive half the width; how the
halves split and mirror is UNCONFIRMED (split_row).
"""

import time

W, H = 792, 272
ROW = W // 8
HALF_BYTES = 50               # each chip holds 400 columns; 396 are visible


class Plan:
    """Decides the next refresh. Nothing here waits, so sliding is never held up."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.view = None          # what the panel should show
        self.since = 0
        self.shown = None         # what it shows
        self.at = 0               # when it was last refreshed
        self.partials = 0

    def want(self, view, now):
        if view != self.view:
            self.view = view
            self.since = now

    def next(self, now, busy):
        """None, "partial" or "full"."""
        c = self.cfg
        if busy or self.view is None:
            return None
        still = time.ticks_diff(now, self.since)
        if self.view != self.shown:
            if still < c.SETTLE_MS:
                return None
            return "full" if self.shown is None or self.partials >= c.MAX_PARTIAL else "partial"
        quiet = min(still, time.ticks_diff(now, self.at))
        if self.partials and quiet >= c.CLEAN_MS:
            return "full"
        return "full" if time.ticks_diff(now, self.at) >= c.DAY_MS else None

    def done(self, how, view, now):
        self.shown = view
        self.at = now
        self.partials = 0 if how == "full" else self.partials + 1


def split_row(row):
    """One 99-byte row -> (first chip's 50 bytes, second chip's 50 bytes).
    The middle byte goes to both: each chip shows half of it."""
    return row[:HALF_BYTES], row[ROW - HALF_BYTES:]


class Epaper:
    def __init__(self, spi, cs, dc, rst, busy, power=None):
        self.spi, self.cs, self.dc, self.rst, self.busy_pin = spi, cs, dc, rst, busy
        if power is not None:
            power.value(1)
        self.started = 0
        self.reset()

    def reset(self):
        self.rst.value(0)
        time.sleep_ms(10)
        self.rst.value(1)
        time.sleep_ms(10)
        self.cmd(0x12)                          # software reset
        end = time.ticks_add(time.ticks_ms(), 200)
        while self.busy() and time.ticks_diff(end, time.ticks_ms()) > 0:
            time.sleep_ms(1)

    def busy(self):
        return self.busy_pin.value() == 1

    def cmd(self, c, data=b""):
        self.cs.value(0)
        self.dc.value(0)
        self.spi.write(bytes([c]))
        if data:
            self.dc.value(1)
            self.spi.write(data)
        self.cs.value(1)

    def _window(self, second):
        """Whole area of one chip. The second chip's commands have bit 7 set."""
        s = 0x80 if second else 0
        self.cmd(0x11 | s, b"\x03")             # x and y both count up
        self.cmd(0x44 | s, bytes([0, HALF_BYTES - 1]))
        self.cmd(0x45 | s, bytes([0, 0, (H - 1) & 255, (H - 1) >> 8]))
        self.cmd(0x4E | s, b"\x00")
        self.cmd(0x4F | s, b"\x00\x00")

    def _write(self, reg, buf):
        mv = memoryview(buf)
        for second in (False, True):
            self._window(second)
            self.cmd(reg | (0x80 if second else 0))
            self.cs.value(0)
            self.dc.value(1)
            for y in range(H):
                self.spi.write(split_row(mv[y * ROW:(y + 1) * ROW])[1 if second else 0])
            self.cs.value(1)

    def start(self, buf, how):
        """Send the picture and start the refresh. Returns before it finishes."""
        self._write(0x24, buf)
        if how == "full":
            self._write(0x26, buf)              # the "old" picture for the next partial
        self.cmd(0x21, b"\x40\x10" if how == "full" else b"\x00\x10")
        self.cmd(0x22, b"\xF7" if how == "full" else b"\xFF")
        self.cmd(0x20)
        self.started = time.ticks_ms()

    def finish(self, buf, how):
        """After a partial refresh: this picture is now the old one."""
        if how == "partial":
            self._write(0x26, buf)
