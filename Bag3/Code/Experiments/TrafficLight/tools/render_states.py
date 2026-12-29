"""Draws PNG pictures of the light states from the simulated LED chain.

The colors come from the bytes the firmware would send, so a wrong state shows
up as a wrong picture. They are scaled up to be easy to see: at the start power
(24 of 255) real lights are far dimmer, and only the bench shows real color.

Run: python3 tools/render_states.py      writes pictures/*.png
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tests"))
import tlsim
from tlsim import Chain, lights

import lights as L
import tl_config as cfg
import traffic as T
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(HERE), "pictures")
BG, CARD, CASE, INK, SUB = (246, 246, 243), (255, 255, 255), (38, 41, 46), (28, 30, 34), (96, 100, 108)
W, H, GAP = 380, 505, 24


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in ("/usr/share/fonts/truetype/dejavu/", ""):
        try:
            return ImageFont.truetype(d + name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def shown(rgb):
    """Screen color of a chain value: scaled to the power setting, then eased
    because screens are not linear and LEDs are."""
    return tuple(int(255 * min(1, v / cfg.POWER) ** 0.5) for v in rgb)


def symbol(d, x, y, r, i, ink):
    if i == 0:                                              # hand
        d.rounded_rectangle((x - r * .32, y - r * .05, x + r * .32, y + r * .55), r * .14, fill=ink)
        for k in range(4):
            fx = x - r * .32 + k * r * .17
            d.rounded_rectangle((fx, y - r * (.45 + (.08 if k in (1, 2) else 0)), fx + r * .13, y + r * .1), r * .06, fill=ink)
        d.line((x - r * .28, y + r * .3, x - r * .52, y + r * .02), fill=ink, width=int(r * .15))
    elif i == 1:                                            # warning triangle
        d.polygon([(x, y - r * .55), (x + r * .58, y + r * .42), (x - r * .58, y + r * .42)], outline=ink, width=int(r * .12))
        d.line((x, y - r * .2, x, y + r * .12), fill=ink, width=int(r * .12))
        d.ellipse((x - r * .07, y + r * .2, x + r * .07, y + r * .34), fill=ink)
    else:                                                   # arrow
        d.line((x, y + r * .5, x, y - r * .2), fill=ink, width=int(r * .2))
        d.polygon([(x, y - r * .58), (x + r * .42, y - r * .08), (x - r * .42, y - r * .08)], fill=ink)


def station(d, x, y, side, r=54):
    """One side of the station, top left at x, y."""
    d.rounded_rectangle((x, y, x + r * 2 + 36, y + r * 6 + 72), 34, fill=CASE)
    for i, rgb in enumerate(side):
        cx, cy = x + r + 18, y + 18 + r + i * (2 * r + 18)
        on = any(rgb)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=shown(rgb) if on else (66, 70, 76))
        symbol(d, cx, cy, r, i, (12, 12, 14) if on else (26, 28, 32))


def wrap(d, text, f, width):
    out = [""]
    for w in text.split():
        t = (out[-1] + " " + w).strip()
        if d.textlength(t, font=f) <= width:
            out[-1] = t
        else:
            out.append(w)
    return out


def sheet(name, title, sub, cards, cols):
    rows = -(-len(cards) // cols)
    top = 150
    w, h = cols * (W + GAP) + GAP, top + rows * (H + GAP)
    im = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(im)
    d.text((GAP, 26), title, font=font(42, True), fill=INK)
    for i, line in enumerate(wrap(d, sub, font(23), w - 2 * GAP)):
        d.text((GAP, 84 + i * 28), line, font=font(23), fill=SUB)
    for i, (label, note, raw) in enumerate(cards):
        x, y = GAP + i % cols * (W + GAP), top + i // cols * (H + GAP)
        d.rounded_rectangle((x, y, x + W, y + H), 22, fill=CARD)
        f = lights(raw)
        if f["a"] == f["b"]:
            station(d, x + (W - 144) // 2, y + 22, f["a"])
        else:
            station(d, x + 30, y + 22, f["a"])
            station(d, x + W - 174, y + 22, f["b"])
        d.text((x + W // 2, y + 442), label, font=font(27, True), fill=INK, anchor="mm")
        for k, line in enumerate(wrap(d, note, font(21), W - 30)):
            d.text((x + W // 2, y + 478 + k * 27), line, font=font(21), fill=SUB, anchor="mm")
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, name))
    print("wrote", os.path.join("pictures", name), im.size)


def now():
    return Chain.log[-1][1]


def brightest(fn, *a):
    Chain.log = []
    fn(*a)
    return max(Chain.log, key=lambda e: sum(e[1]))[1]


def at(fn, ms_list, *a):
    """The chain at each of these times after fn starts."""
    Chain.log = Chain.log[-1:]
    t0 = time.ticks_ms()
    fn(*a)
    return [[raw for ms, raw in Chain.log if ms <= t0 + ms_at][-1] for ms_at in ms_list]


def new():
    tlsim.fresh()
    leds = L.Lights()
    t = T.TrafficLight(leds)
    t.draw()
    return leds, t


def states():
    out = []
    leds, t = new()
    leds.clear()
    out.append(("Power on", "fills from the bottom, 1 s", at(T.power_on, [660], leds)[0]))
    for name, label in (("red", "Red button"), ("yellow", "Yellow button"), ("green", "Green button")):
        t.press(name)
        out.append((label, "stays until another press", now()))
    time.sleep_ms(cfg.LEFT_ALONE_MS)
    t.tick()
    out.append(("Left alone", "dims after 10 min", now()))
    leds, t = new()
    out.append(("Card read", "one soft purple pulse", brightest(T.card_read, leds)))
    T.loading(leds, 55, 100)
    out.append(("Loading a game", "fills upward, here half way", now()))
    T.worked(leds)
    out.append(("It worked", "all green, 0.7 s", now()))
    leds, t = new()
    out.append(("Didn't work", "all red, two pulses, then back", brightest(T.failed, leds)))
    out.append(("Controller busy", "or no such game, two pulses", brightest(T.busy, leds)))
    T.find(leds, "TEAL")
    out.append(("Find Me", "all six in its ID color, 5 s", now()))
    out.append(("No radio", "at power on, 2 s", brightest(T.warn, leds, False, True)))
    out.append(("No card reader", "at power on, 2 s", brightest(T.warn, leds, True, False)))
    sheet("light_states.png", "Traffic light station: light states",
          "Drawn from the simulated lights. Both sides match. Colors mean the same as on the icon display. Real colors need the bench.", out, 3)


def failure():
    leds, t = new()
    t.press("green")
    time.sleep_ms(2000)
    times = [0, 300, 600, 900, 1200, 1500]
    raws = at(T.failed, times, leds)
    names = ["Green was on", "Pulse 1", "Dark between", "Pulse 2", "Dark between", "Back to green"]
    sheet("didnt_work.png", "\u201cDidn't work\u201d, step by step",
          "Every light red, two pulses, then back to where it was. Drawn from the simulated lights.",
          [(n, "%.1f s" % (ms / 1000), raw) for n, ms, raw in zip(names, times, raws)], 3)


def games():
    """One picture for each step of the sample games, run for real."""
    import random
    from tlsim import wandsim
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "games"))
    import freezelights
    import redgreen

    class Quiet:
        def poll(self):
            return ("stop", None, None) if time.ticks_ms() >= self.end else (None, None, None)

    def run(game, times):
        random.seed(3)
        sim, _bus = tlsim.fresh()
        radio = Quiet()
        radio.end = times[-1] + 50
        sim.spawn("game", lambda: game.play(None, L.Lights(), None, None, None, radio))
        sim.run(times[-1] + 100)
        return [[raw for ms, raw in Chain.log if ms <= t][-1] for t in times]

    def when(game, wanted):
        """Times at which each wanted pattern has been up for a second."""
        run(game, [60000])
        out, t = [], 0
        for w in wanted:
            t = next(ms for ms, raw in Chain.log if ms > t and tlsim.lit(raw)[2:5] == w)
            out.append(t + 1000)
            t += 1000
        return out
    a = run(redgreen, when(redgreen, ["100", "001", "010"]))
    t = when(freezelights, ["011", "100"])
    b = run(freezelights, [t[0], t[0] + 2700, t[1]])
    names = [("Red light", "stand still, 3 to 5 s"), ("Green light", "move, 3 to 7 s"), ("Yellow light", "slow down, 1.2 s"),
             ("Dance", "bottom two drift through colors"), ("Still dancing", "the sides mirror each other"), ("Freeze", "only the top, steady ice blue")]
    sheet("sample_games.png", "Two sample games", "Top row: Red Light, Green Light. Bottom row: Freeze Dance. Drawn from the simulated lights.",
          [(n, m, raw) for (n, m), raw in zip(names, a + b)], 3)


if __name__ == "__main__":
    states()
    games()
    failure()
