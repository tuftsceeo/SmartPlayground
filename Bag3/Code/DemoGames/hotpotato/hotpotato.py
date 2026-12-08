"""
Hot Potato — pass the potato card from wand to wand; it gets hotter each pass
"""
import time
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
import signals
from leds import OFF, YELLOW, ORANGE, RED, SKY, SHAPE_FLAME, SHAPE_HAND

GAME_ICON = (SHAPE_FLAME, ORANGE)   # start signature

_EXIT_TAGS = exit_tags_excluding("hotpotato")
COMMANDS = _EXIT_TAGS | {"potato"}
NFC_EVERY = 10
LOOP_MS = 50
COOKED = 8          # passes until the potato is cooked
REPEAT = 20         # holder repeats its state about once a second


def _heat(n):
    if n < 3:
        return YELLOW
    if n < 6:
        return ORANGE
    return RED


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    motor = Pin(21, Pin.OUT, value=0)
    frame = 0
    n = 0               # passes so far this round
    r = 0               # round number: goes up each time the potato is cooked
    holding = False
    last_uid = None
    shown = None

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((392, 70), (330, 70), (523, 140)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        while True:
            cooked = False
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "hotpotato"):
                m = data.get("n", 0)
                mr = data.get("r", 0)
                if data.get("e") == "got" and (mr > r or (mr == r and m > n)):
                    if holding:
                        holding = False
                        buz.beep(660, 60)
                        buz.beep(440, 90)
                    r = mr
                    n = m
                    if n >= COOKED:
                        cooked = True

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if uid is None:
                    last_uid = None
                elif cmd == "potato" and uid != last_uid:
                    last_uid = uid
                    if not holding:
                        holding = True
                        n += 1
                        enow.broadcast({"type": "hotpotato", "e": "got", "n": n, "r": r})
                        motor.value(1)
                        buz.beep(523, 60)
                        buz.beep(784, 120)
                        motor.value(0)
                        if n >= COOKED:
                            cooked = True

            if cooked:
                signals.win(leds, buz)
                n = 0
                r += 1
                holding = False
                shown = None

            if holding and frame % REPEAT == 0:
                enow.broadcast({"type": "hotpotato", "e": "got", "n": n, "r": r})

            want = ("hold", n) if holding else ("wait", 0)
            if want != shown:
                if holding:
                    leds.show_shape(SHAPE_FLAME, _heat(n), bg=OFF)
                else:
                    leds.show_shape(SHAPE_HAND, SKY, bg=OFF)
                shown = want

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        motor.value(0)
        leds.off()
