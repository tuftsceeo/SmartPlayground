"""
Day and Night — tap the day or night card; that display tells its story
"""
import time

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import OFF, YELLOW, BLUE, SHAPE_MOON, SHAPE_STAR

GAME_ICON = (SHAPE_MOON, YELLOW)   # start signature

_EXIT_TAGS = exit_tags_excluding("twodisplays")
COMMANDS = _EXIT_TAGS | {"day", "night"}
NFC_EVERY = 10
LOOP_MS = 50


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    frame = 0
    last_uid = None

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((330, 90), (523, 90), (440, 140)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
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
                if uid is None:
                    last_uid = None
                elif cmd in ("day", "night") and uid != last_uid:
                    last_uid = uid
                    enow.broadcast({"type": "twodisplays", "from": "wand", "e": "pick",
                                    "side": cmd})
                    if cmd == "day":
                        leds.show_shape(SHAPE_STAR, YELLOW, bg=OFF)
                        buz.beep(784, 80)
                        buz.beep(1047, 120)
                    else:
                        leds.show_shape(SHAPE_MOON, BLUE, bg=OFF)
                        buz.beep(392, 80)
                        buz.beep(262, 120)

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
