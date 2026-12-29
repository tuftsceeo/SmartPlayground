"""
redgreen.py -- Red Light, Green Light.

Bottom green: move. Middle yellow: slow down. Top red: stand still.
The station changes by itself, with a green of a different length each time. A
button jumps to its light at once, so a child can be the caller.
"""

import random
import time

from cards import wants_out

LIGHTS = {"red": ["RED", "OFF", "OFF"],
          "yellow": ["OFF", "YELLOW", "OFF"],
          "green": ["OFF", "OFF", "GREEN"]}
NEXT = {"red": "green", "green": "yellow", "yellow": "red"}
LASTS_MS = {"red": (3000, 5000), "green": (3000, 7000), "yellow": (1200, 1200)}


def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
    now = "red"
    leds.set_side("both", LIGHTS[now])
    since = time.ticks_ms()
    lasts = 3000
    loops = 0
    while True:
        kind, _data, _mac = enow.poll()
        if kind in ("stop", "start_game"):
            return

        new = None
        for name in leds.presses():
            new = name
        if new is None and time.ticks_diff(time.ticks_ms(), since) >= lasts:
            new = NEXT[now]
        if new is not None:
            now = new
            leds.set_side("both", LIGHTS[now])
            since = time.ticks_ms()
            lasts = random.randint(*LASTS_MS[now])

        loops += 1
        if loops % 15 == 0 and wants_out(nfc, "redgreen"):
            return
        time.sleep_ms(20)
