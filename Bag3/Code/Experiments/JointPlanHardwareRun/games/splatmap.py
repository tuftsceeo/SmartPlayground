"""
splatmap.py -- controller menu entry for the splatmap bench test
================================================================
A controller only lists a game that has a plain <slug>.py, so this file sits
beside splatmap_splat.py in its /games. On a wand it does nothing and exits
on ESP-NOW "stop" or "start_game". Not a classroom game.
"""

import time


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    print("  splatmap: wand side idles; the test is on the companion's Splat")
    while True:
        mt, data, mac = enow.poll()
        if mt in ("stop", "start_game"):
            return
        time.sleep_ms(1)
