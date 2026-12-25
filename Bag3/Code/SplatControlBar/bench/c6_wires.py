"""
c6_wires.py -- Splat Bar bench, the C6 side of wires.py
=======================================================
Runs lib/bar_nfc.py and lib/bar_knob.py as they are, on one pair of I2C wires, and
reports over USB. No radio, no lights. Lines sent, t = ms:
  E t event steps           what the knob did: turn, down, up, press, double, hold
  C t ms knob_reads text    a card was read: how long that took, and how often the knob
                            was read meanwhile; "-" = a card without a text
  X t addr                  a device did not answer on the wires (address 36 reader, 63 knob)
  S t passes gap knob_ok reader_ok knob_us reader_us      each second: loops, longest time
                            the knob went unread, longest transfer with each device
The laptop sends "." while it is there.
"""

import select
import sys
import time

import machine
import bar_config as cfg
from bar_knob import ADDR, Knob, Twist
from bar_nfc import BarPN532, CardReader

READER = 0x24
LAPTOP_GONE_MS = 20000


class Watched:
    """The I2C bus, with notes of what fails and how long a transfer takes."""

    def __init__(self, i2c):
        self.i2c = i2c
        self.failed = []
        self.longest = {ADDR: 0, READER: 0}

    def _do(self, call, addr, x):
        began = time.ticks_us()
        try:
            return call(addr, x)
        except OSError:
            if len(self.failed) < 20:
                self.failed.append(addr)
            raise
        finally:
            took = time.ticks_diff(time.ticks_us(), began)
            self.longest[addr] = max(self.longest[addr], took)

    def writeto(self, addr, data):
        return self._do(self.i2c.writeto, addr, data)

    def readfrom(self, addr, n):
        return self._do(self.i2c.readfrom, addr, n)


class AnyText:
    """Every text on a card counts as a command."""

    def __contains__(self, text):
        return True

    def __iter__(self):
        return iter(())


class Tester:
    def __init__(self, sda, scl):
        self.bus = Watched(machine.SoftI2C(sda=machine.Pin(sda), scl=machine.Pin(scl), freq=cfg.I2C_FREQ))
        self.twist = Twist(self.bus)
        self.knob = Knob(self.twist)
        self.cards = CardReader(BarPN532(self.bus), AnyText(), (), self.between)
        self.reads = 0           # of the knob, during one card
        self.began = None        # when that card's first page was asked for
        self.gap = self.passes = 0
        self.last = self.second = self.heard = time.ticks_ms()
        self.poll = select.poll()
        self.poll.register(sys.stdin, select.POLLIN)

    def look(self):
        """What the bar does in every loop, and between the pages of a card."""
        now = time.ticks_ms()
        for ev, steps in self.knob.poll():
            print("E", now, ev, steps)
        if self.knob._polled_at == now:
            self.gap = max(self.gap, time.ticks_diff(now, self.last))
            self.last = now
            self.reads += 1
        while self.bus.failed:
            print("X", now, self.bus.failed.pop(0))

    def between(self):
        if self.began is None:
            self.began = time.ticks_ms()
            self.reads = 0
        self.look()

    def step(self):
        now = time.ticks_ms()
        self.passes += 1
        self.look()
        card = self.cards.poll()
        if card:
            took = 0 if self.began is None else time.ticks_diff(time.ticks_ms(), self.began)
            print("C", now, took, self.reads, card[0] or "-")
        self.began = None
        if time.ticks_diff(now, self.second) >= 1000:
            self.second = now
            t = self.bus.longest
            print("S", now, self.passes, self.gap, int(self.twist.ok), int(self.cards.ok), t[ADDR], t[READER])
            self.passes = self.gap = t[ADDR] = t[READER] = 0
        if self.poll.poll(0):
            sys.stdin.read(1)
            self.heard = now

    def run(self):
        while time.ticks_diff(time.ticks_ms(), self.heard) < LAPTOP_GONE_MS:
            self.step()
            time.sleep_ms(1)
