"""Placeholder screens: node tests/mp.mjs tests/test_pictures.py [folder]

Draws every stop with every choice at both ends. With a folder, saves a few.
"""

import os
import framebuf
import pictures
from config import CHOICES
from rules import STOPS

W, H = pictures.W, pictures.H


class Watched(framebuf.FrameBuffer):
    """Fails on anything drawn outside the screen."""

    def fill_rect(self, x, y, w, h, c):
        assert x >= 0 and y >= 0 and x + w <= W and y + h <= H, (x, y, w, h)
        super().fill_rect(x, y, w, h, c)


buf = bytearray(W * H // 8)
fb = Watched(buf, W, H, framebuf.MONO_HLSB)


def screen(*view):
    pictures.draw(fb, view)
    return bytes(buf)


def ink(x0, y0, w, h):
    return sum([fb.pixel(x, y) for y in range(y0, y0 + h, 2) for x in range(x0, x0 + w, 2)])


def outside():
    """Black dots beyond the slots and the middle line."""
    n = 0
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            if fb.pixel(x, y) and not (W // 2 - 2 <= x < W // 2 + 2):
                n += not any([sx <= x < sx + sw and sy <= y < sy + sh
                              for sx, sy, sw, sh in pictures.SLOTS.values()])
    return n


boxes = list(pictures.SLOTS.values())
for k, (x, y, w, h) in enumerate(boxes):
    assert x >= 0 and y >= 0 and x + w <= W and y + h <= H
    for X, Y, WW, HH in boxes[k + 1:]:
        assert x + w <= X or X + WW <= x or y + h <= Y or Y + HH <= y, "slots overlap"

seen, n = set(), 0
for which in STOPS:
    for stop in STOPS[which]:
        c = CHOICES.get(stop)
        if c is None:
            seen.add(screen(which, stop, None, None, True))
            assert ink(*pictures.SLOTS["left"]) == 0
            n += 1
            continue
        for k, a in enumerate(c):        # each choice once at each end
            b = c[(k + 1) % len(c)]
            seen.add(screen(which, stop, a, b, True))
            assert all([ink(*s) for s in boxes]), (stop, a, b)
            assert outside() == 0, (stop, a, b)
            n += 1
assert len(seen) == n - 1, (len(seen), n)            # only the two "splat" are alike
print("ok   %d screens fit, none overlap, all different" % n)

# An icon file takes a name's place; a bad one does not.
os.mkdir("/art")
plain = screen("in", "pitch", 0, 10, True)
for data, works in ((bytes([4, 32]) + b"\xff" * 128, True), (bytes([4, 32]) + b"\xff" * 9, False),
                    (bytes([60, 200]) + b"\xff" * 12000, False), (b"", False)):
    with open("/art/pitch-0.bin", "wb") as f:
        f.write(data)
    got = screen("in", "pitch", 0, 10, True)
    assert (got != plain) == works, data[:2]
    if works:
        assert ink(16, 112, 352, 144) == 32 * 32 // 4 and ink(424, 112, 352, 144)
os.remove("/art/pitch-0.bin")
assert screen("in", "pitch", 0, 10, True) == plain
print("ok   an icon file replaces its name; a broken one does not")

for k, view in enumerate((("in", None, None, None, True), ("in", "pitch", 0, 10, True),
                          ("in", "roll", 5, 10, True), ("in", "button", 1, 0, True),
                          ("out", "color", 0, 6, True), ("out", "color", 4, 1, False),
                          ("out", "volume", 0, 10, True), ("out", "splat", None, None, True))):
    with open("/out-%d.pbm" % k, "wb") as f:
        f.write(b"P4\n%d %d\n" % (W, H) + screen(*view))
