"""
traffic.py -- what the station shows when no game runs, and its feedback.

TrafficLight: one light on, chosen by its button, the same on both sides. It
starts on red, the last press wins, and it never goes dark by accident. Left
alone for 10 minutes it dims; any button or card wakes it.
Another device can set the lights for a minute with a "light" message (hold).

The other functions are the short signals every state uses. All of them put
back what was showing, except loading(), worked() and find().
"""

import time

import tl_config as cfg
from lights import PLACES

_SHOWS = {"red": ("top", "RED"), "yellow": ("middle", "YELLOW"),
          "green": ("bottom", "GREEN")}


class TrafficLight:
    def __init__(self, leds):
        self.leds = leds
        self.light = cfg.FIRST_LIGHT
        self.dim = False
        self._used = time.ticks_ms()
        self.held = None             # {side: [top, middle, bottom]} from "light"
        self._held_at = 0

    def press(self, name):
        """A button turns on its own light. The same one again changes nothing.
        While another device holds the lights, buttons leave them alone."""
        self.touch()
        if name in _SHOWS and self.held is None:
            self.light = name
            self.draw(cfg.LIGHT_FADE_MS)

    def touch(self):
        """A button or card: bright again, and the 10 minutes start over."""
        self._used = time.ticks_ms()
        if self.dim:
            self.dim = False
            self.leds.level(1.0)

    def hold(self, sides):
        """Show another device's colors: {"a": [top, middle, bottom], ...}."""
        self.touch()
        self.held = dict(self.held or {})
        self.held.update(sides)
        self._held_at = time.ticks_ms()
        self.draw()

    def release(self):
        self.held = None

    def draw(self, ms=0):
        place, c = _SHOWS[self.light]
        own = [c if p == place else "OFF" for p in PLACES]
        held = self.held or {}
        self.leds.set_sides(held.get("a", own), held.get("b", own), ms)

    def tick(self):
        if self.held is not None and \
                time.ticks_diff(time.ticks_ms(), self._held_at) >= cfg.LIGHT_HOLD_MS:
            self.release()
            self.draw()
        if not self.dim and \
                time.ticks_diff(time.ticks_ms(), self._used) >= cfg.LEFT_ALONE_MS:
            self.dim = True
            self.leds.level(cfg.DIM_LEVEL)


def power_on(leds):
    """Fill from the bottom, dim, about a second."""
    leds.level(cfg.POWER_ON_LEVEL)
    for place in ("bottom", "middle", "top"):
        leds.set("both", place, cfg.POWER_ON_COLOR, cfg.POWER_ON_MS // 3)
        leds.wait(cfg.POWER_ON_MS // 3)
    leds.clear()
    leds.level(1.0)


def warn(leds, radio_ok, reader_ok):
    """After power on: bottom amber = no radio, middle amber = no card reader."""
    if radio_ok and reader_ok:
        return
    c = cfg.WARN_COLOR
    leds.set_side("both", ["OFF", "OFF" if reader_ok else c, "OFF" if radio_ok else c])
    leds.wait(cfg.WARN_MS)
    leds.clear()


def card_read(leds):
    leds.pulse(cfg.CARD_COLOR, cfg.CARD_MS)


def loading(leds, got, total):
    """Fill upward as a game arrives. Safe to call for every piece."""
    n = 3 * 8                                  # 8 steps a light
    step = min(n, got * n // total) if total else 0
    rgb = cfg.COLORS[cfg.LOAD_COLOR]
    side = []
    for i in range(3):                         # bottom, middle, top
        k = max(0, min(8, step - i * 8))
        if k == 0 and step // 8 != i:
            side.append("OFF")
        else:
            f = cfg.LOAD_START_LEVEL + (1 - cfg.LOAD_START_LEVEL) * k / 8
            side.append([int(v * f) for v in rgb])
    side.reverse()
    leds.set_side("both", side)


def worked(leds):
    """All green, under a second. The caller draws what comes next."""
    leds.set_all(cfg.WORKED_COLOR)
    leds.wait(cfg.WORKED_MS)


def failed(leds):
    """Every light red, two pulses, then back to where it was. One steady red
    at the top still means stop."""
    leds.pulse(cfg.FAILED_COLOR, cfg.FAILED_MS, cfg.FAILED_PULSES)


def busy(leds):
    """The same two pulses in amber: the controller is busy or does not have
    this game. Nothing is broken."""
    leds.pulse(cfg.BUSY_COLOR, cfg.FAILED_MS, cfg.FAILED_PULSES)


def find(leds, color_name):
    """All six in the station's ID color. The caller holds it for FIND_MS."""
    leds.set_all(color_name)
