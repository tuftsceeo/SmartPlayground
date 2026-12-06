"""
Glow Shake — shake for green, press the button for a blue flash. No sound.
"""
import time
import math
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import OFF, GREEN, BLUE, SHAPE_DIAMOND, SKY

GAME_ICON = (SHAPE_DIAMOND, SKY)

_EXIT_TAGS = exit_tags_excluding("glow_shake")
COMMANDS = _EXIT_TAGS
NFC_EVERY = 10
LOOP_MS = 50
GREEN_MS = 1000


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    btn_was_down = (btn.value() == 0)
    frame = 0
    green_until = None

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    time.sleep_ms(1000)
    leds.off()
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            now = time.ticks_ms()

            down = (btn.value() == 0)
            if down and not btn_was_down:
                leds.flash_color(BLUE, times=2, on_ms=150, off_ms=100)
                green_until = None
                leds.off()
            btn_was_down = down

            if accel:
                x, y, z = accel.read()
                strength = math.sqrt(x * x + y * y + z * z)
                if strength > 1.4:
                    leds.fill(GREEN)
                    green_until = time.ticks_add(now, GREEN_MS)

            if green_until is not None and time.ticks_diff(now, green_until) >= 0:
                green_until = None
                leds.off()

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
