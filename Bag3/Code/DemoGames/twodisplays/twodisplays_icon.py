"""
Day and Night — one display tells the day story, the other the night story
"""
import time

from display_tags import exit_tags_excluding
import icon_store
import shapes

GAME_ICON = (shapes.SHAPE_MOON, (110, 120, 0))   # SHAPE_MOON, YELLOW
_EXIT_TAGS = exit_tags_excluding("twodisplays")
COMMANDS = _EXIT_TAGS

STORY = {
    "day": ("sun", "chicken", "flower", "butterfly"),
    "night": ("moon", "owl", "bat", "star"),
}
REST_INTENSITY = 0.05
IDLE_INTENSITY = 0.12
ACTIVE_INTENSITY = 0.30
HERE_EVERY = 25      # say "I am here" about once a second
NFC_EVERY = 12
LOOP_MS = 40


def _show(panel, name, intensity):
    panel.set_intensity(intensity)
    icon_store.read_icon(name, into=panel.src)
    panel.draw_bytes(panel.src)


def play(nfc, panel, enow):
    frame = 0
    me = None          # this display's MAC, learned from the other display's echo
    other = None       # the other display's MAC
    side = "day"       # until both displays know each other, everyone is "day"
    step = 0           # which picture of the story is showing
    picks = {}         # wand MAC -> its newest pick number, to skip repeats
    try:
        panel.set_intensity(ACTIVE_INTENSITY)
        shapes.draw_shape(panel, GAME_ICON[0], GAME_ICON[1])
        time.sleep_ms(1000)
        _show(panel, STORY[side][0], IDLE_INTENSITY)
        while True:
            frame += 1

            msg_type, data, mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "twodisplays"):
                e = data.get("e")
                if data.get("from") == "icon" and e == "here":
                    if other is None:
                        other = mac
                    if mac == other:
                        enow.broadcast({"type": "twodisplays", "from": "icon", "e": "seen",
                                        "m": mac})
                elif data.get("from") == "icon" and e == "seen" and mac == other:
                    me = data.get("m")
                elif (data.get("from") == "wand" and e == "pick"
                        and data.get("k") != picks.get(mac)):
                    picks[mac] = data.get("k")
                    if data.get("side") == side:
                        step = (step + 1) % len(STORY[side])
                        _show(panel, STORY[side][step], ACTIVE_INTENSITY)
                    else:
                        _show(panel, STORY[side][step], REST_INTENSITY)

            if me is not None and other is not None:
                new_side = "day" if str(me).upper() < str(other).upper() else "night"
                if new_side != side:
                    side = new_side
                    step = 0
                    _show(panel, STORY[side][0], IDLE_INTENSITY)

            if frame % HERE_EVERY == 0:
                enow.broadcast({"type": "twodisplays", "from": "icon", "e": "here"})

            if nfc is not None and frame % NFC_EVERY == 0:
                cmd, _uid = nfc.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            time.sleep_ms(LOOP_MS)
    finally:
        panel.clear()
