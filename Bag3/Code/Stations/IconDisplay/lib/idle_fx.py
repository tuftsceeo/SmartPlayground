"""Idle breathing and wand-style tap feedback for the 16x16 panel.

Imported lazily from main.py, after the radio is up (AGENTS.md memory rule).

breathe(): fades the waiting display from `peak` down to off and back, one
cycle per BREATH_MS, phased from ticks_ms so blocking card reads don't stall
it. Only touches intensity + redraw(); the picture is drawn elsewhere.

Tap feedback mirrors the wand's read_with_feedback (Wand Module/main.py):
scan() while a tag is read, done() when the read ends -- a short flash on a
read that yielded something, a brief red X when it did not.
"""
import math
import time

BREATH_MS = 4000
SCAN_RGB = (90, 60, 120)
FLASH_RGB = (120, 90, 150)
FAIL_RGB = (120, 0, 0)

_t0 = None          # breathing phase origin; None = not breathing
need_repaint = True  # the idle picture was overwritten by tap feedback
quiet = False       # this read is the same card still on the reader


def detect(uid, last_uid, last_ms, repeat_ms):
    """on_detect hook: a card still on the reader gets no feedback again."""
    global quiet
    quiet = uid == last_uid and \
        time.ticks_diff(time.ticks_ms(), last_ms) < repeat_ms


def breathe(panel, peak):
    global _t0
    now = time.ticks_ms()
    if _t0 is None:
        _t0 = now
    ph = (time.ticks_diff(now, _t0) % BREATH_MS) / BREATH_MS
    panel.set_intensity(peak * (1 + math.cos(2 * math.pi * ph)) / 2)
    panel.redraw()


def stop(panel, peak):
    """Something else owns the panel: leave it at full idle brightness."""
    global _t0
    if _t0 is not None:
        _t0 = None
        panel.set_intensity(peak)
        panel.redraw()


def _square(panel, half, rgb):
    """Fill the centred square ring of half-width `half` (1..8)."""
    src = panel.src
    for i in range(len(src)):
        src[i] = 0
    r, g, b = rgb
    lo, hi = 8 - half, 7 + half
    for y in range(lo, hi + 1):
        for x in range(lo, hi + 1):
            if y in (lo, hi) or x in (lo, hi):
                o = (y * 16 + x) * 3
                src[o] = r
                src[o + 1] = g
                src[o + 2] = b
    panel.draw_bytes(src)


def scan(panel, frame, peak):
    """One frame of the scan ripple, like leds.scan_animate()."""
    global _t0, need_repaint
    if quiet:
        return
    _t0 = None
    need_repaint = True
    panel.set_intensity(peak)
    _square(panel, 1 + frame % 8, SCAN_RGB)


def done(panel, ok, peak):
    """End of a read: a short flash, or a brief red X when nothing came of it."""
    global _t0, need_repaint
    if quiet:
        return
    _t0 = None
    need_repaint = True
    panel.set_intensity(peak)
    if ok:
        _square(panel, 8, FLASH_RGB)
        time.sleep_ms(80)
    else:
        import shapes
        shapes.draw_shape(panel, shapes.SHAPE_X, FAIL_RGB)
        time.sleep_ms(300)
    panel.clear()
