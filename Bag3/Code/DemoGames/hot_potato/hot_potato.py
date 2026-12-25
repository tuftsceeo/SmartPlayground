"""
Hot Potato — the leader starts each round; pass the potato; at the pop the holder plays a tune.
With several displays, only the one with the lowest src is obeyed.
"""
import time
import machine
try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import (RED, ORANGE, YELLOW, SKY, BLUE, WHITE,
                  SHAPE_FLAME, SHAPE_SNOWFLAKE, SHAPE_RAINDROP, SHAPE_STAR,
                  SHAPE_BORDER, SHAPE_HOURGLASS, SHAPE_MUSIC)

# room test: one holder = holder
GAME_ICON = (SHAPE_FLAME, ORANGE)

_EXIT_TAGS = exit_tags_excluding("hot_potato")
COMMANDS = _EXIT_TAGS | {"leader"}
NFC_EVERY = 10
LOOP_MS = 50
HOLD_FRAMES = 20
LEAD_MS = 4000          # obey the lowest display src heard this recently
AGAIN = 4               # repeat "pass" and "go" this often (frames) until a display acts

HEAT_SHAPES = (SHAPE_SNOWFLAKE, SHAPE_RAINDROP, SHAPE_FLAME)
HEAT_COLORS = (SKY, BLUE, ORANGE)
TUNE = ((523, 120), (659, 120), (784, 120), (659, 120), (784, 120), (1047, 300))


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    motor = Pin(21, Pin.OUT, value=0)
    btn_was_down = (btn.value() == 0)
    frame = 0
    myid = int.from_bytes(get_unique_id()[-3:], "big") + 1
    leader = False
    holder = False
    stage = 0
    ph = 0              # 0 waiting for wands, 1 waiting for leader, 2 playing, 3 pop
    last_state = time.ticks_add(time.ticks_ms(), -10000)
    passed_until = 0
    ask = None          # "pass" or "go" until a display acts on it
    ask_until = 0
    boom_r = -1
    shown = None
    held = 0
    filling = False
    lead = 0            # src of the display we obey
    lead_at = time.ticks_add(time.ticks_ms(), -LEAD_MS)

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((440, 80), (587, 80), (880, 120)):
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
                    and data.get("type") == "hot_potato"):
                e = data.get("e")
                src = data.get("src", 0)
                if e in ("s", "boom"):
                    if src <= lead or time.ticks_diff(now, lead_at) >= LEAD_MS:
                        lead = src
                        lead_at = now
                    else:
                        e = None            # another display: ignore it
                if e == "s":
                    last_state = now
                    if data.get("h") != myid:
                        passed_until = now      # the pass went through
                    holder = (data.get("h") == myid
                              and time.ticks_diff(now, passed_until) >= 0)
                    stage = min(2, data.get("t", 0))
                    ph = data.get("p", 0)
                    if ((ask == "pass" and (ph != 2 or data.get("h") != myid))
                            or (ask == "go" and ph != 1)):
                        ask = None          # a display acted on it
                elif e == "boom" and data.get("r") != boom_r:
                    boom_r = data.get("r")
                    if data.get("h") == myid:
                        holder = False
                        leds.show_shape(SHAPE_MUSIC, YELLOW)
                        motor.value(1)
                        time.sleep_ms(300)
                        motor.value(0)
                        for f, ms in TUNE:
                            buz.beep(f, ms)
                        leds.off()
                    shown = None

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if cmd == "leader" and not leader:
                    leader = True
                    shown = None
                    buz.confirm()
                    motor.value(1)
                    time.sleep_ms(100)
                    motor.value(0)

            down = (btn.value() == 0)
            if down and not btn_was_down and holder and ph == 2:
                enow.broadcast({"type": "hot_potato", "e": "pass", "id": myid})
                ask = "pass"
                ask_until = time.ticks_add(now, 2000)
                holder = False
                passed_until = time.ticks_add(now, 2000)
                shown = None
                motor.value(1)
                time.sleep_ms(80)
                motor.value(0)
                buz.tick()
            if down and leader and ph == 1 and held >= 0:
                held += 1
                filling = True
                for i in range(held * 25 // HOLD_FRAMES):
                    leds.np[i] = YELLOW
                leds.np.write()
                if held >= HOLD_FRAMES:
                    enow.broadcast({"type": "hot_potato", "e": "go", "id": myid})
                    ask = "go"
                    ask_until = time.ticks_add(now, 2000)
                    buz.start()
                    held = -1
                    filling = False
                    shown = None
            if not down:
                held = 0
                if filling:
                    filling = False
                    shown = None
            btn_was_down = down

            if frame % 10 == 0:
                enow.broadcast({"type": "hot_potato", "e": "here", "id": myid})
            elif ask and frame % AGAIN == 0:
                if time.ticks_diff(ask_until, now) > 0:
                    enow.broadcast({"type": "hot_potato", "e": ask, "id": myid})
                else:
                    ask = None

            if not filling:
                if time.ticks_diff(now, last_state) > 5000 or ph == 0:
                    if shown != "wait":
                        leds.show_shape(SHAPE_HOURGLASS, WHITE)
                        shown = "wait"
                elif holder and ph == 2:
                    leds.breathe_shape(HEAT_SHAPES[stage], HEAT_COLORS[stage], frame)
                    shown = "hold"
                elif leader:
                    if shown != "lead":
                        leds.show_shape(SHAPE_STAR, YELLOW)
                        shown = "lead"
                elif shown != "calm":
                    leds.show_shape(SHAPE_BORDER, SKY)
                    shown = "calm"

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        motor.value(0)
        leds.off()