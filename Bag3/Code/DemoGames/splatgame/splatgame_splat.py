"""
Splat Colors — Splat Companion file: show the wand's color; a press flashes white and meows
"""
import time

SPLATS_LOCAL = 1
LOOP_MS = 20
FLASH_MS = 200       # white flash, then the color comes back
TURN = {"red": "turnred", "green": "turngreen", "blue": "turnblue"}


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    color = "green"
    pad.color(TURN[color])
    flash_at = None      # when the white flash started, or None
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "splatgame" and data.get("from") == "wand"):
            e = data.get("e")
            if e == "color" and data.get("c") in TURN and data.get("c") != color:
                color = data.get("c")
                if flash_at is None:
                    pad.color(TURN[color])
            elif e == "win":
                pad.color("turnwhite")
                pad.sound("cat")
                flash_at = time.ticks_ms()

        ev = splats.poll()
        if ev and ev[0] == "press" and flash_at is None:
            pad.color("turnwhite")
            pad.sound("cat")
            flash_at = time.ticks_ms()
            enow.broadcast({"type": "splatgame", "from": "splat", "e": "press"})

        if flash_at is not None and time.ticks_diff(time.ticks_ms(), flash_at) >= FLASH_MS:
            pad.color(TURN[color])
            flash_at = None

        time.sleep_ms(LOOP_MS)
