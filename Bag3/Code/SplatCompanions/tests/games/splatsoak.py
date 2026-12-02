"""
splatsoak.py -- wand file of the splatsoak load test (hardware run phase 6)
===========================================================================
Not a classroom game. Beside splatsoak_splat.py (the companion file). Every 2 s
the wand broadcasts {"type": "splatsoak", "seq": n}, which the companion counts
to find missed messages, and blinks its LEDs dim green so you can see it is
running. Exits on ESP-NOW "stop" or "start_game".
"""

import time

SLUG = "splatsoak"
SEND_MS = 2000
BLINK_MS = 150
GREEN = (0, 40, 0)


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    print("  %s: wand sending every %d ms" % (SLUG, SEND_MS))
    seq = 0
    next_send = time.ticks_ms()
    blink_until = None
    try:
        while True:
            mt, data, mac = enow.poll()
            if mt in ("stop", "start_game"):
                print("  %s: exit on %s after seq %d" % (SLUG, mt, seq - 1))
                return
            now = time.ticks_ms()
            if time.ticks_diff(now, next_send) >= 0:
                next_send = time.ticks_add(now, SEND_MS)
                enow.broadcast({"type": SLUG, "seq": seq})
                seq += 1
                leds.fill(GREEN)
                blink_until = time.ticks_add(now, BLINK_MS)
            if blink_until is not None and time.ticks_diff(now, blink_until) >= 0:
                blink_until = None
                leds.off()
            time.sleep_ms(1)
    finally:
        leds.off()
