"""
The two buttons at a screen's ends, and the light under each.

A pin interrupt catches every press, so a slow tag read or a screen write can't
lose one. One press counts once, however long it is held.
"""

import time

QUIET_MS = 30             # up this long: the contacts have stopped bouncing


class Buttons:
    def __init__(self, pins, lights):
        """pins: (left, right), low when pressed. lights: a NeoPixel of two."""
        self.pins, self.lights = pins, lights
        self.down = [p.value() == 0 for p in pins]     # held at power-on: not a press
        self.up_at = [None, None]                      # when it last came up
        self.count = [0, 0]
        self.shown = None
        for k in (0, 1):
            pins[k].irq(handler=lambda _p, k=k: self._edge(k),
                        trigger=pins[k].IRQ_FALLING | pins[k].IRQ_RISING)

    def _edge(self, k):
        now = time.ticks_ms()
        if self.pins[k].value():
            self.up_at[k] = now
            return
        self._settle(k, now)
        self.up_at[k] = None
        if not self.down[k]:
            self.down[k] = True
            self.count[k] += 1

    def _settle(self, k, now):
        up = self.up_at[k]
        if up is not None and time.ticks_diff(now, up) >= QUIET_MS:
            self.down[k] = False

    def poll(self):
        """(left presses, right presses) since the last call."""
        now = time.ticks_ms()
        got = [0, 0]
        for k in (0, 1):
            self._settle(k, now)
            got[k] = self.count[k]
            self.count[k] -= got[k]
        return got

    def light(self, left, right):
        """Two colors. Sent only when they change."""
        if (left, right) != self.shown:
            self.shown = (left, right)
            self.lights[0], self.lights[1] = left, right
            self.lights.write()
