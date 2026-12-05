"""
Splat Piano -- wand half. The wand only shows the Splat Piano icon and
reads tags until Stop; a tapped Splat sticker is passed on by main.py
(_splat_join) so that Splat's companion joins. The notes are played by the
companions (SplatCompanions/splat_piano.py, a built-in there).
"""
import time

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import YELLOW, SHAPE_MUSIC

GAME_ICON = (SHAPE_MUSIC, YELLOW)
_EXIT_TAGS = exit_tags_excluding("splat_piano")
COMMANDS = _EXIT_TAGS
LOOP_MS = 50


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    leds.show_shape(SHAPE_MUSIC, YELLOW)
    try:
        while True:
            msg_type, _data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            cmd, _uid = reader.read_command(timeout=30)
            if cmd in _EXIT_TAGS:
                return
            if cmd:                          # a Splat tap ends with leds.off()
                leds.show_shape(SHAPE_MUSIC, YELLOW)
            time.sleep_ms(LOOP_MS)
    finally:
        leds.off()
