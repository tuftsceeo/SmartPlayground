"""
buttons.py -- the three light buttons, read by pin interrupts.

Reading a card holds the main loop for 200-500 ms, so presses are caught by
interrupts and kept in a list until the loop asks for them.

Each bar has two switches in parallel. They bounce, and a bar pressed in the
middle may close both a moment apart. A press counts at the first contact. The
next one counts only after the line has been open for DEBOUNCE_MS, so a held
button is one press.

  b.take()         names pressed since the last call, oldest first
  b.held("red")    True while it is down
"""

import time
import micropython
from machine import Pin

import tl_config as cfg

KEEP = 32                      # presses kept if nobody asks; oldest go first


class Buttons:
    def __init__(self):
        self.names = [n for n, _ in cfg.BUTTONS]
        self._pins = [Pin(gpio, Pin.IN, Pin.PULL_UP) for _, gpio in cfg.BUTTONS]
        self._down = [False] * len(self._pins)
        self._open = [None] * len(self._pins)      # when the line opened
        self._queue = []
        self._check_all = self._look_all           # bound once: no allocation later
        for i in range(len(self._pins)):
            self._pins[i].irq(handler=self._handler(i),
                              trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING)

    def _handler(self, i):
        def on_edge(pin):
            self._look(i)
        return on_edge

    def _look(self, i):
        # Runs only as a scheduled callback (pin interrupts and take()), and
        # those never interrupt each other, so this needs no lock.
        now = time.ticks_ms()
        if self._pins[i].value():
            if self._down[i]:
                if self._open[i] is None:
                    self._open[i] = now
                elif time.ticks_diff(now, self._open[i]) >= cfg.DEBOUNCE_MS:
                    self._down[i] = False
            return
        if self._down[i] and self._open[i] is not None and \
                time.ticks_diff(now, self._open[i]) >= cfg.DEBOUNCE_MS:
            self._down[i] = False
        self._open[i] = None
        if not self._down[i]:
            self._down[i] = True
            if len(self._queue) >= KEEP:
                self._queue.pop(0)
            self._queue.append(i)

    def _look_all(self, _):
        for i in range(len(self._pins)):
            self._look(i)

    def take(self):
        # Also look at the pins now, in case an interrupt was dropped.
        try:
            micropython.schedule(self._check_all, 0)
        except RuntimeError:
            pass                                   # queue full: next call
        out = []
        while self._queue:
            out.append(self.names[self._queue.pop(0)])
        return out

    def held(self, name):
        return self._down[self.names.index(name)]
