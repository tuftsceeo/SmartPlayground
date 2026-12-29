"""Rule Board tests, run in MicroPython: node tests/mp.mjs tests/test_rules.py

The real wand game and board code on the fakes in fakes/world.py.
"""

import random
import sys

import world
import brightness
from rules import Rules, STOPS

BOARD = "getcode:ruleboard@rule1"
brightness.MULTIPLIER = 0.06      # indoors, as main.py calibrates it
body, air = world.body, world.air


def fresh(i=None, o=None, launch=True, x=None, y=None, **k):
    """x, y: ends other than the usual ones."""
    random.seed(1)
    body.__init__()
    world.clock.later.clear()
    air.inbox.clear()
    air.lose = air.loss = 0
    air.off = False
    w = world.World(**k)
    if x:
        w.panels["in"].rules.set[i] = list(x)
    if y:
        w.panels["out"].rules.set[o] = list(y)
    if i:
        slide(w, i, o)
    if launch:
        w.run(1000)
        w.launch()
        w.run(1200)
    return w


def slide(w, i, o):
    w.slide["in"], w.slide["out"] = "rbi:" + i, "rbo:" + o
    w.run(400)


def tap(w):
    body.tag = BOARD
    w.run(500)
    body.tag = None
    w.run(1200)


FACE = ((0, 0, -1), (-1, 0, 0), (0, -1, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))   # config.WAND


def put(w, i, f):
    """Move input i to fraction f of its whole range."""
    body.shake = 0
    if i == "light":
        body.lux = 300 / 16 * 16 ** f
    elif i == "side":
        body.tilt = FACE[int(f * 5 + 0.5)]
    elif i == "button":
        body.button = f < 0.5     # its left end is "pressed"
    else:
        body.turn({"roll": 0, "yaw": 1, "pitch": 2}[i], f)
    w.run(2500 if i == "light" else 900)


def level(out):
    """One number for what the wand is doing, larger toward the top value."""
    if out == "count":
        return len([c for c in body.raw if any(c)])
    if out == "bright":
        return max([max(c) for c in body.raw])
    if out == "tone":
        return body.freq if body.duty else 0
    if out == "volume":
        return body.duty
    if out == "color":
        return body.raw[12]
    return tuple([p for p in range(25) if any(body.raw[p])])


def digit(n):
    import leds
    return tuple(getattr(leds, "SHAPE_%d" % n))


# ── tests ──

REAL_IN, REAL_OUT = STOPS["in"][:-1], STOPS["out"][:-1]


def test_every_input_with_every_output():
    for i in STOPS["in"]:
        for o in STOPS["out"]:
            w = fresh(i, o)
            if "splat" in (i, o):
                assert not w.game.rules and not w.game.asking, (i, o)
                w.end()
                continue
            assert list(w.game.rules) == [o], (i, o, w.game.rules)
            put(w, i, 1)          # light needs to have seen the bright end
            top = level(o)
            put(w, i, 0)
            low = level(o)
            assert low != top, (i, o, low, top)
            r = w.game.rules[o]
            assert r.at == 0, (i, o, "first end not reached", r.at)
            put(w, i, 1)
            assert r.at == r.steps and level(o) == top, (i, o, r.at, r.steps)
            if o in ("count", "bright", "tone", "volume"):
                assert low < top, (i, o, low, top)
            if o == "number":
                assert (low, top) == (digit(0), digit(9)), (i, low, top)
            w.end()


def test_ends_reversed_for_every_pair():
    """Turning either pair of ends round turns the rule round; both, not at all."""
    from config import START
    for i in REAL_IN:
        for o in REAL_OUT:
            seen = []
            for turn_x, turn_y in ((0, 0), (1, 0), (0, 1), (1, 1)):
                x, y = START[i], START[o]
                w = fresh(i, o, x=(x[1], x[0]) if turn_x else x,
                          y=(y[1], y[0]) if turn_y else y)
                put(w, i, 1)
                b = level(o)
                put(w, i, 0)
                seen.append((level(o), b))
                w.end()
            assert seen[0] == seen[3] and seen[1] == seen[2] == (seen[0][1], seen[0][0]), (i, o, seen)


def test_in_between_moves_in_order():
    for i in ("light", "pitch", "yaw", "roll", "side"):
        w = fresh(i, "count")
        put(w, i, 1)
        seen = []
        for k in range(6):
            put(w, i, k / 5)
            seen.append(level("count"))
        assert seen == sorted(seen) and len(set(seen)) >= 5, (i, seen)


def test_half_a_range():
    """An end in the middle: the rule is over by then and stays there."""
    w = fresh("roll", "count", x=(0, 5))
    seen = []
    for f in (0, 0.25, 0.5, 0.75, 1):
        put(w, "roll", f)
        seen.append(level("count"))
    assert seen[0] == 1 and 1 < seen[1] < 25 and seen[2:] == [25, 25, 25], seen


def test_each_motion_follows_its_own_axis():
    for i, axis in (("pitch", 2), ("yaw", 1), ("roll", 0)):
        w = fresh(i, "count")
        g = [0, 0, 0]
        for sign, want in ((-1, 1), (1, 25)):
            g[axis] = sign
            body.tilt = tuple(g)
            w.run(900)
            assert level("count") == want, (i, sign, level("count"))
        g[axis], g[(axis + 1) % 3] = 0, 1         # square to it: half way
        body.tilt = tuple(g)
        w.run(900)
        assert 10 <= level("count") <= 15, (i, level("count"))


def test_side_up():
    w = fresh("side", "number", y=(0, 5))
    for k in range(6):
        put(w, "side", k / 5)
        assert level("number") == digit(k), (k, level("number"))
    body.tilt = (0, 0.70, 0.71)                   # on an edge: it does not flutter
    body.noise = 0.05
    w.run(900)
    r, last, changes = w.game.rules["number"], None, -1
    for _ in range(250):
        w.run(20)
        if r.at != last:
            last, changes = r.at, changes + 1
    assert changes == 0, changes


def test_buttons_step_through_the_choices():
    from config import CHOICES, START
    for which in STOPS:
        for name in STOPS[which][:-1]:
            for end in (0, 1):
                r = Rules()
                r.pick(name, which)
                seen = [tuple(r.ends(which))]
                for _ in range(len(CHOICES[name]) - 1):
                    assert r.press(which, end)
                    a, b = r.ends(which)
                    assert a != b, (name, a, b)
                    seen.append((a, b))
                if name == "button":
                    assert seen == [(1, 0), (0, 1)], seen
                else:             # every choice but the other end's, then round again
                    assert len(set(seen[:-1])) == len(CHOICES[name]) - 1, (name, seen)
                    assert seen[-1] == seen[0] == START[name], (name, seen)
                    assert all([s[1 - end] == START[name][1 - end] for s in seen]), seen
    r = Rules()
    assert not r.press("in", 0)                   # nothing picked yet
    r.pick("splat", "in")
    assert not r.press("in", 0) and r.ends("in") is None


def test_a_press_counts_once_and_is_never_lost():
    for ms in (35, 120, 5000):                    # a tap, a press, leaning on it
        for slow in (0, 40):                      # 40: every tag read finds nothing
            w = fresh("side", "count", launch=False, slider_miss_ms=slow)
            w.slide["in"] = None
            r = w.panels["in"].rules
            for n in range(1, 4):
                w.keys["in"][0].press(ms=ms)
                w.run(ms + 100)
                assert r.ends("in") == [1 + n, 6], (ms, slow, n, r.ends("in"))
    # Two whole presses inside one blocked pass, and both buttons together.
    k = w.keys["in"]
    k[0].press(5, 40)
    k[0].press(90, 40)
    k[1].press(20, 60)
    world.clock.skip(300)
    w.run(40)
    assert r.ends("in") == [1, 2], r.ends("in")
    assert w.panels["in"].buttons.count == [0, 0]


def test_a_press_while_the_screen_refreshes():
    w = fresh("side", "count", launch=False)
    w.run(500)
    p = w.panels["out"]
    assert p.epaper.busy()
    w.keys["out"][1].press()
    w.run(200)
    assert p.rules.ends("out") == [0, 5]
    w.run(8000)
    assert p.plan.shown[3] == 5 and w.panels["in"].rules.rule()["y"] == [0, 5]
    w.launch()                                    # and the wand gets it
    w.run(1500)
    put(w, "side", 1)
    assert level("count") == 5, level("count")


def test_a_button_held_at_power_on():
    from buttons import Buttons
    k = (world.Key(), world.Key())
    k[0].v = 0
    b = Buttons(k, world.NeoPixel(None, 2))
    assert b.poll() == [0, 0]
    k[0]._go(1)
    world.clock.skip(50)
    assert b.poll() == [0, 0]
    k[0].press()
    world.clock.skip(300)
    assert b.poll() == [1, 0]


def test_button_lights():
    from config import LIGHT_COLORS, LIGHT_PLAIN
    w = fresh("pitch", "color", launch=False)
    inn, out = w.panels["in"].buttons.lights, w.panels["out"].buttons.lights
    assert inn.buf == [LIGHT_PLAIN] * 2 and out.buf == [LIGHT_COLORS[0], LIGHT_COLORS[6]]
    w.keys["out"][0].press()
    w.run(300)
    assert out.buf == [LIGHT_COLORS[1], LIGHT_COLORS[6]], out.buf
    slide(w, "pitch", "count")
    assert out.buf == [LIGHT_PLAIN] * 2
    w.keys["out"][0].press(ms=5000)               # steady while held
    writes = []
    out.write = lambda: writes.append(1)
    w.run(6000)
    assert not writes


def test_speaker():
    w = fresh("pitch", "color", launch=False)
    w.run(2000)
    assert w.sounds() == []                       # power-on is quiet
    slide(w, "roll", "color")
    slide(w, "roll", "count")
    w.run(1500)
    assert w.sounds() == ["click", "click"]       # one a slider
    w.keys["out"][0].press()
    w.run(1500)
    assert w.sounds() == []
    air.lose = 3                                  # asks again: still one chime
    w.launch()
    w.run(2000)
    assert "count" in w.game.rules and w.sounds() == ["chime"]
    tap(w)
    assert w.sounds() == ["chime"]
    slide(w, "splat", "count")
    w.run(1500)
    w.sounds()
    tap(w)
    assert w.sounds() == []                       # no rule given, no chime
    w.cfg.SOUNDS = False
    slide(w, "pitch", "color")
    tap(w)
    w.cfg.SOUNDS = True
    assert w.sounds() == []


def test_one_screen_restarts():
    for name in ("in", "out"):
        w = fresh("pitch", "count", launch=False)
        w.keys["out"][0].press()                  # 5 lights at the left end
        w.run(1500)
        w.launch()
        w.run(1500)
        assert (w.game.rules["count"].a, w.game.rules["count"].b) == (5, 25)
        w.sounds()
        slide(w, "roll", "count")
        w.run(1500)
        w.sounds()
        w.power(name)
        w.run(3000)
        assert w.sounds() == [], name             # coming back is quiet
        assert w.panels["in"].linked() and w.panels["out"].linked()
        # A screen forgets its own ends when it loses power, and only its own.
        y = [5, 25] if name == "in" else [0, 25]
        for p in w.panels.values():
            assert p.rules.rule() == {"i": "roll", "x": [0, 10], "o": "count", "y": y}, (name, p.rules.rule())
        tap(w)
        assert w.game.rules["count"].i == "roll" and w.sounds() == ["chime"], name
        w.run(8000)
        assert w.panels[name].plan.shown[1] == ("roll" if name == "in" else "count")


def test_a_slider_reader_that_fails_comes_back():
    w = fresh("pitch", "count", launch=False)
    r = w.panels["in"].reader
    assert r.ok and r.nfc.starts == 1
    r.nfc.dead = True
    w.run(4000)
    assert not r.ok
    w.slide["in"] = "rbi:light"
    w.keys["in"][1].press()                       # the buttons work meanwhile
    w.run(4000)
    assert w.panels["in"].rules.ends("in") == [0, 5]
    r.nfc.dead = False
    w.run(6000)
    assert r.ok and w.panels["in"].rules.on["in"] == "light"
    n = r.nfc.starts                              # resting between stops
    w.slide["in"] = None
    w.run(16000)
    assert r.nfc.starts == n + 1 and w.panels["in"].rules.on["in"] == "light"


def test_blank_coins():
    from readers import SliderReader
    r = SliderReader(world.Nfc(lambda: "x"), lambda *a, **k: (None, None))
    r.poll()
    assert r.poll() is None
    uid = r.uid
    r = SliderReader(world.Nfc(lambda: "x"), lambda *a, **k: (None, None), {uid: "rbo:tone"})
    r.poll()
    assert r.poll() == ("tone", "out")


def test_a_chime_waits_for_a_click():
    from speaker import Speaker, tones, CHIME, CHIME_LEVEL
    amp = world.I2S()
    s = Speaker(amp)
    now = world.clock.now
    for name in ("click", "click", "chime"):
        s.play(name)
        s.poll()
    assert len(amp.played) == 1 and world.clock.now == now     # nothing waited
    world.clock.skip(20)
    s.poll()
    assert len(amp.played) == 2 and amp.played[1][1] == 16000 * 310 // 1000
    t = tones(CHIME, CHIME_LEVEL)
    assert 12000 < max(t) <= 32767 * CHIME_LEVEL and t[0] == 0 and abs(t[-1]) < 100
    ups = sum([1 for k in range(1, 1440) if t[k - 1] < 0 <= t[k]])
    assert abs(ups - 784 * 0.09) <= 2, ups                     # the right note


def test_ends_are_kept_for_each_stop():
    w = fresh("pitch", "color", launch=False)
    w.panels["out"].rules.press("out", 0)
    slide(w, "pitch", "count")
    slide(w, "pitch", "color")
    w.run(1200)
    assert w.panels["in"].rules.rule() == {"i": "pitch", "x": [0, 10], "o": "color", "y": [1, 6]}


def test_unset_values():
    import ruleboard
    from leds import WHITE
    full = ruleboard.dim(WHITE, 10)
    for o, y in (("count", (0, 25)), ("number", (0, 9))):
        w = fresh("roll", o)
        put(w, "roll", 1)
        assert max(body.raw) == tuple([int(c * brightness.MULTIPLIER) for c in full]), (o, max(body.raw))
        assert body.duty == 0
    w = fresh("roll", "color")
    put(w, "roll", 0)
    c = body.raw[0]
    assert body.raw == [c] * 25 and c[0] > 0 and c[1] == c[2] == 0, c
    w = fresh("roll", "tone")
    put(w, "roll", 1)
    assert body.duty == 32768 and body.freq == 1319
    w = fresh("roll", "volume")
    put(w, "roll", 1)
    assert body.duty == 32768 and body.freq == ruleboard.NOTES[ruleboard.PLAIN_NOTE]
    put(w, "roll", 0)
    assert body.duty == 0


def test_rainbow_goes_through_green():
    w = fresh("roll", "color")
    put(w, "roll", 0.5)
    c = body.raw[0]
    assert c[1] > c[0] and c[1] > c[2], c


def test_count_and_number_newest_shows():
    import ruleboard
    w = fresh("roll", "count")
    slide(w, "roll", "number")
    w.run(1200)
    tap(w)
    put(w, "roll", 1)
    assert level("number") == digit(9) and len(w.game.rules) == 2
    slide(w, "roll", "count")
    w.run(1200)
    tap(w)
    assert level("count") == 25
    ruleboard.COUNT_OR_NUMBER = "number"          # the setting Jenn may change
    w.game.look = None
    w.run(100)
    ruleboard.COUNT_OR_NUMBER = "newest"
    assert level("number") == digit(9)


def test_equal_ends_stay_still():
    import ruleboard
    for x, y in (((0, 10), (4, 4)), ((5, 5), (0, 10))):
        r = ruleboard.Rule({"i": "pitch", "x": x, "o": "volume", "y": y})
        assert r.value(0) == r.value(10) == y[0], (x, y)


def test_noise_does_not_flicker():
    for i in ("pitch", "yaw", "roll", "light", "side"):
        for o in ("count", "color", "number", "tone"):
            w = fresh(i, o)
            put(w, i, 1)
            body.noise, body.spike, body.lux_noise = 0.04, 0.02, 0.05
            for f in (0.1, 0.37, 0.5, 0.81):
                put(w, i, f)
                r, changes = w.game.rules[o], 0
                last = r.at
                for _ in range(250):          # five seconds
                    w.run(20)
                    if r.at != last:
                        changes += 1
                        last = r.at
                assert changes <= 2, (i, o, f, changes)


def test_shaking_does_not_throw_the_pitch():
    w = fresh("pitch", "count")
    put(w, "pitch", 0)
    body.shake = 2.5
    w.run(1500)
    assert level("count") <= 8, level("count")


def test_three_rules_at_once():
    w = fresh("pitch", "color")
    for i, o in (("roll", "count"), ("button", "tone")):
        slide(w, i, o)
        w.run(1200)
        tap(w)
    assert sorted(w.game.rules) == ["color", "count", "tone"], w.game.rules
    body.tilt = (-1, 0, 0)        # upright: only the small light; button up: loud
    w.run(900)
    assert level("count") == 1 and body.freq == 1319 and body.duty
    body.tilt = (0.7, 0, -0.7)    # toward upside down, and face up: many, reddish
    body.button = True            # pressed is the "off" end
    w.run(900)
    c = [c for c in body.raw if any(c)]
    assert len(c) >= 18 and c[0][0] > c[0][2] and body.duty == 0, (len(c), c[0], body.duty)


def test_same_output_replaces():
    w = fresh("pitch", "count")
    slide(w, "button", "count")
    w.run(1200)
    tap(w)
    assert len(w.game.rules) == 1 and w.game.rules["count"].i == "button"


def test_pull_while_a_rule_runs():
    w = fresh("button", "tone")
    w.run(300)
    slide(w, "pitch", "color")
    w.run(1200)
    body.tag = BOARD
    w.run(150)
    body.tag = None
    air.lose = 2
    w.run(1500)
    assert sorted(w.game.rules) == ["color", "tone"]
    assert body.duty > 0          # the first rule never stopped


def test_lost_messages():
    w = fresh("pitch", "count")
    slide(w, "yaw", "color")
    w.run(1200)
    air.lose = 3                  # mends itself
    tap(w)
    assert "color" in w.game.rules
    slide(w, "roll", "volume")
    w.run(1200)
    air.lose = 99                 # does not
    tap(w)
    w.run(1500)
    assert sorted(w.game.rules) == ["color", "count"] and not w.game.asking
    put(w, "pitch", 1)
    assert level("count") == 25  # the old rules carry on
    air.lose = 0
    tap(w)                        # and tapping again is the cure
    assert "volume" in w.game.rules


def test_half_the_messages_lost():
    got = 0
    for k in range(20):
        w = fresh("pitch", "color", launch=False)
        w.run(1500)
        random.seed(k)
        air.loss = 0.5
        w.launch()
        w.run(2500)
        got += "color" in w.game.rules
    assert got >= 14, got


def test_bad_replies_are_ignored():
    w = fresh("pitch", "number")
    g = w.game
    for r in ({"i": "pitch"}, {"i": "moon", "x": [0, 10], "o": "number", "y": [1, 2]},
              {"i": "pitch", "x": [0, 10], "o": "number", "y": [1, 99]}, [], 5,
              {"i": "side", "x": [0, 6], "o": "number", "y": [1, 2]},
              {"i": "pitch", "x": [0, 10], "o": "number", "y": [1]},
              {"i": "pitch", "x": [0, 10], "o": "number", "y": [None, 2]},
              {"i": "pitch", "x": [0, 10], "o": "splat", "y": [0, 1]}):
        g.ask()
        g.heard({"type": "rb_rule", "h": "rule1", "n": g.nonce, "r": r})
        assert g.asking, r
    good = {"i": "roll", "x": [0, 10], "o": "color", "y": [1, 2]}
    g.heard({"type": "rb_rule", "h": "rule1", "n": g.nonce - 1, "r": good})
    g.heard({"type": "rb_rule", "h": "other", "n": g.nonce, "r": good})
    assert list(g.rules) == ["number"]


def test_splat_stop_changes_nothing():
    w = fresh("pitch", "number")
    slide(w, "splat", "color")
    w.run(1200)
    tap(w)
    assert list(w.game.rules) == ["number"] and not w.game.asking


def test_other_panel_gone():
    w = fresh("pitch", "number")
    del w.panels["out"]
    w.run(6000)
    assert not w.panels["in"].linked()
    slide(w, "roll", "color")
    tap(w)
    assert w.game.rules["number"].i == "pitch" and len(w.game.rules) == 1


def test_holding_the_wand_on_the_board_asks_once():
    w = fresh("pitch", "color")
    body.tag = BOARD
    w.run(800)
    n = w.game.nonce
    w.run(4000)
    assert w.game.nonce == n


def test_stop_card_and_other_game_cards_end_it():
    for t in ("stop", "jump"):
        w = fresh("button", "tone")
        w.run(200)
        assert body.duty
        body.tag = t
        w.run(400)
        assert w.game is None and body.duty == 0 and not any([any(c) for c in body.raw]), t


def test_fast_sliding_and_the_refresh_limit():
    """Fast sliding draws once, at the end, and never breaks the refresh limit."""
    w = fresh(launch=False)
    w.run(7000)
    paper = w.panels["in"].epaper
    before = paper.changes
    for n in range(3):
        for i in STOPS["in"]:
            w.slide["in"] = "rbi:" + i
            w.run(160)
            w.slide["in"] = None
            w.run(60)
    w.slide["in"] = "rbi:button"
    w.run(1500)
    assert paper.changes - before <= 2, paper.changes - before
    for n in range(40):
        w.slide["in"] = "rbi:" + STOPS["in"][n % 7]
        w.run(1000)
    assert paper.most_partials <= 5, paper.most_partials
    w.run(30000)
    assert paper.partials == 0    # left alone, it cleaned itself
    fulls = paper.fulls
    w.run(60000)
    assert paper.fulls == fulls   # and then stayed still


def test_the_pick_counts_while_the_screen_is_busy():
    w = fresh(launch=False)
    slide(w, "side", "color")
    w.run(400)
    slide(w, "pitch", "number")
    assert w.panels["in"].epaper.busy()       # still in its first full refresh
    w.run(1100)
    w.launch()
    w.run(1500)
    assert "number" in w.game.rules


def test_first_picture_is_the_pick():
    """The slow first refresh is not spent on an empty frame."""
    w = fresh(launch=False)
    slide(w, "pitch", "number")
    w.run(7000)
    assert w.panels["in"].epaper.changes == 1 and w.panels["in"].plan.shown[1] == "pitch"


def test_stuck_screen_starts_again():
    w = fresh(launch=False)
    w.run(7000)
    p = w.panels["in"]
    p.epaper.jam = True
    w.slide["in"] = "rbi:roll"
    w.run(17000)
    p.epaper.jam = False
    w.run(8000)
    assert p.plan.shown[1] == "roll" and not p.drawing, p.plan.shown


def test_brightness_can_be_seen_and_is_capped():
    import ruleboard
    from leds import WHITE
    for c in ruleboard.COLORS + (WHITE,):
        for m in (0.06, 0.3, 0.6):
            brightness.MULTIPLIER = m
            got = [ruleboard.dim(c, k) for k in range(11)]
            assert got[0] == (0, 0, 0) and int(max(got[1]) * m) >= 1, (c, m, got[1])
            assert sum(got[10]) <= sum(WHITE) and max(got[10]) <= 255, (c, m, got[10])
            assert max(got[10]) > max(got[1]), (c, m)
    brightness.MULTIPLIER = 0.06


def test_tables_agree():
    import ruleboard
    from config import CHOICES, START, WAND
    assert set(CHOICES) == set(START) == set(REAL_IN) | set(REAL_OUT)
    assert set(ruleboard.RANGE) == set(REAL_IN) and set(ruleboard.TOP) == set(REAL_OUT)
    for name in CHOICES:
        least, most = ruleboard.RANGE.get(name) or (0, ruleboard.TOP.get(name))
        c = CHOICES[name]
        assert min(c) == least and max(c) == most and len(set(c)) == len(c), name
        assert all([v in c for v in START[name]]), name
    assert WAND["FACES"] == ruleboard.FACES and set(ruleboard.UP) == set(ruleboard.FACES)
    assert WAND["COUNT_OR_NUMBER"] == ruleboard.COUNT_OR_NUMBER


bad = 0
names = [n for n in globals() if n.startswith("test_")]
for name in sorted(names):
    try:
        globals()[name]()
        print("ok  ", name)
    except Exception as e:
        bad += 1
        print("FAIL", name)
        sys.print_exception(e)
print("%d passed, %d failed" % (len(names) - bad, bad))
if bad:
    raise SystemExit("failed")
