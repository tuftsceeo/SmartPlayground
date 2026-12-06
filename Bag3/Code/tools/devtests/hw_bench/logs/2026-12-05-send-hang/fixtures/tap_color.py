"""
Tap Color -- each button press steps the LEDs through four colours. No sound.
"""
import time
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import RED, GREEN, BLUE, YELLOW

_EXIT_TAGS = exit_tags_excluding("tap_color")
COLORS = (RED, GREEN, BLUE, YELLOW)


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, _EXIT_TAGS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    was_down = (btn.value() == 0)
    idx = 0
    frame = 0
    leds.fill(COLORS[idx])
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if frame % 10 == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
            down = (btn.value() == 0)
            if down and not was_down:
                idx = (idx + 1) % len(COLORS)
                leds.fill(COLORS[idx])
            was_down = down
            time.sleep_ms(50)
            frame += 1
    finally:
        leds.off()
