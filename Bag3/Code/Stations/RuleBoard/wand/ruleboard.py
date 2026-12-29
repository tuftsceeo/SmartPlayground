"""
Rule Board -- runs the rules a child picked on the Rule Board sliders
"""
import math
import time
from machine import Pin, PWM

import brightness
import leds as led_art
from hubtype import HUB_CONFIG
from nfc_reader import read_ndef_text, split_prefixed
from game_tags import exit_tags_excluding
from leds import (RED, ORANGE, YELLOW, GREEN, BLUE, WHITE, CYAN, AMBER,
                  SHAPE_CHECK, SHAPE_QUESTION, SHAPE_WIFI)

SLUG = "ruleboard"
# The board writes its own settings over these three when it installs this file.
HOST = ""
COUNT_OR_NUMBER = "newest"
FACES = ("face up", "upright", "right side up", "upside down", "left side up", "face down")

LOOP_MS = 20
NFC_EVERY = 10
ASK_EVERY_MS = 250
ASK_TRIES = 6
ACCEL_ALPHA = 0.15        # smoothing per 20 ms pass
LIGHT_ALPHA = 0.4         # per light reading (100 ms)
STEPS = 10
HOLD = 0.8                # a step changes this far past the last one (0.5 = no hold)
EDGE = 0.07               # this close to an end counts as the end
FACE_HOLD = 0.25          # g: a new side must win by this much

# Input -> (least, largest) value an end can have. Motion inputs follow one
# axis each: 0 is -1 g and 10 is +1 g. Light: 0 dark to 10 bright, for this room.
RANGE = {"pitch": (0, 10), "yaw": (0, 10), "roll": (0, 10), "light": (0, 10),
         "side": (1, 6), "button": (0, 1)}
AXIS = {"roll": 0, "yaw": 1, "pitch": 2}
# Side up -> (axis, sign of that axis then)
UP = {"face up": (2, -1), "face down": (2, 1), "right side up": (1, -1),
      "left side up": (1, 1), "upright": (0, -1), "upside down": (0, 1)}
# Output -> largest value. The board's choices (board/config.py) stay within it.
TOP = {"volume": 10, "tone": 10, "color": 6, "bright": 10, "count": 25, "number": 9}

COLORS = (RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, (100, 0, 200))
NOTES = (0, 523, 587, 659, 698, 784, 880, 988, 1047, 1175, 1319)
PLAIN_NOTE = 5            # for a volume with no tone


class Rule:
    """One output driven by one input. x: the input's two ends; y: the output's."""

    def __init__(self, r):
        self.i, self.o = r["i"], r["o"]
        self.lo, self.hi = [int(v) for v in r["x"]]
        self.a, self.b = [int(v) for v in r["y"]]
        least, most = RANGE[self.i]
        if not (least <= min(self.lo, self.hi) and max(self.lo, self.hi) <= most
                and 0 <= min(self.a, self.b) and max(self.a, self.b) <= TOP[self.o]):
            raise ValueError("rule")
        self.exact = self.i in ("side", "button")     # whole values, no jitter
        if self.a == self.b or self.lo == self.hi:
            self.steps = 0
        elif self.i == "button":
            self.steps = 1
        else:
            self.steps = STEPS if self.o == "color" else min(STEPS, abs(self.b - self.a))
        self.at = None

    def value(self, v):
        """The output for input v. Holds its step until v is clearly past it."""
        n = self.steps
        if n and v is not None:
            f = min(1, max(0, (v - self.lo) / (self.hi - self.lo)))
            if self.exact:
                self.at = int(n * f + 0.5)
            else:
                p = n * min(1, max(0, (f - EDGE) / (1 - 2 * EDGE)))
                if self.at is None or abs(p - self.at) > HOLD:
                    self.at = int(p + 0.5)
        return self.end(self.at / n if n and self.at else 0)

    def end(self, f):
        """The output at fraction f of the way from the first end to the second."""
        v = self.a + (self.b - self.a) * f
        if self.o != "color":
            return int(v + 0.5)
        k = min(int(v), len(COLORS) - 2)          # along the rainbow, not across it
        c, d = COLORS[k], COLORS[k + 1]
        return tuple([int(c[n] + (d[n] - c[n]) * (v - k)) for n in range(3)])


class Sensors:
    def __init__(self, accel, i2c, btn):
        self.accel, self.i2c, self.btn = accel, i2c, btn
        self.g = None             # smoothed (x, y, z)
        self.last = []            # last three samples
        self.face = None
        self.als = None
        self.lux = None           # smoothed, in doublings
        self.most = None          # brightest seen lately
        self.pass_no = 0

    def read(self, light):
        self.pass_no += 1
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

    def _side(self):
        """1 to 6. Stays until another side is clearly more up."""
        def up(name):
            axis, sign = UP[name]
            return self.g[axis] * sign
        best = max(FACES, key=up)
        if self.face is None or up(best) > up(self.face) + FACE_HOLD:
            self.face = best
        return FACES.index(self.face) + 1

    def get(self, name):
        """The input now, on the scale of RANGE. None: not known yet."""
        if name == "button":
            return 1 if self.btn.value() == 0 else 0
        if name == "light":       # dark is four doublings below the brightest seen
            return None if self.lux is None else (self.lux - max(4, self.most) + 4) * 2.5
        if self.g is None:
            return None
        return self._side() if name == "side" else (self.g[AXIS[name]] + 1) * 5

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
        self.newest = None        # "count" or "number", whichever came last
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
        if r is None:             # a slider is on a stop with no rule
            self.asking = False
            self.say(SHAPE_QUESTION, AMBER, 900, ((440, 100), (440, 100)))
            return
        try:
            rule = Rule(r)
        except (KeyError, ValueError, TypeError):
            return                # not a rule: the next ask gets another copy
        self.asking = False
        self.rules[rule.o] = rule
        if rule.o in ("count", "number"):
            self.newest = rule.o
        self.say(SHAPE_CHECK, GREEN, 500, ((784, 80), (1047, 120)))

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

    # ── lights and sound ──

    def say(self, shape, color, ms, jingle):
        self.over = (shape, color, time.ticks_add(time.ticks_ms(), ms))
        self.jingle = list(jingle)
        self.jingle_at = time.ticks_ms()

    def pixels(self, out):
        """25 colors for the outputs in `out`. Count, number, color and
        brightness share one picture. What no rule sets is white, all lights,
        full brightness."""
        lead = self.newest if COUNT_OR_NUMBER == "newest" else COUNT_OR_NUMBER
        if "number" in out and (lead == "number" or "count" not in out):
            lit = getattr(led_art, "SHAPE_%d" % out["number"])
        elif "count" in out:      # filled from the bottom row up
            lit = [(4 - k // 5) * 5 + k % 5 for k in range(out["count"])]
        elif "color" in out or "bright" in out:
            lit = range(25)
        else:
            lit = ()              # sound only
        color = dim(out.get("color", WHITE), out.get("bright", 10))
        frame = [(0, 0, 0)] * 25
        for p in lit:
            frame[p] = color
        if frame == [(0, 0, 0)] * 25:
            frame[12] = dim(WHITE, 1)     # one small light: the wand is awake
        return frame

    def draw(self, now):
        out = {}
        for r in self.rules.values():
            out[r.o] = r.value(self.sense.get(r.i))
        if self.over is not None and time.ticks_diff(self.over[2], now) <= 0:
            self.over = None
        look = (out, self.newest, self.over, brightness.MULTIPLIER)
        if look != self.look:     # build a picture only when it changes
            self.look = look
            if self.over is None:
                frame = self.pixels(out)
            else:
                frame = [(0, 0, 0)] * 25
                for p in self.over[0]:
                    frame[p] = self.over[1]
            for p in range(25):
                self.leds.np[p] = frame[p]
            self.leds.np.write()
        self.sound(out, now)

    def sound(self, out, now):
        while self.jingle and time.ticks_diff(now, self.jingle_at) >= self.jingle[0][1]:
            self.jingle_at = now
            self.jingle.pop(0)
        if self.jingle:
            tone = (self.jingle[0][0], 32768)
        elif self.over is not None or not ("tone" in out or "volume" in out):
            tone = (0, 0)
        else:
            level = out.get("volume", 10)      # a tone alone is loud
            hz = NOTES[out.get("tone", PLAIN_NOTE)]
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
        self.sense.read("light" in [r.i for r in self.rules.values()])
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
