"""
Class Vote — the display counts apple and banana votes as two bars
"""
import time

try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated
from display_tags import exit_tags_excluding
import draw16
import shapes

GAME_ICON = (shapes.SHAPE_PLUS, (50, 210, 0))   # SHAPE_PLUS, LIME
_EXIT_TAGS = exit_tags_excluding("vote")
COMMANDS = _EXIT_TAGS

APPLE = (255, 0, 0)
BANANA = (255, 150, 0)
EMPTY = (80, 110, 65)
BAR_TOP = 6          # bars fill rows 6..15: one row per vote, up to 10
INTENSITY = 0.15
SAY_MS = 500         # the display in charge repeats the round this often
LEAD_MS = 4000       # quiet this long (8 repeats missed): another display takes over
NFC_EVERY = 12
LOOP_MS = 40


def _draw(panel, apple, banana):
    src = panel.src
    draw16.clear(src)
    draw16.number(src, apple, 0, 1, color=APPLE)
    draw16.number(src, banana, 0, 9, color=BANANA)
    for row in range(BAR_TOP, 16):
        level = 16 - row          # 1 at the bottom row
        draw16.rect(src, row, 1, row, 6, APPLE if apple >= level else EMPTY)
        draw16.rect(src, row, 9, row, 14, BANANA if banana >= level else EMPTY)
    panel.set_intensity(INTENSITY)
    draw16.show(panel)


def play(nfc, panel, enow):
    frame = 0
    r = 0
    votes = {}         # wand MAC -> "apple" / "banana", one vote per wand
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1
    said_at = 0
    try:
        panel.set_intensity(0.30)
        shapes.draw_shape(panel, GAME_ICON[0], GAME_ICON[1])
        time.sleep_ms(1000)
        _draw(panel, 0, 0)
        # Listen for half a second, then take charge unless another display is.
        in_charge = False
        lead_at = time.ticks_add(time.ticks_ms(), 500 - LEAD_MS)
        while True:
            frame += 1
            now = time.ticks_ms()

            msg_type, data, mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if msg_type == "raw" and isinstance(data, dict) and data.get("type") == "vote":
                e = data.get("e")
                mr = data.get("r", 0)
                s = data.get("src", 0)
                if s and (s < me or not in_charge):
                    lead_at = now            # that display is in charge
                changed = False
                if mr > r:
                    r = mr
                    votes = {}
                    changed = True
                if (e == "vote" and mr == r and mac not in votes
                        and data.get("c") in ("apple", "banana")):
                    votes[mac] = data.get("c")
                    changed = True
                if changed:
                    apple = 0
                    for c in votes.values():
                        if c == "apple":
                            apple += 1
                    _draw(panel, apple, len(votes) - apple)

            in_charge = time.ticks_diff(now, lead_at) >= LEAD_MS
            if in_charge and time.ticks_diff(now, said_at) >= SAY_MS:
                said_at = now
                enow.broadcast({"type": "vote", "from": "icon", "e": "round", "r": r, "src": me})

            if nfc is not None and frame % NFC_EVERY == 0:
                cmd, _uid = nfc.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            time.sleep_ms(LOOP_MS)
    finally:
        panel.clear()
