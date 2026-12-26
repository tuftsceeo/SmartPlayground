"""The page's side of the fakes: what the buttons call, and one step() a frame."""

import sys

sys.path.insert(0, "/app")

import json

import framebuf
import brightness
import world

brightness.MULTIPLIER = 0.06      # what the wand measures indoors
w = world.World("show")
body = world.body
owed = 0


def text(b):
    # Not base64: this MicroPython does that in Python, 20 s for one display.
    return bytes(b).hex()


def step(ms):
    """ms of real time pass. Returns everything the page draws, as JSON."""
    global owed
    owed += ms
    if owed >= 20:
        n = int(owed) // 20 * 20
        owed -= n
        w.run(n)
    g, held, teach = w.game, [], None
    if g:
        held = [(r.i, r.o) for r in g.rules.values()]
        if g.teach is not None:
            teach = 0 if g.first is None else 1
    glasses = {}
    for name in ("in", "out"):
        e = panels[name].epaper
        busy = e.busy() and e.how == "full"
        glasses[name] = {"n": e.changes, "full": world.clock.now - (e.until - e.FULL_MS) if busy else -1}
    log = []
    for t, src, _dst, d in reversed(world.air.log):
        if d["type"] == "rb_ask":
            log.append("%.1f s  wand asks for the rule" % (t / 1000))
        elif d["type"] == "rb_rule":
            r = d["r"]
            log.append("%.1f s  board answers: %s" % (
                t / 1000, "%s changes %s" % (r["i"], r["o"]) if r else "no rule"))
        if len(log) == 7:
            break
    return json.dumps({
        "raw": body.raw, "freq": body.freq, "duty": body.duty, "mult": brightness.MULTIPLIER,
        "running": g is not None, "asking": bool(g and g.asking), "teach": teach, "held": held,
        "glass": glasses, "knob": w.knob.rgb, "lose": world.air.lose, "log": log})


panels = dict(w.panels)


def glass(name):
    return text(panels[name].epaper.shown)


def icon(panel, name):
    """The picture beside a slider place, 96 x 96."""
    import pictures
    from rules import START
    buf = bytearray(96 * 12)
    fb = framebuf.FrameBuffer(buf, 96, 96, framebuf.MONO_HLSB)
    if name == "open":
        for k in range(12, 84, 20):
            fb.fill_rect(k, 12, 12, 4, 1)
            fb.fill_rect(k, 80, 12, 4, 1)
            fb.fill_rect(12, k, 4, 12, 1)
            fb.fill_rect(80, k, 4, 12, 1)
    elif panel == "in":
        pictures._INPUT[name](fb, 48, 48, 38, 0.6 if name in ("tilt", "pitch") else 0.8)
    elif name == "note":
        pictures._tune(fb, 38, 66, 52)
    else:
        a, b = START["go"][name]
        pictures._output(fb, 48, 48, 40, name, a, b, 0.5 if name == "color" else 0.7)
    return text(buf)


def pose(pitch, roll, shake):
    body.pose(pitch, roll)
    body.shake = shake


def set_light(lux):
    body.lux = lux


def set_slide(panel, name):
    w.slide[panel] = ("rbi:" if panel == "in" else "rbo:") + name


def set_tag(text):
    body.tag = text


def set_button(down):
    body.button = down


def turn(n):
    w.knob.count += n


def push():
    w.knob.clicked = True


def set_ends(how):
    w.set_ends(how)


def trouble(radio_off, jitter, unplugged):
    world.air.off = radio_off
    body.noise, body.spike, body.lux_noise = (0.04, 0.02, 0.05) if jitter else (0, 0, 0)
    if unplugged:
        w.panels.pop("out", None)
    elif "out" not in w.panels:
        world.air.inbox[w.OUT].clear()
        w.panels["out"] = panels["out"]


def launch():
    if w.game is None:
        w.launch()


def end():
    if w.game:
        w.end()
