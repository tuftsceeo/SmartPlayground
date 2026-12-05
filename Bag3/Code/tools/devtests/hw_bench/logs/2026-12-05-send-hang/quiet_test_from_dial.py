"""
Quiet Test — the wand stays green; the button makes it flash blue once. No sounds.
"""
import time
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import OFF, GREEN, BLUE, SHAPE_MOON, INDIGO

GAME_ICON = (SHAPE_MOON, INDIGO)   # start signature

_EXIT_TAGS = exit_tags_excluding("quiet_test")
COMMANDS = _EXIT_TAGS
NFC_EVERY = 10
LOOP_MS = 50


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    btn_was_down = (btn.value() == 0)
    frame = 0

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])   # start signature, silent
    time.sleep_ms(1000)
    leds.fill(GREEN)
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            down = (btn.value() == 0)
            if down and not btn_was_down:
                leds.fill(BLUE)
                time.sleep_ms(300)
                leds.fill(GREEN)
            btn_was_down = down

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()