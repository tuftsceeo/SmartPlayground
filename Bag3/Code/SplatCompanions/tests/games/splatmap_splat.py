"""
splatmap_splat.py -- bench test of the Splat's LED layout (S2.18)
=================================================================
Not a classroom game. In SplatCompanions/tests/games/ (the Flasher skips tests/),
beside splatmap.py, the wand file. Runs until ESP-NOW "stop" or "start_game".

Lights each Splat LED index 0..13 alone, white, STEP_MS each, then the 3
mini_splat.SEGMENTS together (segment 1 red, 2 green, 3 blue) for SEG_MS, and
repeats. Each step prints what it lit, so whoever watches the Splat can write
down where each index and segment sits. The layout is not confirmed:
splat_api.LED_PARTS says even = inner ring, odd = outer points, 0-6 left,
7-13 right, unchecked.

Log lines:
  splatmap: LED <i>
  splatmap: segments 1=red (0, 1, 2, 3, 4) 2=green (...) 3=blue (...)
  splatmap: write FAILED   (the Splat was not linked or the BLE write raised)
"""

import time
from mini_splat import SEGMENTS

SPLATS_LOCAL = 1
STEP_MS = 1500
SEG_MS = 5000
COUNT = 14
WHITE = (60, 60, 60)
SEG_COLORS = (("red", (80, 0, 0)), ("green", (0, 80, 0)), ("blue", (0, 0, 80)))


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    link = splats.unit(0).link

    def hold(ms):
        end = time.ticks_add(time.ticks_ms(), ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            mt, data, mac = enow.poll()
            if mt in ("stop", "start_game"):
                print("  splatmap: exit on %s" % mt)
                return False
            splats.poll()
            time.sleep_ms(1)
        return True

    def ok(r):
        if r is False:
            print("  splatmap: write FAILED")

    print("  splatmap: running")
    while True:
        for i in range(COUNT):
            ok(link.setLEDsON((0, 0, 0)))
            ok(link.setLEDs((i,), WHITE[0], WHITE[1], WHITE[2]))
            print("  splatmap: LED %d" % i)
            if not hold(STEP_MS):
                return
        ok(link.setLEDsON((0, 0, 0)))
        parts = []
        for n, seg in enumerate(SEGMENTS):
            name, c = SEG_COLORS[n]
            ok(link.setLEDs(seg, c[0], c[1], c[2]))
            parts.append("%d=%s %s" % (n + 1, name, tuple(seg)))
        print("  splatmap: segments " + " ".join(parts))
        if not hold(SEG_MS):
            return
