"""
splatping_splat.py -- hardware-run test game for the Splat companion (step 8)
=============================================================================
Not a classroom game. In SplatCompanions/tests/games/ (the Flasher skips tests/). Copied to a controller's /games beside splatping.py and
served to a companion as <slug>_splat.py (code_sender ROLE_FILES). Proves a
companion can download, store and run a game it does not have built in.

The Splat glows blue. A Splat press plays a high C (a note, not an animal sound) and flashes the Splat
white (the companion's 3 lights stay on its ID code). Exits on ESP-NOW "stop" or "start_game".
"""

import time

SPLATS_LOCAL = 1
FLASH_MS = 300


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    print("  splatping: running")
    unit = splats.unit(0)
    unit.color("turnblue")
    white_until = None
    while True:
        mt, data, mac = enow.poll()
        if mt in ("stop", "start_game"):
            print("  splatping: exit on %s" % mt)
            unit.color("turnoff")
            return
        ev = splats.poll()
        if ev is not None and ev[0] == "press":
            unit.note("note_c_high")
            unit.color("turnwhite")
            white_until = time.ticks_add(time.ticks_ms(), FLASH_MS)
        if white_until is not None and time.ticks_diff(time.ticks_ms(), white_until) >= 0:
            white_until = None
            unit.color("turnblue")
        time.sleep_ms(1)
