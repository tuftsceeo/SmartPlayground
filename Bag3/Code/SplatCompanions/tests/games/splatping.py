"""
splatping.py -- controller menu entry for the splatping test game
==================================================================
A controller only lists a game that has a plain <slug>.py, so this file sits
beside splatping_splat.py in its /games. On a wand it does nothing and exits
on ESP-NOW "stop" or "start_game". Not a classroom game.
"""

import time


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    print("  splatping: wand side idles; the game is on the companion")
    while True:
        mt, data, mac = enow.poll()
        if mt in ("stop", "start_game"):
            return
        time.sleep_ms(1)
