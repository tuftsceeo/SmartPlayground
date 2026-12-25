"""
bar_lights.py -- the 96 LEDs: 12 rings of 7 arm LEDs and 1 status dot
=====================================================================
NOT VERIFIED ON HARDWARE. render() is the only code that writes the LEDs, and
it applies the brightness cap, so nothing drawn elsewhere can pass it. Games
get neither this object nor the LED pin.
"""

import time
import bar_config as cfg

# All 96 LEDs white at full scale draw about 5.8 A; the supply gives 3 A to
# the LEDs, both boards and the reader. A larger BRIGHTNESS_CAP is cut to this.
HARD_CAP = 0.4


def double_blink_on(t, pattern=cfg.PURPLE_BLINK_MS):
    t %= sum(pattern)
    for i, ms in enumerate(pattern):
        if t < ms:
            return i % 2 == 0
        t -= ms
    return False


class Lights:
    """np: a NeoPixel of 96 LEDs (.buf in GRB order, .write())."""

    def __init__(self, np, cap=None):
        self._np = np
        cap = cfg.BRIGHTNESS_CAP if cap is None else cap
        cap = max(0.0, min(HARD_CAP, cap))
        self._lut = bytes([int(i * cap) for i in range(256)])
        n = cfg.SPOTS
        self._arms = bytearray(n * 7 * 3)    # RGB, uncapped
        self.battery = [None] * n            # None, "good", "low" or "critical"
        self.pairing = [False] * n
        self.error = [False] * n
        self.picked = [False] * n
        self.pointer = None                  # spot, or None
        self.holder = False                  # the picked ones are a holder's, and blink
        self.fault = False
        self._next = bytearray(n * cfg.LEDS_PER_RING * 3)
        self._shown = None
        self._drew_at = 0

    def mirror(self, spot, leds):
        """leds: the Splat's 14 LEDs as 42 bytes RGB. Arm k is LEDs 2k (inner)
        and 2k+1 (outer); the ring shows the brighter."""
        for k in range(7):
            a, b = k * 6, k * 6 + 3
            if sum(leds[b:b + 3]) > sum(leds[a:a + 3]):
                a = b
            at = (spot * 7 + k) * 3
            self._arms[at:at + 3] = leds[a:a + 3]

    def clear(self, spot):
        at = spot * 21
        self._arms[at:at + 21] = bytes(21)

    def dot(self, spot, now):
        """Color of one status dot: fault, pointer/pick, error, pairing, battery."""
        if self.fault:
            return cfg.PURPLE if double_blink_on(now) else cfg.OFF
        if spot == self.pointer:
            if self.picked[spot]:
                on = now % (2 * cfg.POINTER_BLINK_MS) >= cfg.PICKED_GAP_MS
            else:
                on = (now // cfg.POINTER_BLINK_MS) % 2 == 0
            return cfg.WHITE if on else cfg.OFF
        if self.picked[spot]:
            on = not self.holder or (now // cfg.POINTER_BLINK_MS) % 2 == 0
            return cfg.WHITE if on else cfg.OFF
        if self.error[spot]:
            return cfg.PURPLE if double_blink_on(now + spot * cfg.ERROR_STAGGER_MS) else cfg.OFF
        if self.pairing[spot]:
            return cfg.BLUE
        b = self.battery[spot]
        if b == "good":
            return cfg.GREEN
        if b == "low":
            return cfg.YELLOW
        if b == "critical":
            on = (now // cfg.CRITICAL_BLINK_MS) % 2 == 0
            return cfg.RED if on else cfg.OFF
        return cfg.OFF                       # no real battery reading yet

    def _put(self, led, r, g, b):
        at = led * 3
        self._next[at] = self._lut[g]
        self._next[at + 1] = self._lut[r]
        self._next[at + 2] = self._lut[b]

    def render(self):
        """Call every loop pass. Draws at most every FRAME_MS and writes only
        a changed frame. True when it wrote."""
        now = time.ticks_ms()
        if self._shown is not None and time.ticks_diff(now, self._drew_at) < cfg.FRAME_MS:
            return False
        self._drew_at = now
        arms = self._arms
        for spot in range(cfg.SPOTS):
            ring, first, step = cfg.RING_MAP[spot]
            base = ring * cfg.LEDS_PER_RING
            for k in range(7):
                at = (spot * 7 + k) * 3
                self._put(base + (first + step * k) % 7, arms[at], arms[at + 1], arms[at + 2])
            self._put(base + 7, *self.dot(spot, now))
        if self._shown == self._next:
            return False
        self._shown = bytes(self._next)
        self._np.buf[:] = self._next
        self._np.write()
        return True
