"""
Class Vote — tap the apple or banana card to vote once; the display counts the votes
"""
import time

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import OFF, RED, YELLOW, WHITE, LIME, SHAPE_PLUS, SHAPE_HEART, SHAPE_QUESTION

GAME_ICON = (SHAPE_PLUS, LIME)   # start signature

_EXIT_TAGS = exit_tags_excluding("vote")
COMMANDS = _EXIT_TAGS | {"apple", "banana", "newvote"}
CHOICE_COLOR = {"apple": RED, "banana": YELLOW}
NFC_EVERY = 10
REPEAT = 20          # repeat my vote about once a second
AGAIN = 6            # repeat newvote about 3 times a second until a display shows it
LOOP_MS = 50


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    frame = 0
    last_uid = None
    r = 0                # vote round
    shown_r = 0          # newest round a display has shown
    asked_r = 0          # round my newvote card started
    choice = None        # my vote this round
    shown = None

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((440, 80), (440, 80), (659, 160)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if (msg_type == "raw" and isinstance(data, dict) and data.get("type") == "vote"
                    and data.get("e") == "round"):
                mr = data.get("r", 0)
                if data.get("from") == "icon":
                    shown_r = max(shown_r, mr)
                if mr > r:
                    r = mr
                    choice = None
                    buz.info()

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if uid is None:
                    last_uid = None
                elif uid != last_uid:
                    last_uid = uid
                    if cmd in CHOICE_COLOR:
                        if choice is None:
                            choice = cmd
                            buz.confirm()
                            enow.broadcast({"type": "vote", "from": "wand", "e": "vote",
                                            "c": choice, "r": r})
                        else:
                            buz.reject()      # one vote each
                    elif cmd == "newvote":
                        r += 1
                        asked_r = r
                        choice = None
                        buz.start()
                        enow.broadcast({"type": "vote", "from": "wand", "e": "round", "r": r})

            if choice is not None and frame % REPEAT == 0:
                enow.broadcast({"type": "vote", "from": "wand", "e": "vote", "c": choice, "r": r})

            if asked_r > shown_r and frame % AGAIN == 0:
                enow.broadcast({"type": "vote", "from": "wand", "e": "round", "r": asked_r})

            if choice != shown:
                if choice is None:
                    leds.show_shape(SHAPE_QUESTION, WHITE, bg=OFF)
                else:
                    leds.show_shape(SHAPE_HEART, CHOICE_COLOR[choice], bg=OFF)
                shown = choice

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
