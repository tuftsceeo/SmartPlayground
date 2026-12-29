"""
freezelights.py -- Freeze Dance, with lights only (no speaker is fitted).

Dance: the bottom and middle lights drift through colors, the top is dark.
Freeze: only the top light is on, steady ice blue.
Strips that fit: snowflake on top, play triangle, dancer at the bottom.
Red button: freeze now. Yellow or green: dance now.
"""

import random
import time

from cards import wants_out

COLORS = ("PINK", "ORANGE", "YELLOW", "GREEN", "TEAL", "PURPLE", "MAGENTA")
STEP_MS = 900                       # one slow color change
DANCE_MS = (6000, 12000)
FREEZE_MS = (3000, 5000)


def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
    dance = None
    since = step_at = time.ticks_ms()
    lasts = 0
    step = 0
    loops = 0
    while True:
        kind, _data, _mac = enow.poll()
        if kind in ("stop", "start_game"):
            return

        now = time.ticks_ms()
        want = None
        for name in leds.presses():
            want = name != "red"
        if want is None and (dance is None or time.ticks_diff(now, since) >= lasts):
            want = not dance
        if want is not None:
            dance = want
            since = now
            lasts = random.randint(*(DANCE_MS if dance else FREEZE_MS))
            step_at = time.ticks_add(now, -STEP_MS)
            if not dance:
                leds.set_side("both", ["SKY", "OFF", "OFF"], 150)

        if dance and time.ticks_diff(now, step_at) >= STEP_MS:
            step_at = now
            step += 1
            n = len(COLORS)
            leds.set_sides(["OFF", COLORS[step % n], COLORS[(step + 2) % n]],
                           ["OFF", COLORS[(step + 2) % n], COLORS[step % n]], STEP_MS)

        loops += 1
        if loops % 15 == 0 and wants_out(nfc, "freezelights"):
            return
        time.sleep_ms(20)
