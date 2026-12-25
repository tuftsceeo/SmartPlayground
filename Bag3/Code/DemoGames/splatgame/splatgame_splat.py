"""
Splat Colors — Splat Companion file: show the wand's color; a press flashes white and meows
"""
import time

SPLATS_LOCAL = 1
LOOP_MS = 20
AGAIN_MS = 500       # repeat the press count this often...
TELL_MS = 2000       # ...for this long after a press
FLASH_MS = 200       # white flash, then the color comes back
TURN = {"red": "turnred", "green": "turngreen", "blue": "turnblue"}


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    color = "green"
    pad.color(TURN[color])
    flash_at = None      # when the white flash started, or None
    wins = None          # celebrations the wand has counted; None until heard
    presses = 0          # sent as a total, so a lost message loses no press
    press_at = said_at = 0
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "splatgame" and data.get("from") == "wand"):
            if data.get("e") == "color" and data.get("c") in TURN:
                if data.get("c") != color:
                    color = data.get("c")
                    if flash_at is None:
                        pad.color(TURN[color])
                won = wins is not None and data.get("w", 0) > wins
                wins = data.get("w", 0)
            else:
                won = False
            if won:
                pad.color("turnwhite")
                pad.sound("cat")
                flash_at = time.ticks_ms()

        ev = splats.poll()
        if ev and ev[0] == "press" and flash_at is None:
            pad.color("turnwhite")
            pad.sound("cat")
            flash_at = time.ticks_ms()
            presses += 1
            press_at = said_at = flash_at
            enow.broadcast({"type": "splatgame", "from": "splat", "e": "press", "k": presses})
        elif presses:
            now = time.ticks_ms()
            if (time.ticks_diff(now, press_at) < TELL_MS
                    and time.ticks_diff(now, said_at) >= AGAIN_MS):
                said_at = now
                enow.broadcast({"type": "splatgame", "from": "splat", "e": "press", "k": presses})

        if flash_at is not None and time.ticks_diff(time.ticks_ms(), flash_at) >= FLASH_MS:
            pad.color(TURN[color])
            flash_at = None

        time.sleep_ms(LOOP_MS)
