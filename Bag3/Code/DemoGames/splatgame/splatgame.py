"""
Splat Colors — tap a color card; every Splat turns that color; press Splats to fill the wand
"""
import time

try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated
from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
import signals
from leds import OFF, RED, GREEN, BLUE, MAGENTA, SHAPE_BULLSEYE

GAME_ICON = (SHAPE_BULLSEYE, MAGENTA)   # start signature

_EXIT_TAGS = exit_tags_excluding("splatgame")
COMMANDS = _EXIT_TAGS | {"red", "green", "blue"}
COLORS = {"red": RED, "green": GREEN, "blue": BLUE}
GOAL = 5             # presses to fill the wand
NFC_EVERY = 10
REPEAT = 20          # repeat the color about once a second
LOOP_MS = 50


def _draw(leds, color, hits):
    # One row of lights per press, filling from the bottom.
    leds.off()
    for row in range(hits):
        for col in range(5):
            leds.np[(4 - row) * 5 + col] = color
    leds.np.write()


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    frame = 0
    last_uid = None
    color = "green"
    hits = 0
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1
    lead_src, lead_at = me, 0   # another wand with a lower src keeps the color and the count

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((523, 60), (392, 60), (784, 160)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    enow.broadcast({"type": "splatgame", "from": "wand", "e": "color", "c": color, "src": me})
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            following = lead_src < me and time.ticks_diff(time.ticks_ms(), lead_at) < 2000
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "splatgame" and data.get("from") == "splat"
                    and data.get("e") == "press"):
                hits += 1
                _draw(leds, COLORS[color], hits)
                buz.beep(880, 60)
                if hits >= GOAL and not following:
                    enow.broadcast({"type": "splatgame", "from": "wand", "e": "win", "src": me})
                    signals.win(leds, buz)
                    hits = 0
                    leds.off()
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "splatgame" and data.get("from") == "wand"):
                s = data.get("src", 0)
                if s and s < me:
                    lead_src, lead_at = s, time.ticks_ms()
                if data.get("e") == "color" and data.get("c") in COLORS and data.get("c") != color:
                    color = data.get("c")       # a card tapped on any wand sets the color
                    hits = 0
                    _draw(leds, COLORS[color], hits)
                elif data.get("e") == "win":
                    signals.win(leds, buz)
                    hits = 0
                    leds.off()

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if uid is None:
                    last_uid = None
                elif cmd in COLORS and uid != last_uid:
                    last_uid = uid
                    color = cmd
                    hits = 0
                    leds.flash_color(COLORS[color], times=1, on_ms=150, off_ms=50)
                    _draw(leds, COLORS[color], hits)
                    buz.confirm()
                    enow.broadcast({"type": "splatgame", "from": "wand", "e": "color",
                                    "c": color, "src": me})

            if frame % REPEAT == 0 and not following:
                enow.broadcast({"type": "splatgame", "from": "wand", "e": "color", "c": color, "src": me})

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
