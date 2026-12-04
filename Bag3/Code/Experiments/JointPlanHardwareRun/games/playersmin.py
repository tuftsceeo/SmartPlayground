"""playersmin.py -- hardware-run test 3.12: declares PLAYERS_MIN, so the wand must refuse it."""

PLAYERS_MIN = 2

import time


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    print("  playersmin: should never run")
    time.sleep_ms(1)
