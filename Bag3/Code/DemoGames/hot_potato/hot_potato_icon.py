"""
Hot Potato — the big screen picks the holder and shows snowflake, water drop, flame, then sparkles.
Several displays may run it: the one with the lowest src decides, the others
copy its screen (the wands obey only that display).
"""
import time
import random
import machine
try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated

from display_tags import exit_tags_excluding
import icon_store

GAME_ICON_NAME = "flame"
_EXIT_TAGS = exit_tags_excluding("hot_potato")
COMMANDS = _EXIT_TAGS

CALM = 0.15
BIG = 0.30
NFC_EVERY = 12
LOOP_MS = 40
STAGE_ICONS = ("snowflake", "water_drop", "flame")
STAGE_LEVELS = (0.15, 0.15, 0.25)
LEAD_MS = 4000          # another display heard this recently decides; we copy it
PHASES = ("wait", "idle", "play", "boom")


def _icon(panel, name, level):
    panel.set_intensity(level)
    icon_store.read_icon(name, into=panel.src)
    panel.draw_bytes(panel.src)


def play(nfc, panel, enow):
    frame = 0
    seen = {}
    holder = 0
    phase = "wait"          # wait, idle, play, boom
    rnd = 0
    t = 0
    start = 0
    dur = 30000
    boom_end = 0
    last_send = 0
    shown = None
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1
    follow = True           # copy the display in charge; at the start, listen for one
    try:
        _icon(panel, GAME_ICON_NAME, BIG)
        time.sleep_ms(1000)
        lead_at = time.ticks_add(time.ticks_ms(), 500 - LEAD_MS)   # listen for half a second
        while True:
            frame += 1
            now = time.ticks_ms()

            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            changed = False
            go = False
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "hot_potato"):
                e = data.get("e")
                wid = data.get("id")
                if e == "here" and wid:
                    seen[wid] = now
                elif e == "go":
                    go = True
                elif e in ("s", "boom") and (follow or data.get("src", 0) < me):
                    lead_at = now                   # that display decides
                    if e == "s":
                        phase = PHASES[min(3, data.get("p", 0))]
                        t = min(2, data.get("t", 0))
                        holder = data.get("h", 0)
                    else:
                        rnd = max(rnd, data.get("r", 0))
                        phase = "boom"
                elif e == "pass" and phase == "play" and wid == holder:
                    seen[wid] = now
                    others = [i for i in seen if i != holder]
                    if others:
                        holder = random.choice(others)
                        changed = True

            for i in list(seen):
                if time.ticks_diff(now, seen[i]) > 5000:
                    del seen[i]

            if time.ticks_diff(now, lead_at) < LEAD_MS:
                follow = True               # copy the other display; decide nothing
            elif follow:
                follow = False              # it went quiet: take over from here
                start = now
                dur = random.randint(20000, 40000)
                t = 0
                boom_end = time.ticks_add(now, 2500)
                changed = True
            if follow:
                pass
            elif phase != "boom":
                if len(seen) < 2:
                    if phase != "wait":
                        phase = "wait"
                        holder = 0
                        changed = True
                elif phase == "wait":
                    phase = "idle"
                    changed = True
                elif phase == "idle" and go:
                    phase = "play"
                    holder = random.choice(list(seen))
                    start = now
                    dur = random.randint(20000, 40000)
                    t = 0
                    changed = True
                elif phase == "play" and holder not in seen:
                    holder = random.choice(list(seen))
                    changed = True

            if follow:
                pass
            elif phase == "play":
                el = time.ticks_diff(now, start)
                t = min(2, el * 3 // dur)
                if el >= dur:
                    rnd += 1
                    phase = "boom"
                    boom_end = time.ticks_add(now, 2500)
                    enow.broadcast({"type": "hot_potato", "e": "boom",
                                    "h": holder, "r": rnd, "src": me})
                    changed = True
            elif phase == "boom":
                if frame % 12 == 0:
                    enow.broadcast({"type": "hot_potato", "e": "boom",
                                    "h": holder, "r": rnd, "src": me})
                if time.ticks_diff(now, boom_end) >= 0:
                    phase = "idle"
                    holder = 0
                    changed = True

            if not follow and (changed or time.ticks_diff(now, last_send) > 400):
                last_send = now
                p = 0
                if phase == "idle":
                    p = 1
                elif phase == "play":
                    p = 2
                elif phase == "boom":
                    p = 3
                enow.broadcast({"type": "hot_potato", "e": "s",
                                "h": holder if phase == "play" else 0,
                                "t": t, "p": p, "src": me})

            key = (phase, t)
            if key != shown:
                shown = key
                if phase == "wait":
                    _icon(panel, "hourglass", CALM)
                elif phase == "idle":
                    _icon(panel, "green_flag", CALM)
                elif phase == "boom":
                    _icon(panel, "sparkles", BIG)
                else:
                    _icon(panel, STAGE_ICONS[t], STAGE_LEVELS[t])

            if nfc is not None and frame % NFC_EVERY == 0:
                cmd, _uid = nfc.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            time.sleep_ms(LOOP_MS)
    finally:
        panel.clear()