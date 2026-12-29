"""
lights.py -- the six lights. The only file that writes to the LED chain.

Every write goes through one function, which always applies, in this order:
  1. the power setting (tl_config.POWER, the highest value a color may have)
  2. the current limit: the 18 values never sum to more than 3060 (2.4 A).
     Above that, all are scaled down by the same factor
  3. the flash limit: never more than 3 flashes in any second. A 4th waits
     until it is allowed (under 1 s), so the lights always end up right
A game gets this object and has no other way to the chain.

  leds.set("a", "top", "RED")          one light. Side: "a", "b" or "both"
  leds.set("both", "middle", (0, 60, 200))
  leds.set_side("a", ["RED", "OFF", "OFF"])      top, middle, bottom
  leds.set_sides(["RED", "OFF", "OFF"], ["OFF", "OFF", "GREEN"])      a, b
  leds.set_all("GREEN")
  leds.clear()
  leds.set_all("BLUE", 300)            any of these can fade, in ms
  leds.pulse("WHITE", 300)             soft pulse, then back. Waits until done
  leds.tick()                          moves a running fade on: call every loop
  leds.wait(ms)                        a sleep that keeps fades moving
  leds.presses()                       buttons pressed since the last call,
                                       oldest first: ["red", "green"]

A color is a name from tl_config.COLORS or (red, green, blue), 0-255.
"""

import time

import tl_config as cfg

HARD_MAX_SUM = 3060            # 2.4 A at 0.2 A per color at 255
MAX_FLASHES = 3                # in FLASH_WINDOW_MS
FLASH_WINDOW_MS = 1000
TOGETHER_MS = 150              # changes this close are one flash
SAME_FRAME_MS = 3              # dark for this long or less cannot be seen

SIDES = ("a", "b")
PLACES = ("top", "middle", "bottom")


def limit(values, power=None, max_sum=None):
    """The values that may go to the chain for 18 wanted values (0-255)."""
    power = cfg.POWER if power is None else power
    max_sum = cfg.MAX_SUM if max_sum is None else max_sum
    power = max(0, min(255, power))
    max_sum = min(HARD_MAX_SUM, max_sum)
    out = []
    for v in values:
        v = max(0, min(255, int(v)))
        w = int(v * power / 255)
        out.append(1 if v and power and not w else w)
    total = sum(out)
    if total > max_sum:
        out = [w * max_sum // total for w in out]
    return out


class _Flashes:
    """Counts flashes over all lights. A flash is a color channel that gets
    brighter again within a second of getting darker. Channels that do so at
    about the same time (one fade, or red changing to green) are one flash,
    but the same channel twice is always two."""

    def __init__(self, power):
        self.step = max(2, power // 10)     # a smaller change is not a flash
        self.ref = [0] * 18                 # last highest or lowest value
        self.peak = [0] * 18                # value before it fell
        self.fell = [None] * 18             # time it fell, None while bright
        self.up = [None] * 18               # time it last got brighter
        self.seen = []                      # [time, channels] in the last second
        self.next = None                    # what seen becomes once shown

    def _hidden(self, i, v, now):
        return (time.ticks_diff(now, self.fell[i]) <= SAME_FRAME_MS
                and v <= self.peak[i] + self.step)

    def wait_ms(self, values, now):
        """0 if values may be shown now, else how long to wait."""
        self.next = None
        seen = None
        for i, v in enumerate(values):
            if (self.fell[i] is None or v < self.ref[i] + self.step
                    or self._hidden(i, v, now)
                    or time.ticks_diff(now, self.fell[i]) >= FLASH_WINDOW_MS):
                continue
            if seen is None:
                seen = [[t, set(c)] for t, c in self.seen
                        if time.ticks_diff(now, t) < FLASH_WINDOW_MS]
            # The first time it lit up is the first flash of the row.
            t = self.up[i]
            if t is not None and time.ticks_diff(now, t) < FLASH_WINDOW_MS:
                for r in seen:
                    if i in r[1] and abs(time.ticks_diff(t, r[0])) < TOGETHER_MS:
                        break
                else:
                    self._add(seen, i, t)
            self._add(seen, i, now)
        if seen is None:
            return 0
        extra = len(seen) - MAX_FLASHES
        if extra <= 0:
            self.next = seen
            return 0
        ages = sorted([time.ticks_diff(now, r[0]) for r in seen], reverse=True)
        return max(1, FLASH_WINDOW_MS - ages[extra - 1])

    def _add(self, seen, i, t):
        for r in seen:
            if i not in r[1] and abs(time.ticks_diff(t, r[0])) < TOGETHER_MS:
                r[1].add(i)
                return
        seen.append([t, {i}])

    def shown(self, values, now):
        if self.next is not None:
            self.seen = self.next
            self.next = None
        for i, v in enumerate(values):
            if self.fell[i] is None:
                if v > self.ref[i]:
                    if v >= self.ref[i] + self.step:
                        self.up[i] = now
                    self.ref[i] = v
                elif v <= self.ref[i] - self.step:
                    self.peak[i] = self.ref[i]
                    self.fell[i] = now
                    self.ref[i] = v
            elif v < self.ref[i]:
                self.ref[i] = v
            elif v >= self.ref[i] + self.step:
                if self._hidden(i, v, now):
                    v = max(v, self.peak[i])
                else:
                    self.up[i] = now
                self.fell[i] = None
                self.ref[i] = v


def _chain_writer(power):
    """Returns write(values). The chain lives only in here, so nothing outside
    can write to it without the limits."""
    from machine import Pin
    from neopixel import NeoPixel
    np = NeoPixel(Pin(cfg.LED_PIN, Pin.OUT), cfg.LED_COUNT, timing=cfg.LED_TIMING)
    order = cfg.ORDERS[cfg.LED_ORDER]
    chain = cfg.CHAIN["a"] + cfg.CHAIN["b"]
    flashes = _Flashes(power)

    def write(values):
        out = limit(values, power)
        while True:
            ms = flashes.wait_ms(out, time.ticks_ms())
            if ms <= 0:
                break
            time.sleep_ms(ms)
        for i in range(6):
            at = chain[i] * 3
            for c in range(3):
                np.buf[at + order[c]] = out[i * 3 + c]
        np.write()
        flashes.shown(out, time.ticks_ms())
    return write


def color(c):
    """(red, green, blue) for a color name or three numbers. ValueError if it
    is neither."""
    if isinstance(c, str):
        rgb = cfg.COLORS.get(c.upper())
        if rgb is None:
            raise ValueError("no color named %r" % c)
        return rgb
    if not isinstance(c, (list, tuple)) or len(c) != 3:
        raise ValueError("not a color: %r" % (c,))
    try:
        return tuple([max(0, min(255, int(v))) for v in c])
    except (TypeError, OverflowError):
        raise ValueError("not a color: %r" % (c,))


def _side(colors):
    if len(colors) != 3:
        raise ValueError("a side has 3 lights")
    out = []
    for c in colors:
        out.extend(color(c))
    return out


class Lights:
    def __init__(self, buttons=None, power=None):
        """power: only bench scripts pass it. Everything else uses the config."""
        self._buttons = buttons
        self._write = _chain_writer(cfg.POWER if power is None else power)
        self._level = 1.0
        self._now = [0] * 18        # what is shown, before the limits
        self._goal = [0] * 18
        self._from = None           # start of a running fade, else None
        self._t0 = 0
        self._ms = 0
        self._show()

    def presses(self):
        self.tick()
        return self._buttons.take() if self._buttons else []

    # ---- drawing ----
    def _show(self):
        k = self._level
        self._write(self._now if k == 1.0 else
                    [max(1, int(v * k)) if v else 0 for v in self._now])

    def _go(self, goal, ms):
        self.tick()
        self._goal = goal
        if ms > 0:
            self._from = self._now
            self._t0 = time.ticks_ms()
            self._ms = ms
            return
        self._from = None
        if goal != self._now:
            self._now = goal
            self._show()

    def tick(self):
        """Move a running fade on. True while one is running."""
        if self._from is None:
            return False
        t = time.ticks_diff(time.ticks_ms(), self._t0)
        if t >= self._ms:
            self._now = self._goal
            self._from = None
        else:
            a, b = self._from, self._goal
            self._now = [a[i] + (b[i] - a[i]) * t // self._ms for i in range(18)]
        self._show()
        return self._from is not None

    def wait(self, ms):
        end = time.ticks_add(time.ticks_ms(), ms)
        while True:
            self.tick()
            left = time.ticks_diff(end, time.ticks_ms())
            if left <= 0:
                return
            time.sleep_ms(min(cfg.FRAME_MS, left))

    def set(self, side, place, c, ms=0):
        rgb = color(c)
        goal = list(self._goal)
        at = PLACES.index(place)
        for s in (SIDES if side == "both" else (side,)):
            k = (SIDES.index(s) * 3 + at) * 3
            goal[k:k + 3] = rgb
        self._go(goal, ms)

    def set_side(self, side, colors, ms=0):
        """colors: top, middle, bottom."""
        goal = list(self._goal)
        for s in (SIDES if side == "both" else (side,)):
            k = SIDES.index(s) * 9
            goal[k:k + 9] = _side(colors)
        self._go(goal, ms)

    def set_sides(self, a, b, ms=0):
        """Both sides in one change, each top, middle, bottom."""
        self._go(_side(a) + _side(b), ms)

    def set_all(self, c, ms=0):
        self._go(list(color(c)) * 6, ms)

    def clear(self):
        self._go([0] * 18, 0)

    # ---- whole-frame helpers ----
    def frame(self):
        """The wanted frame, to give back to show_frame() later."""
        return list(self._goal)

    def show_frame(self, frame, ms=0):
        self._go(list(frame), ms)

    def level(self, k):
        """Dim everything by the same factor, 0-1. Never brighter than 1."""
        k = max(0.0, min(1.0, k))
        if k != self._level:
            self._level = k
            self._show()

    def pulse(self, c, ms=300, count=1):
        """Fade every light to c and back, ms per pulse. More than one pulse
        goes dark in between. Then back to what was showing."""
        back = self.frame()
        for _ in range(count):
            self.set_all(c, ms // 2)
            self.wait(ms // 2)
            if count > 1:
                self.set_all("OFF", ms // 2)
                self.wait(ms // 2)
        self.show_frame(back, ms // 2)
        self.wait(ms // 2)

    def reset(self):
        """After a game: all dark, no fade running, normal level."""
        self._level = 1.0
        self._from = None
        self._goal = [0] * 18
        self._now = [0] * 18
        self._show()
