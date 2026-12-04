"""
Color Match — Splat Companion file
"""
import time

SPLATS_LOCAL = 1
LOOP_MS = 20
SHOW_MS = 2000

COLORS = ("turnred", "turnblue", "turnyellow", "turnpurple")


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    pad.waiting("turnwhite")
    color = None
    show_end = None
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "color_match"
                and data.get("e") == "send"
                and data.get("c") in COLORS):
            color = data.get("c")
            pad.waiting(color)

        ev = splats.poll()
        if ev and ev[0] == "press" and color is not None:
            pad.color(color)
            pad.note("note_e")
            show_end = time.ticks_add(time.ticks_ms(), SHOW_MS)
            enow.broadcast({"type": "color_match", "from": "splat",
                            "e": "press"})
            color = None
        if show_end is not None and time.ticks_diff(time.ticks_ms(), show_end) >= 0:
            show_end = None
            pad.waiting("turnwhite")

        time.sleep_ms(LOOP_MS)