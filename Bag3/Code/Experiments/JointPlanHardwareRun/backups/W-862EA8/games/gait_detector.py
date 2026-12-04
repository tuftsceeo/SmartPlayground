"""
Gait Detector -- walk with the wand; faster walking fills more lights and raises the sound
"""
import time
import math
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import GREEN, SKY, SHAPE_ARROW_R
import signals

GAME_ICON = (SHAPE_ARROW_R, SKY)

_EXIT_TAGS = exit_tags_excluding("gait_detector")
COMMANDS = _EXIT_TAGS
NFC_EVERY = 10
LOOP_MS = 50
FULL_AT = 0.4      # smoothed movement that fills every light
MSG = "gait_detector"


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    motor = Pin(21, Pin.OUT, value=0)
    frame = 0
    smooth = 0.0
    shown = -1
    sent = -1

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((392, 80), (523, 80), (659, 80), (784, 150)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        while True:
            msg_type, _data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return

            if frame % NFC_EVERY == 0:
                cmd, _uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            if accel:
                x, y, z = accel.read()
                dev = abs(math.sqrt(x * x + y * y + z * z) - 1.0)
                smooth = smooth * 0.8 + dev * 0.2

            n = int(smooth / FULL_AT * 25)
            if n > 25:
                n = 25

            if n != shown:
                if n == 0:
                    leds.off()
                else:
                    leds.show_pattern({GREEN: tuple(range(25 - n, 25))})
                shown = n

            if frame % 4 == 0 and (n != sent or frame % 20 == 0):
                enow.broadcast({"type": MSG, "from": "wand", "e": "lvl", "lvl": n})
                sent = n

            if frame % 6 == 0:
                buz.beep(150 + n * 30, 30)

            if n >= 25:
                enow.broadcast({"type": MSG, "from": "wand", "e": "win"})
                motor.value(1)
                signals.win(leds, buz)
                motor.value(0)
                smooth = 0.0
                shown = -1
                sent = -1
                leds.off()
                time.sleep_ms(500)
                enow.broadcast({"type": MSG, "from": "wand", "e": "lvl", "lvl": 0})

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        motor.value(0)
        leds.off()