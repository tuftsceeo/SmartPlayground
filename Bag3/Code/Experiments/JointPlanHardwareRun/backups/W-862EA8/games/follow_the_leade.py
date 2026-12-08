"""
Follow the Leader -- leader makes a pattern, copier repeats it, then they swap
"""
import time
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import BLUE, YELLOW, GREEN, PURPLE, WHITE, CYAN, TEAL
from leds import SHAPE_SPIRAL, SHAPE_CIRCLE, SHAPE_TRIANGLE
from leds import SHAPE_ARROW_L, SHAPE_ARROW_R, SHAPE_POINTER, SHAPE_HAND
import signals

GAME_ICON = (SHAPE_SPIRAL, TEAL)
SPLAT_HOST = True
SPLATS_MIN = 2
SPLATS_MAX = 2
PLAYERS_MIN = 2
_EXIT_TAGS = exit_tags_excluding("follow_the_leader")
COMMANDS = _EXIT_TAGS
NFC_EVERY, LOOP_MS = 10, 20

# step: (Splat color, wand color, wand shape, Splat note, wand Hz)
# 0 and 1 are the Splats, 2 is tilt left side down, 3 is tilt right side down
TABLE = (
    ("turnblue", BLUE, SHAPE_CIRCLE, "note_c", 523),
    ("turnyellow", YELLOW, SHAPE_TRIANGLE, "note_e", 659),
    ("", GREEN, SHAPE_ARROW_L, "", 392),
    ("", PURPLE, SHAPE_ARROW_R, "", 784),
)
START_LEN, MAX_LEN, IDLE_MS = 2, 8, 25000


def _show(leds, buz, s):
    c = TABLE[s]
    leds.show_shape(c[2], c[1])
    if buz:
        buz.beep(c[4], 200)
    time.sleep_ms(250)
    leds.off()


def _draw_role(leds, role):
    if role == "L":
        leds.show_shape(SHAPE_POINTER, WHITE)
    elif role == "C":
        leds.show_shape(SHAPE_HAND, CYAN)
    else:
        leds.off()


def _present(net, leds, s):
    net.send(None, {"s": s})
    if s < 2:
        sp = net.splat(s)
        sp.play([TABLE[s][0], TABLE[s][3]])
        sp.color(TABLE[s][0])
    _show(leds, None, s)


def _roles(net, pl, lead):
    net.send(pl[lead], {"r": "L"})
    net.send(pl[1 - lead], {"r": "C"})


def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
    if net is None:
        return
    reader = NfcReader(nfc, COMMANDS)
    motor = Pin(21, Pin.OUT, value=0)
    frame, role, armed = 0, None, False
    pl = net.players
    lead, length, phase, pat, pos = 0, START_LEN, "rec", [], 0
    scores = [0] * len(net.wands)
    lost = set()
    at = time.ticks_ms()

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((440, 80), (587, 80), (880, 120)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        if net.is_host:
            for i in range(2):
                net.splat(i).color(TABLE[i][0])
        while True:
            if frame % NFC_EVERY == 0:
                cmd, _uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
            ev = net.poll()
            if ev == ("end",) or ev == ("leader_lost",):
                return

            if net.is_host:
                step = None
                if ev:
                    k = ev[0]
                    if k in ("splat_lost", "wand_lost"):
                        lost.add((k, ev[1]))
                    elif k in ("splat_back", "wand_back"):
                        lost.discard((k[:-4] + "lost", ev[1]))
                    elif k == "press" and ev[1] < 2:
                        step = ev[1]
                    elif (k == "msg" and "m" in ev[2]
                          and ev[1] == pl[lead if phase == "rec" else 1 - lead]):
                        step = ev[2]["m"]
                if lost:
                    step = None          # paused until everyone is back
                    at = time.ticks_ms()
                if frame % 100 == 0:
                    _roles(net, pl, lead)
                cp = pl[1 - lead]
                if step is not None:
                    at = time.ticks_ms()
                    _present(net, leds, step)
                    if phase == "rec":
                        pat.append(step)
                        if len(pat) >= length:
                            phase, pos = "copy", 0
                            time.sleep_ms(500)
                            net.send(cp, {"t": 1})
                    elif step == pat[pos]:
                        pos += 1
                        net.send(cp, {"ok": 1})
                        if pos == len(pat):
                            scores[cp] += 1
                            net.send(cp, {"pt": scores[cp]})
                            time.sleep_ms(2200)
                            lead = 1 - lead
                            length = min(length + 1, MAX_LEN)
                            pat, phase = [], "rec"
                            _roles(net, pl, lead)
                    else:
                        net.send(cp, {"no": 1})
                        time.sleep_ms(900)
                        pos = 0
                        for s in pat:
                            _present(net, leds, s)
                            time.sleep_ms(300)
                        net.send(cp, {"t": 1})
                    at = time.ticks_ms()
                elif time.ticks_diff(time.ticks_ms(), at) > IDLE_MS:
                    pat, phase, pos = [], "rec", 0
                    at = time.ticks_ms()
                    _roles(net, pl, lead)
            else:
                if ev and ev[0] == "msg":
                    d = ev[2]
                    if "r" in d:
                        role = d["r"]
                        _draw_role(leds, role)
                    elif "s" in d:
                        _show(leds, buz, d["s"])
                        _draw_role(leds, role)
                    elif "t" in d:
                        signals.turn(leds, buz)
                        _draw_role(leds, role)
                    elif "ok" in d:
                        signals.right(leds, buz)
                        _draw_role(leds, role)
                    elif "no" in d:
                        signals.wrong(leds, buz)
                        motor.value(1)
                        time.sleep_ms(250)
                        motor.value(0)
                        _draw_role(leds, role)
                    elif "pt" in d:
                        n = min(d["pt"], 25)
                        leds.show_pattern({YELLOW: tuple(range(n))})
                        buz.celebrate()
                        time.sleep_ms(1500)
                        _draw_role(leds, role)
                if accel:
                    y = accel.read()[1]
                    if abs(y) < 0.3:
                        armed = True
                    elif armed and y < -0.5:
                        armed = False
                        net.send(0, {"m": 2})
                    elif armed and y > 0.5:
                        armed = False
                        net.send(0, {"m": 3})
            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
        motor.value(0)