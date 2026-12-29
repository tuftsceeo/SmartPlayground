"""
The 5.79" e-paper: when to refresh (Plan) and how (Epaper).

Epaper follows Elecrow's example code for this board (commit 4a33ac0) and the
SSD1683 datasheet. It has NOT been run on a panel. README.md lists the doubts.

Two chips each drive half the width. The second one is mounted mirrored, so it
counts x the other way. Commands for its memory have bit 7 set.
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


def halves(row):
    """One 99-byte row -> (left 50 bytes, right 50 bytes), turned to the chips'
    1 = white. The middle byte goes to both: each chip shows half of it."""
    flip = (1 << (8 * HALF_BYTES)) - 1
    return [(int.from_bytes(part, "big") ^ flip).to_bytes(HALF_BYTES, "big")
            for part in (row[:HALF_BYTES], row[ROW - HALF_BYTES:])]


class Epaper:
    """Pictures are W x H, 1 = black. Upright is Elecrow's way up: the panel's
    ribbon cable on the left."""

    def __init__(self, spi, cs, dc, rst, busy, power=None, upside_down=False):
        self.spi, self.cs, self.dc, self.rst, self.busy_pin = spi, cs, dc, rst, busy
        self.upside_down = upside_down
        if power is not None:
            power.value(1)
            time.sleep_ms(10)
        self.started = 0
        self.reset()

    def reset(self):
        self.rst.value(0)
        time.sleep_ms(10)
        self.rst.value(1)
        time.sleep_ms(10)
        self._settle()
        self.cmd(0x12)                          # software reset
        time.sleep_ms(10)
        self._settle()
        self.cmd(0x18, b"\x80")                 # use the chip's own thermometer

    def _settle(self):
        """Wait for a reset. Gives up, so a missing display cannot stop the board."""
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

    def _write(self, reg, buf):
        """Fill one memory of both chips from buf, or with zeros if buf is None."""
        mv = buf and memoryview(buf)
        zeros = bytes(HALF_BYTES)
        for second in (False, True):
            s = 0x80 if second else 0
            left = second != self.upside_down   # upright: the second chip is on the left
            x = (0, HALF_BYTES - 1) if left else (HALF_BYTES - 1, 0)
            y = (H - 1, 0) if self.upside_down else (0, H - 1)
            self.cmd(0x11 | s, bytes([(0 if self.upside_down else 2) | (1 if left else 0)]))
            self.cmd(0x44 | s, bytes(x))
            self.cmd(0x45 | s, bytes([y[0] & 255, y[0] >> 8, y[1] & 255, y[1] >> 8]))
            self.cmd(0x4E | s, bytes([x[0]]))
            self.cmd(0x4F | s, bytes([y[0] & 255, y[0] >> 8]))
            self.cmd(reg | s)
            self.cs.value(0)
            self.dc.value(1)
            for r in range(H):
                self.spi.write(halves(mv[r * ROW:(r + 1) * ROW])[0 if left else 1] if buf else zeros)
            self.cs.value(1)

    def start(self, buf, how):
        """Send the picture and start the refresh. Returns before it finishes."""
        full = how == "full"
        self._write(0x24, buf)
        if full:
            self._write(0x26, None)             # a full refresh wants this memory empty
        self.cmd(0x3C, b"\x03" if full else b"\xC0")   # border: redrawn, or left alone
        # Both end with the panel's high voltage off. Elecrow's partial is 0xDC:
        # the same drawing steps, without reading the temperature or switching off.
        self.cmd(0x22, b"\xF7" if full else b"\xFF")
        self.cmd(0x20)
        self.started = time.ticks_ms()

    def finish(self, buf, how):
        """The refresh is over: the next partial compares with this picture."""
        self._write(0x26, buf)
