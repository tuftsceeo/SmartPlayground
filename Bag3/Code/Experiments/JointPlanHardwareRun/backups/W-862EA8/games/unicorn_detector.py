"""
Unicorn Detector -- hider hides a wand, seeker follows the glow to find it
"""
import time
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import (OFF, GREEN, PURPLE, PINK, SHAPE_STAR, SHAPE_CENTER,
                  SHAPE_INNER_3x3, SHAPE_BULLSEYE, SHAPE_GHOST)
import signals

GAME_ICON = (SHAPE_STAR, PINK)

_EXIT_TAGS = exit_tags_excluding("unicorn_detector")
COMMANDS = _EXIT_TAGS | {"hider", "seeker"}
NFC_EVERY = 10
LOOP_MS = 50
PING_MS = 1000
WINDOW_MS = 3000
HOLD_MS = 1500
ALL = tuple(range(25))
SHAPES = (SHAPE_CENTER, SHAPE_INNER_3x3, ALL)   # 1, 9, 25 lights
T = "unicorn_detector"


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    motor = Pin(21, Pin.OUT, value=0)
    armed = (btn.value() == 1)
    role = "seeker"
    replies = []
    last_ping = time.ticks_ms()
    last_tick = last_ping
    ignore_until = 0
    hold_at = None
    frame = 0

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((392, 80), (523, 80), (659, 80), (1047, 150)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        while True:
            now = time.ticks_ms()
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == T):
                frm = data.get("from")
                e = data.get("e")
                if role == "hider" and frm == "seeker" and e == "ping":
                    enow.broadcast({"type": T, "from": "hider", "e": "here"})
                    leds.show_shape(SHAPE_GHOST, PURPLE)
                    buz.tick()
                    time.sleep_ms(120)
                    leds.off()
                elif (role == "seeker" and frm == "hider"
                        and time.ticks_diff(now, ignore_until) > 0):
                    if e == "here":
                        replies.append(now)
                    elif e == "found":
                        motor.value(1)
                        time.sleep_ms(300)
                        motor.value(0)
                        signals.win(leds, buz)
                        leds.off()
                        replies = []
                        ignore_until = time.ticks_add(time.ticks_ms(), 2500)

            if frame % NFC_EVERY == 0:
                cmd, _uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if cmd in ("hider", "seeker") and cmd != role:
                    role = cmd
                    replies = []
                    hold_at = None
                    shape = SHAPE_GHOST if role == "hider" else SHAPE_BULLSEYE
                    leds.show_shape(shape, PURPLE)
                    buz.confirm()
                    time.sleep_ms(700)
                    leds.off()

            down = (btn.value() == 0)
            if not down:
                armed = True
            if role == "hider":
                if down and armed:
                    if hold_at is None:
                        hold_at = now
                    held = time.ticks_diff(now, hold_at)
                    n = min(25, held * 25 // HOLD_MS)
                    for i in range(25):
                        leds.np[i] = GREEN if i < n else OFF
                    leds.np.write()
                    if held >= HOLD_MS:
                        for _ in range(3):
                            enow.broadcast({"type": T, "from": "hider", "e": "found"})
                            time.sleep_ms(60)
                        signals.win(leds, buz)
                        leds.off()
                        hold_at = None
                        armed = False
                elif hold_at is not None:
                    hold_at = None
                    leds.off()
            else:
                if time.ticks_diff(now, last_ping) >= PING_MS:
                    enow.broadcast({"type": T, "from": "seeker", "e": "ping"})
                    last_ping = now
                replies = [t for t in replies
                           if time.ticks_diff(now, t) < WINDOW_MS]
                n = len(replies)
                lvl = 0 if n == 0 else (1 if n < 3 else 2)
                f = frame // 2 if lvl == 0 else frame * lvl
                leds.breathe_shape(SHAPES[lvl], PURPLE, f)
                gap = 0 if lvl == 0 else (1000 if lvl == 1 else 500)
                if gap and time.ticks_diff(now, last_tick) >= gap:
                    buz.tick()
                    last_tick = now

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        motor.value(0)
        leds.off()