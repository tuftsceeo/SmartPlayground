"""
The two displays' pictures. Black on white, no words.

Each panel shows the same five columns, first end to second end, so a picture
on the top panel sits above what the wand will do then:

    in:   wand flat   ..  half way  ..   wand upright
    out:  1 light     ..  half way  ..   25 lights

An on/off rule (a button) shows only the two ends, with a bar between.
"""

import math
from array import array

W, H = 792, 272
MID = 128
COLUMNS = ((0, 104, 74), (0.25, 256, 38), (0.5, 396, 38), (0.75, 536, 38), (1, 688, 74))
SHAPES = ((12,), (2, 7, 10, 11, 12, 13, 14, 17, 22),
          (2, 6, 7, 8, 10, 11, 12, 13, 14, 16, 17, 18, 22),
          (2, 5, 7, 9, 11, 12, 13, 15, 17, 19, 22),
          (1, 3, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 22))


def draw(fb, view):
    fb.fill(0)
    name, kind, linked = view[1], view[2], view[-1]
    if name == "open":
        _open(fb)
    else:
        for f, x, r in COLUMNS:
            if kind == "if" and 0 < f < 1:
                continue
            if view[0] == "in":
                _INPUT[name](fb, x, MID, r, f)
            else:
                _output(fb, x, MID, r, name, view[3], view[4], f)
        if kind == "if":
            fb.fill_rect(W // 2 - 4, 30, 8, H - 60, 1)
        else:
            _tri(fb, W // 2 - 150, 236, W // 2 + 150, 220, W // 2 + 150, 252)
        if view[0] == "out" and view[5] is not None:
            x = COLUMNS[4 if view[5] else 0][1]
            for k in range(8):          # the end the knob is changing
                fb.rect(x - 98 + k, 22 + k, 196 - 2 * k, 212 - 2 * k, 1)
    if not linked:                      # the other panel is not answering
        _line(fb, 366, 14, 390, 14, 6)
        _line(fb, 402, 14, 426, 14, 6)
        _line(fb, 390, 4, 402, 24, 4)


# ── strokes ──

def _tri(fb, *p):
    fb.poly(0, 0, array("h", [int(v) for v in p]), 1, True)


def _line(fb, x0, y0, x1, y1, w, c=1):
    """A line w wide with square ends."""
    dx, dy = x1 - x0, y1 - y0
    n = math.sqrt(dx * dx + dy * dy) or 1
    px, py = -dy * w / 2 / n, dx * w / 2 / n
    p = (x0 + px, y0 + py, x1 + px, y1 + py, x1 - px, y1 - py, x0 - px, y0 - py)
    fb.poly(0, 0, array("h", [int(round(v)) for v in p]), c, True)


def _disc(fb, x, y, r, c=1):
    fb.ellipse(int(x), int(y), int(r), int(r), c, True)


def _ring(fb, x, y, r, w):
    _disc(fb, x, y, r)
    _disc(fb, x, y, r - w, 0)


def _open(fb):
    """The open place: an empty dashed frame."""
    for x in range(276, 516, 40):
        fb.fill_rect(x, 40, 24, 8, 1)
        fb.fill_rect(x, 224, 24, 8, 1)
    for y in range(40, 224, 40):
        fb.fill_rect(276, y, 8, 24, 1)
        fb.fill_rect(500, y, 8, 24, 1)


def _wand(fb, x, y, r, deg):
    """The wand from the side, its tip `deg` above level. The head has the lights."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    _line(fb, x - c * r, y + s * r, x + c * r * 0.5, y - s * r * 0.5, max(6, r // 5))
    hx, hy = x + c * r * 0.62, y - s * r * 0.62
    _disc(fb, hx, hy, r * 0.36)
    _disc(fb, hx, hy, r * 0.2, 0)


# ── inputs, at fraction f from the first end to the second ──

def _light(fb, x, y, r, f):
    if f < 0.5:                         # dark: a moon on black
        fb.fill_rect(x - r, y - r, 2 * r, 2 * r, 1)
        _disc(fb, x, y, r * 0.5, 0)
        if f == 0:
            _disc(fb, x + r * 0.25, y - r * 0.15, r * 0.45, 1)
        return
    _disc(fb, x, y, r * 0.45)
    for k in range(8):
        c, s = math.cos(k * 0.785), math.sin(k * 0.785)
        far = r * (0.55 + 0.45 * f)
        _line(fb, x + c * r * 0.58, y + s * r * 0.58, x + c * far, y + s * far, max(3, r // 9))


def _tilt(fb, x, y, r, f):
    _wand(fb, x, y, r, 90 * f)
    fb.fill_rect(x - r, y + r + 6, 2 * r, 5, 1)    # the floor: 0 is lying on it


def _pitch(fb, x, y, r, f):
    _wand(fb, x, y, r, -60 + 120 * f)


def _roll(fb, x, y, r, f):
    """The wand from its front, leaning left to right."""
    t = math.radians(-60 + 120 * f)
    c, s = math.cos(t), math.sin(t)
    q = []
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q += [int(x + (a * c - b * s) * r * 0.66), int(y + (a * s + b * c) * r * 0.66)]
    fb.poly(0, 0, array("h", q), 1, True)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            _disc(fb, x + (a * c - b * s) * r * 0.38, y + (a * s + b * c) * r * 0.38, r * 0.1, 0)


def _button(fb, x, y, r, f):
    """A hand with one finger out, above the button or pushing it down."""
    down = r * 0.22 if f else 0
    fb.fill_rect(x - r, int(y + r * 0.66), 2 * r, int(r * 0.3), 1)
    fb.fill_rect(int(x - r * 0.5), int(y + r * 0.28 + down), r, int(r * 0.4 - down), 1)
    tip = y + r * 0.28 + down - (3 if f else r * 0.3)
    _line(fb, x - r * 0.2, tip - r * 0.6, x - r * 0.2, tip - r * 0.13, r * 0.26)
    _disc(fb, x - r * 0.2, tip - r * 0.13, r * 0.13)
    for k in range(4):                  # the other fingers, curled up
        _disc(fb, x - r * 0.2 + k * r * 0.2, tip - r * 0.55, r * 0.13)
    fb.fill_rect(int(x - r * 0.33), int(tip - r * 0.95), int(r * 0.86), int(r * 0.4), 1)


def _shake(fb, x, y, r, f):
    _wand(fb, x, y, r * 0.8, 90)
    for k in range(int(f * 4 + 0.5)):    # more shaking, more waves
        d = r * (0.42 + 0.16 * k)
        for side in (-1, 1):
            for j in range(3):
                a, b = (0, 8) if j % 2 else (8, 0)
                _line(fb, x + side * (d + a * r / 74), y - r * 0.6 + j * r * 0.3,
                      x + side * (d + b * r / 74), y - r * 0.3 + j * r * 0.3, max(3, r // 14))


_INPUT = {"light": _light, "tilt": _tilt, "pitch": _pitch, "roll": _roll,
          "button": _button, "shake": _shake}


# ── outputs, at value v ──

def _output(fb, x, y, r, name, a, b, f):
    if name == "color":
        # There is no color here: each color is a thing that has it. In between,
        # one shrinks as the other grows.
        if a == b or f in (0, 1):
            _THING[b if f else a](fb, x, y, r)
        else:
            _THING[a](fb, int(x - 34 * f), y, int(8 + (1 - f) * 30))
            _THING[b](fb, int(x + 34 * (1 - f)), y, int(8 + f * 30))
        return
    v = int(a + (b - a) * f + 0.5)
    if name in ("number", "shape"):
        _dots(fb, x, y, r, v, name)
    elif name == "bright":
        _bulb(fb, x, y, r, v)
    elif name == "note":
        _note(fb, x, y, r, v)
    else:
        _speaker(fb, x, y, r, v)


def _dots(fb, x, y, r, v, name):
    for p in range(25):
        row, col = p // 5, p % 5
        on = p in SHAPES[v] if name == "shape" else (4 - row) * 5 + col < v
        cx, cy = x + (col - 2) * r * 0.4, y + (row - 2) * r * 0.4
        _disc(fb, cx, cy, r * 0.17)
        if not on:
            _disc(fb, cx, cy, r * 0.17 - 2, 0)


def _bulb(fb, x, y, r, v):
    _ring(fb, x, y - r * 0.05, r * 0.38, max(3, r // 14))
    fb.fill_rect(int(x - r * 0.18), int(y + r * 0.3), int(r * 0.36), int(r * 0.4), 1)
    if v:
        _disc(fb, x, y - r * 0.05, r * 0.03 * v)
        for k in range(9):              # none straight down, where the base is
            t = math.radians(-20 + 27.5 * k)
            c, s = math.cos(t), -math.sin(t)
            far = r * (0.5 + 0.05 * v)
            _line(fb, x + c * r * 0.46, y - r * 0.05 + s * r * 0.46,
                  x + c * far, y - r * 0.05 + s * far, max(3, r // 12))


def _tune(fb, x, y, r):
    """A music note, its head at x, y."""
    _disc(fb, x, y, r * 0.3)
    _line(fb, x + r * 0.24, y, x + r * 0.24, y - r, max(3, r * 0.13))
    _line(fb, x + r * 0.2, y - r * 0.93, x + r * 0.62, y - r * 0.6, max(3, r * 0.2))


def _note(fb, x, y, r, v):
    """A music note on stairs; a higher note stands on a higher stair."""
    if not v:
        _tune(fb, x - r * 0.1, y + r * 0.45, r * 1.2)
        _line(fb, x - r * 0.8, y - r * 0.8, x + r * 0.8, y + r * 0.8, max(4, r // 7))
        return
    w = r * 0.24
    for k in range(8):
        h = r * (0.12 + 0.12 * k)
        fb.fill_rect(int(x - r + k * w), int(y + r - h), int(w) + 1, int(h), 1)
    _tune(fb, x - r + (v - 0.5) * w, y + r * (0.68 - 0.12 * (v - 1)), r * 0.65)


def _speaker(fb, x, y, r, v):
    fb.fill_rect(int(x - r * 0.9), int(y - r * 0.22), int(r * 0.35), int(r * 0.44), 1)
    _tri(fb, x - r * 0.75, y, x - r * 0.15, y - r * 0.6, x - r * 0.15, y + r * 0.6)
    if not v:
        _line(fb, x + r * 0.1, y - r * 0.3, x + r * 0.7, y + r * 0.3, max(4, r // 9))
        _line(fb, x + r * 0.1, y + r * 0.3, x + r * 0.7, y - r * 0.3, max(4, r // 9))
    for k in range(int(v / 2 + 0.5)):    # one bar for each two steps of loudness
        h = r * (0.2 + 0.14 * k)
        fb.fill_rect(int(x + k * r * 0.2), int(y - h), max(3, r // 10), int(2 * h), 1)


# ── a thing for each color: apple, carrot, banana, leaf, drop, grapes ──

def _apple(fb, x, y, r):
    for d in (-1, 1):
        fb.ellipse(int(x + d * r * 0.27), int(y + r * 0.22), int(r * 0.5), int(r * 0.6), 1, True)
    _line(fb, x, y - r * 0.2, x + r * 0.08, y - r * 0.75, max(3, r // 9))
    fb.ellipse(int(x + r * 0.36), int(y - r * 0.6), int(r * 0.26), int(r * 0.13), 1, True)   # its leaf
    _disc(fb, x - r * 0.42, y - r * 0.02, r * 0.1, 0)


def _carrot(fb, x, y, r):
    _tri(fb, x - r * 0.42, y - r * 0.35, x + r * 0.42, y - r * 0.35, x, y + r * 0.95)
    for d in (-0.35, 0, 0.35):
        _line(fb, x, y - r * 0.35, x + d * r, y - r * 0.92, max(3, r // 8))
    for k in (0.0, 0.3):
        _line(fb, x - r * 0.12, y + r * k, x + r * 0.2, y + r * k, max(2, r // 18), 0)


def _banana(fb, x, y, r):
    _disc(fb, x - r * 0.05, y - r * 0.1, r * 0.85)
    _disc(fb, x - r * 0.3, y - r * 0.4, r * 0.85, 0)
    _line(fb, x + r * 0.55, y - r * 0.5, x + r * 0.45, y - r * 0.85, max(4, r // 6))


def _leaf(fb, x, y, r):
    for k in range(-8, 9):              # a lens shape, leaning
        t = k / 8
        w = (1 - t * t) * r * 0.42
        _disc(fb, x + t * r * 0.5, y - t * r * 0.6, w)
    _line(fb, x - r * 0.75, y + r * 0.85, x + r * 0.35, y - r * 0.42, max(2, r // 18), 0)
    _line(fb, x - r * 0.75, y + r * 0.85, x - r * 0.4, y + r * 0.45, max(3, r // 10))


def _drop(fb, x, y, r):
    _disc(fb, x, y + r * 0.3, r * 0.55)
    _tri(fb, x, y - r * 0.9, x + r * 0.5, y + r * 0.08, x - r * 0.5, y + r * 0.08)
    _disc(fb, x - r * 0.2, y + r * 0.35, r * 0.12, 0)


def _grapes(fb, x, y, r):
    for row, n in enumerate((4, 3, 2, 1)):
        for k in range(n):
            _ring(fb, x + (k - (n - 1) / 2) * r * 0.44, y - r * 0.3 + row * r * 0.36,
                  r * 0.21, max(2, r // 14))
    _line(fb, x, y - r * 0.5, x + r * 0.1, y - r * 0.95, max(3, r // 9))


_THING = (_apple, _carrot, _banana, _leaf, _drop, _grapes)
