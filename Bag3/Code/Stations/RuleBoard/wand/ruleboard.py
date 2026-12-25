"""
Rule Board -- runs the rules a child picked on the Rule Board sliders
"""
import math
import time
from machine import Pin, PWM

import brightness
from hubtype import HUB_CONFIG
from nfc_reader import read_ndef_text, split_prefixed
from game_tags import exit_tags_excluding
from leds import (RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, WHITE, CYAN, AMBER,
                  SHAPE_CENTER, SHAPE_PLUS, SHAPE_DIAMOND, SHAPE_STAR,
                  SHAPE_HEART, SHAPE_CHECK, SHAPE_QUESTION, SHAPE_WIFI)

SLUG = "ruleboard"
HOST = ""                 # the board writes its id here when it installs this file

LOOP_MS = 20
NFC_EVERY = 10
ASK_EVERY_MS = 250
ASK_TRIES = 6
ACCEL_ALPHA = 0.15        # smoothing per 20 ms pass
LIGHT_ALPHA = 0.4         # per light reading (100 ms)
HOLD = 0.8                # a step changes this far past the last one (0.5 = no hold)
COLOR_STEPS = 12
EDGE = 0.07               # this close to an end counts as the end

# Input -> (value at the first end, at the second end, least gap when shown).
# Light has no fixed ends: see Sensors.light_ends().
ENDS = {
    "light": (None, None, 1.0),      # doublings of lux
    "tilt": (0, 90, 15),             # degrees away from lying flat, lights up
    "pitch": (-60, 60, 15),          # degrees, tip down to tip up
    "roll": (-60, 60, 15),           # degrees, leaning left to leaning right
    "button": (0, 1, 1),
    "shake": (0, 100, 15),
}
# Output -> largest value. The board holds the same table (board/rules.py).
TOP = {"number": 25, "shape": 4, "color": 5, "bright": 10, "note": 8, "volume": 10}

SHAPES = (SHAPE_CENTER, SHAPE_PLUS, SHAPE_DIAMOND, SHAPE_STAR, SHAPE_HEART)
COLORS = (RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE)
NOTES = (0, 523, 587, 659, 698, 784, 880, 988, 1047)
OPEN_SHAPE = SHAPE_QUESTION


class Rule:
    """One output driven by one input. a and b are the output at the two ends."""

    def __init__(self, r):
        self.i, self.o = r["i"], r["o"]
        self.a, self.b = int(r["a"]), int(r["b"])
        top = TOP[self.o]
        if not (0 <= self.a <= top and 0 <= self.b <= top) or r["k"] not in ("go", "if"):
            raise ValueError("rule")
        self.lo, self.hi, self.gap = ENDS[self.i]
        if r["k"] == "if":
            self.steps = 1
        elif self.o == "color":
            self.steps = COLOR_STEPS
        else:
            self.steps = abs(self.b - self.a)
        if self.a == self.b:
            self.steps = 0
        self.at = None

    def value(self, v, ends):
        """The output for input v. Holds its step until v is clearly past it."""
        lo, hi = (self.lo, self.hi) if self.lo is not None else ends
        n = self.steps
        if n and v is not None:
            f = (v - lo) / (hi - lo) if hi != lo else 0
            p = n * min(1, max(0, (f - EDGE) / (1 - 2 * EDGE)))
            if self.at is None or abs(p - self.at) > HOLD:
                self.at = int(p + 0.5)
        return self.end(self.at / n if n and self.at else 0)

    def end(self, f):
        """The output at fraction f of the way from the first end to the second."""
        if self.o == "color":
            c, d = COLORS[self.a], COLORS[self.b]
            return tuple([int(c[k] + (d[k] - c[k]) * f) for k in range(3)])
        return int(self.a + (self.b - self.a) * f + 0.5)


class Sensors:
    def __init__(self, accel, i2c, btn):
        self.accel, self.i2c, self.btn = accel, i2c, btn
        self.g = None             # smoothed (x, y, z)
        self.last = []            # last three samples
        self.shake = 0
        self.down = btn.value() == 0
        self.pressed = False      # True for the one pass a press starts
        self.als = None
        self.lux = None           # smoothed, in doublings
        self.most = None          # brightest seen lately
        self.pass_no = 0

    def read(self, light):
        self.pass_no += 1
        down = self.btn.value() == 0
        self.pressed = down and not self.down
        self.down = down
        try:
            self._motion(self.accel.read())
        except Exception:
            pass                  # keep the last value
        if light and self.pass_no % 5 == 0:
            self._light()

    def _motion(self, s):
        self.last.append(s)
        if len(self.last) > 3:
            self.last.pop(0)
        # The middle of three samples drops a single bad one.
        m = [sorted([q[k] for q in self.last])[len(self.last) // 2] for k in range(3)]
        size = math.sqrt(m[0] * m[0] + m[1] * m[1] + m[2] * m[2])
        push = min(100, max(0, (abs(size - 1) - 0.15) * 70))
        self.shake += (push - self.shake) * (0.3 if push > self.shake else 0.05)
        if self.g is None:
            self.g = m
        elif 0.6 < size < 1.4:    # a wand being shaken does not know which way is down
            self.g = [self.g[k] + (m[k] - self.g[k]) * ACCEL_ALPHA for k in range(3)]

    def _light(self):
        try:
            if self.als is None:
                from opt3002 import OPT3002
                self.als = OPT3002(self.i2c)
                self.als.init(wait=False)
                return
            v = math.log(max(0.5, self.als.lux)) / 0.6931
        except Exception:
            return
        self.lux = v if self.lux is None else self.lux + (v - self.lux) * LIGHT_ALPHA
        if self.most is None or self.lux > self.most:
            self.most = self.lux
        else:
            self.most -= 0.002    # a darker room becomes the new "bright" in time

    def light_ends(self):
        """Dark to bright for this room: four doublings below the brightest seen."""
        top = max(4, self.most or 0)
        return top - 4, top

    def get(self, name):
        if name == "light":
            return self.lux
        if name == "button":
            return 1 if self.down else 0
        if name == "shake":
            return self.shake
        if self.g is None:
            return None
        x, y, z = self.g
        size = math.sqrt(x * x + y * y + z * z) or 1
        s = {"tilt": -z, "pitch": -x, "roll": y}[name] / size
        s = min(1, max(-1, s))
        return math.degrees(math.acos(s) if name == "tilt" else math.asin(s))

    def close(self):
        if self.als is not None:
            try:
                self.als.shutdown()
            except Exception:
                pass


class Engine:
    def __init__(self, nfc, leds, accel, i2c, enow):
        self.nfc, self.leds, self.enow = nfc, leds, enow
        self.sense = Sensors(accel, i2c, Pin(HUB_CONFIG["button_pin"], Pin.IN, Pin.PULL_UP))
        self.pwm = PWM(Pin(HUB_CONFIG["buzzer_pin"]))
        self.pwm.duty_u16(0)
        self.tone = (0, 0)
        self.exits = exit_tags_excluding(SLUG)
        self.rules = {}           # output -> Rule
        self.teach = None         # Rule whose ends are being shown
        self.first = None         # the first shown end, once pressed
        self.host = HOST
        self.present = True       # the board's tag is still under the wand at launch
        self.misses = 0
        self.nonce = time.ticks_ms() & 0x3FF
        self.asking = False
        self.over = None          # (shape, color, until) shown over the rules
        self.jingle = []          # [(Hz, ms)] still to play
        self.jingle_at = 0
        self.look = None
        self.pass_no = 0
        self.ask()

    # ── the board ──

    def ask(self):
        self.nonce = (self.nonce + 1) & 0x3FF
        self.asking = True
        self.tries = 0
        self.asked_at = time.ticks_add(time.ticks_ms(), -ASK_EVERY_MS)
        self.say(SHAPE_WIFI, CYAN, ASK_EVERY_MS * (ASK_TRIES + 1), ())

    def _ask_again(self, now):
        if time.ticks_diff(now, self.asked_at) < ASK_EVERY_MS:
            return
        self.asked_at = now
        self.tries += 1
        if self.tries > ASK_TRIES:
            self.asking = False
            self.say(SHAPE_WIFI, RED, 900, ((300, 150), (220, 250)))
            return
        self.enow.broadcast({"type": "rb_ask", "h": self.host, "n": self.nonce})

    def heard(self, d):
        if (not self.asking or not isinstance(d, dict) or d.get("type") != "rb_rule"
                or d.get("n") != self.nonce or d.get("h") != self.host):
            return
        r = d.get("r")
        if r is None:             # a slider is on its open place
            self.asking = False
            self.say(OPEN_SHAPE, AMBER, 900, ((440, 100), (440, 100)))
            return
        try:
            rule = Rule(r)
        except (KeyError, ValueError, TypeError):
            return                # not a rule: the next ask gets another copy
        self.asking = False
        self.teach = None
        self.say(SHAPE_CHECK, GREEN, 500, ((784, 80), (1047, 120)))
        if r.get("t") and rule.i != "button":
            self.teach, self.first = rule, None
        else:
            self.rules[rule.o] = rule

    def tag(self, text, uid):
        """True when this tag ends the game."""
        if uid is None:
            self.misses += 1
            if self.misses > 1:
                self.present = False
            return False
        self.misses = 0
        if text in self.exits:
            return True
        if text and not self.present:
            head, slug, host = split_prefixed(text)
            if head == "getcode" and slug == SLUG:
                self.present = True
                self.host = host or HOST
                self.ask()
        return False

    # ── showing the ends ──

    def show_press(self):
        r = self.teach
        v = self.sense.get(r.i)
        if v is None:
            return
        if self.first is None:
            self.first = v
            self.say(SHAPE_CHECK, GREEN, 350, ((784, 80),))
        elif abs(v - self.first) < r.gap:
            self.say(OPEN_SHAPE, AMBER, 700, ((440, 100), (440, 100)))   # same place twice
        else:
            r.lo, r.hi = self.first, v
            self.rules[r.o] = r
            self.teach = None
            self.say(SHAPE_CHECK, GREEN, 500, ((784, 80), (1047, 120)))

    # ── lights and sound ──

    def say(self, shape, color, ms, jingle):
        self.over = (shape, color, time.ticks_add(time.ticks_ms(), ms))
        self.jingle = list(jingle)
        self.jingle_at = time.ticks_ms()

    def pixels(self, out):
        """25 colors for the outputs in `out`. Rules for number, shape, color
        and brightness share one picture."""
        n, shape = out.get("number"), out.get("shape")
        lit = SHAPES[shape] if shape is not None else range(25)
        color = out.get("color", WHITE)
        frame = [(0, 0, 0)] * 25
        if not ("number" in out or "shape" in out or "color" in out or "bright" in out):
            n = 0                 # sound only: one small light says the wand is awake
        if n is not None:         # filled from the bottom row up
            lit = sorted(lit, key=lambda p: (4 - p // 5) * 5 + p % 5)
            lit = lit[:(n * len(lit) + 24) // 25]
        if "bright" in out:
            color = dim(color, out["bright"])
        for p in lit:
            frame[p] = color
        if frame == [(0, 0, 0)] * 25:
            frame[12] = dim(WHITE, 1)
        return frame

    def draw(self, now):
        out, blink = {}, False
        if self.teach is not None:
            r = self.teach
            out[r.o] = r.end(0 if self.first is None else 1)
            blink = now % 900 > 700          # asks for a press
        else:
            for r in self.rules.values():
                v = r.value(self.sense.get(r.i), self.sense.light_ends())
                out[r.o] = v
        if self.over is not None and time.ticks_diff(self.over[2], now) <= 0:
            self.over = None
        look = (out, blink, self.over, brightness.MULTIPLIER)
        if look != self.look:     # build a picture only when it changes
            self.look = look
            if self.over is None and not blink:
                frame = self.pixels(out)
            else:
                frame = [(0, 0, 0)] * 25
                for p in self.over[0] if self.over else ():
                    frame[p] = self.over[1]
            for p in range(25):
                self.leds.np[p] = frame[p]
            self.leds.np.write()
        self.sound(out, blink, now)

    def sound(self, out, blink, now):
        while self.jingle and time.ticks_diff(now, self.jingle_at) >= self.jingle[0][1]:
            self.jingle_at = now
            self.jingle.pop(0)
        if self.jingle:
            tone = (self.jingle[0][0], 32768)
        elif blink or self.over is not None or not ("note" in out or "volume" in out):
            tone = (0, 0)
        else:
            level = out.get("volume", 10)
            hz = NOTES[out.get("note", 5)]
            tone = (hz, 32768 * level * level // 100) if hz and level else (0, 0)
        if tone != self.tone:
            if tone[0]:
                self.pwm.freq(tone[0])
            self.pwm.duty_u16(tone[1])
            self.tone = tone

    # ── one pass ──

    def step(self):
        """One pass of the loop. True when the game is over."""
        now = time.ticks_ms()
        kind, data, _mac = self.enow.poll()
        if kind in ("stop", "start_game"):
            return True
        if kind == "raw":
            self.heard(data)
        if self.asking:
            self._ask_again(now)
        used = [r.i for r in self.rules.values()]
        if self.teach is not None:
            used.append(self.teach.i)
        self.sense.read("light" in used)
        if self.teach is not None and self.sense.pressed and not self.asking:
            self.show_press()
        self.draw(now)
        self.pass_no += 1
        if self.pass_no % NFC_EVERY == 0:
            text, uid = read_ndef_text(self.nfc, timeout=60)
            return self.tag(text, uid)
        return False

    def close(self):
        self.pwm.duty_u16(0)
        self.pwm.deinit()
        self.sense.close()
        self.leds.off()


def dim(color, level):
    """color at brightness level 0-10. Level 1 is the least the LEDs can show
    here; level 10 draws no more current than plain white."""
    if level <= 0:
        return (0, 0, 0)
    big, total = max(color), sum(color)
    if not big:
        return color
    top = min(255 / big, sum(WHITE) / total)
    low = min(top, (1.2 / brightness.MULTIPLIER + 1) / big)
    k = low * (top / low) ** ((level - 1) / 9)
    return tuple([min(255, int(c * k)) for c in color])


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    game = Engine(nfc, leds, accel, i2c, enow)
    try:
        while not game.step():
            time.sleep_ms(LOOP_MS)
    finally:
        game.close()
