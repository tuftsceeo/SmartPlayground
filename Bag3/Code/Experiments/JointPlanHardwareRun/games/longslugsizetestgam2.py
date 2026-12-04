"""longslugsizetestgam2.py -- hardware-run test 3.2: 20-character slug to fill g. Idles until stop."""

import time


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    while True:
        mt, data, mac = enow.poll()
        if mt in ("stop", "start_game"):
            return
        time.sleep_ms(1)
