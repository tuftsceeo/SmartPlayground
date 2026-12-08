"""
Color Match — shake to send the wand's color to the Splat
"""
import time
import math
import random
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
import signals
from leds import RED, BLUE, YELLOW, PURPLE, SKY, SHAPE_RAINDROP, SHAPE_HEART, SHAPE_CIRCLE, SHAPE_STAR, SHAPE_TRIANGLE

GAME_ICON = (SHAPE_RAINDROP, SKY)

_EXIT_TAGS = exit_tags_excluding("color_match")
COMMANDS = _EXIT_TAGS
NFC_EVERY = 10
LOOP_MS = 50

CHOICES = (
    (SHAPE_HEART, RED, "turnred"),
    (SHAPE_CIRCLE, BLUE, "turnblue"),
    (SHAPE_STAR, YELLOW, "turnyellow"),
    (SHAPE_TRIANGLE, PURPLE, "turnpurple"),
)


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    motor = Pin(21, Pin.OUT, value=0)
    frame = 0
    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((392, 80), (523, 80), (659, 120)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    cur = random.choice(CHOICES)
    sent = False
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if (sent and msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "color_match"
                    and data.get("e") == "press"):
                signals.win(leds, buz)
                cur = random.choice(CHOICES)
                sent = False

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            if not sent:
                leds.show_shape(cur[0], cur[1])
                if accel:
                    x, y, z = accel.read()
                    if math.sqrt(x * x + y * y + z * z) > 1.4:
                        enow.broadcast({"type": "color_match", "from": "wand",
                                        "e": "send", "c": cur[2]})
                        motor.value(1)
                        time.sleep_ms(200)
                        motor.value(0)
                        buz.confirm()
                        sent = True
            else:
                leds.breathe_shape(cur[0], cur[1], frame)

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        motor.value(0)
        leds.off()