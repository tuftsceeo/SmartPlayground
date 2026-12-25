"""Rule Board tests, run in MicroPython: node tests/mp.mjs tests/test_rules.py

The real wand game and board code on the fakes in fakes/world.py.
"""

import random
import sys

import world
import brightness
from rules import INPUTS, OUTPUTS, START, STOPS, kind_of

BOARD = "getcode:ruleboard@rule1"
brightness.MULTIPLIER = 0.06      # indoors, as main.py calibrates it
body, air = world.body, world.air


def fresh(ends="show", i=None, o=None, launch=True, **k):
    random.seed(1)
    body.__init__()
    air.inbox.clear()
    air.lose = air.loss = 0
    air.off = False
    w = world.World(ends, **k)
    if i:
        slide(w, i, o)
    if launch:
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


def press(w, ms=120):
    body.button = True
    w.run(ms)
    body.button = False
    w.run(900)


def put(w, i, f):
    """Move input i to fraction f of its usual range."""
    body.shake = 0
    if i == "light":
        body.lux = 300 / 16 * 16 ** f
    elif i == "tilt":
        body.pose(90 * f)
    elif i == "pitch":
        body.pose(-60 + 120 * f)
    elif i == "roll":
        body.pose(0, -60 + 120 * f)
    elif i == "button":
        body.button = f > 0.5
    elif i == "shake":
        body.shake = 3 * f
    w.run(2500 if i in ("shake", "light") else 900)


def level(out):
    """One number for what the wand is doing, larger toward the top value."""
    lit = [c for c in body.raw if any(c)]
    if out == "number":
        return len(lit)
    if out == "bright":
        return max([max(c) for c in body.raw])
    if out == "note":
        return body.freq if body.duty else 0
    if out == "volume":
        return body.duty
    if out == "color":
        return body.raw[12]
    return tuple([p for p in range(25) if any(body.raw[p])])


# ── tests ──

def test_every_input_with_every_output():
    for i in INPUTS:
        for o in OUTPUTS:
            w = fresh("knob", i, o)
            if i == "open" or o == "open":
                assert not w.game.rules, (i, o)
                w.end()
                continue
            assert list(w.game.rules) == [o], (i, o, w.game.rules)
            a, b = START[kind_of(i)][o]
            put(w, i, 1)          # light needs to have seen the bright end
            top = level(o)
            put(w, i, 0)
            low = level(o)
            assert low != top, (i, o, low, top)
            r = w.game.rules[o]
            assert r.at == 0, (i, o, "first end not reached", r.at)
            put(w, i, 1)
            assert r.at == r.steps and level(o) == top, (i, o, r.at, r.steps)
            if o in ("number", "bright", "note", "volume"):
                assert low < top, (i, o, low, top)
            w.end()


def test_in_between_moves_in_order():
    for i in ("light", "tilt", "pitch", "roll"):
        w = fresh("knob", i, "number")
        put(w, i, 1)
        seen = []
        for k in range(6):
            put(w, i, k / 5)
            seen.append(level("number"))
        assert seen == sorted(seen) and len(set(seen)) >= 5, (i, seen)


def test_knob_turns_ends_round():
    w = fresh("knob", "tilt", "color", launch=False)
    p = w.panels["out"]
    w.knob.count += -9            # past the end of the list stops at red
    w.run(100)
    w.knob.clicked = True         # a push goes to the other end
    w.run(100)
    w.knob.count += 4             # red to blue
    w.run(200)
    assert p.rules.values() == [0, 4], p.rules.values()
    assert w.knob.rgb == (0, 0, 255), w.knob.rgb
    w.launch()
    w.run(1500)
    put(w, "tilt", 0)
    c = level("color")
    assert c[0] > 0 and c[2] == 0, c
    put(w, "tilt", 1)
    c = level("color")
    assert c[2] > 0 and c[0] == 0, c


def test_ends_reversed_for_every_input():
    for i in INPUTS[:-1]:
        w = fresh("knob", launch=False)
        slide(w, i, "number")
        w.panels["out"].rules.set[("number", kind_of(i))] = [25, 0]
        w.run(1500)
        w.launch()
        w.run(1500)
        put(w, i, 1)
        hi = level("number")
        put(w, i, 0)
        assert level("number") == 25 and hi == 1, (i, hi, level("number"))   # 1: awake light


def test_showing_the_ends_backwards():
    w = fresh("show", "tilt", "color")
    assert w.game.teach and not w.game.rules
    put(w, "tilt", 1)
    press(w)
    put(w, "tilt", 0)
    press(w)
    assert w.game.teach is None and "color" in w.game.rules
    c = level("color")
    assert c[0] > 0 and c[2] == 0, c      # flat is now red
    put(w, "tilt", 1)
    c = level("color")
    assert c[2] > 0 and c[0] == 0, c      # upright is now blue


def test_showing_works_for_every_input_but_button():
    for i in INPUTS[:-2] + ("shake",):
        w = fresh("show", i, "number")
        if i == "button":
            assert w.game.teach is None and "number" in w.game.rules
            continue
        put(w, i, 0.1)
        press(w)
        put(w, i, 0.9)
        press(w)
        assert "number" in w.game.rules, i
        put(w, i, 0)
        low = level("number")
        put(w, i, 1)
        assert low == 1 and level("number") == 25, (i, low, level("number"))


def test_showing_the_same_end_twice_asks_again():
    w = fresh("show", "tilt", "color")
    put(w, "tilt", 0)
    press(w)
    press(w)
    assert w.game.teach and w.game.first is not None and not w.game.rules
    put(w, "tilt", 1)
    press(w)
    assert "color" in w.game.rules


def test_press_length_does_not_matter():
    for ms in (40, 100, 5000):
        w = fresh("show", "tilt", "color")
        put(w, "tilt", 0)
        press(w, ms)
        assert w.game.first is not None and w.game.teach, ms
        put(w, "tilt", 1)
        press(w, ms)
        assert "color" in w.game.rules, ms


def test_equal_output_ends_stay_still():
    for o in OUTPUTS[:-1]:
        w = fresh("knob", launch=False)
        slide(w, "tilt", o)
        v = STOPS[o][-1]
        w.panels["out"].rules.set[(o, "go")] = [v, v]
        w.run(1500)
        w.launch()
        w.run(1500)
        put(w, "tilt", 0)
        first = level(o)
        put(w, "tilt", 1)
        assert level(o) == first, (o, first, level(o))


def test_equal_input_ends_do_not_divide_by_zero():
    import ruleboard
    r = ruleboard.Rule({"i": "tilt", "o": "number", "k": "go", "a": 1, "b": 25})
    r.lo = r.hi = 45
    assert r.value(45, None) == 1 and r.value(90, None) == 1


def test_noise_does_not_flicker():
    for i in ("tilt", "pitch", "roll", "light"):
        for o in ("number", "color", "shape", "note"):
            w = fresh("knob", i, o)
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


def test_noise_alone_is_not_shaking():
    w = fresh("knob", "shake", "number")
    body.noise = 0.04
    w.run(3000)
    assert level("number") == 1, level("number")


def test_shaking_does_not_throw_the_tilt():
    w = fresh("knob", "tilt", "number")
    put(w, "tilt", 0)
    body.shake = 2.5
    w.run(1500)
    assert level("number") <= 8, level("number")


def test_three_rules_at_once():
    w = fresh("knob", "tilt", "color")
    for i, o in (("shake", "number"), ("button", "note")):
        slide(w, i, o)
        w.run(1200)
        tap(w)
    assert sorted(w.game.rules) == ["color", "note", "number"], w.game.rules
    put(w, "tilt", 1)
    assert level("number") == 1 and body.duty == 0, (level("number"), body.duty)
    assert [c for c in body.raw if any(c)][0][0] > 0       # red
    body.shake = 3
    body.button = True
    w.run(1500)
    assert level("number") == 25 and body.duty > 0


def test_same_output_replaces():
    w = fresh("knob", "tilt", "number")
    slide(w, "button", "number")
    w.run(1200)
    tap(w)
    assert len(w.game.rules) == 1 and w.game.rules["number"].i == "button"


def test_pull_while_a_rule_runs():
    w = fresh("knob", "button", "note")
    body.button = True
    w.run(300)
    slide(w, "tilt", "color")
    w.run(1200)
    body.tag = BOARD
    w.run(150)
    body.tag = None
    air.lose = 2
    w.run(1500)
    assert sorted(w.game.rules) == ["color", "note"]
    assert body.duty > 0          # the first rule never stopped


def test_lost_messages():
    w = fresh("knob", "tilt", "number")
    slide(w, "shake", "color")
    w.run(1200)
    air.lose = 3                  # mends itself
    tap(w)
    assert "color" in w.game.rules
    slide(w, "roll", "shape")
    w.run(1200)
    air.lose = 99                 # does not
    tap(w)
    w.run(1500)
    assert sorted(w.game.rules) == ["color", "number"] and not w.game.asking
    put(w, "tilt", 1)
    assert level("number") == 25  # the old rules carry on
    air.lose = 0
    tap(w)                        # and tapping again is the cure
    assert "shape" in w.game.rules


def test_half_the_messages_lost():
    got = 0
    for k in range(20):
        w = fresh("knob", "tilt", "color", launch=False)
        w.run(1500)
        random.seed(k)
        air.loss = 0.5
        w.launch()
        w.run(2500)
        got += "color" in w.game.rules
    assert got >= 14, got


def test_bad_replies_are_ignored():
    w = fresh("knob", "tilt", "number")
    g = w.game
    for r in ({"i": "tilt"}, {"i": "moon", "o": "number", "k": "go", "a": 1, "b": 2},
              {"i": "tilt", "o": "number", "k": "go", "a": 1, "b": 99}, [], 5,
              {"i": "tilt", "o": "number", "k": "go", "a": None, "b": 2}):
        g.ask()
        g.heard({"type": "rb_rule", "h": "rule1", "n": g.nonce, "r": r})
        assert g.asking, r
    good = {"i": "roll", "o": "color", "k": "go", "a": 1, "b": 2}
    g.heard({"type": "rb_rule", "h": "rule1", "n": g.nonce - 1, "r": good})
    g.heard({"type": "rb_rule", "h": "other", "n": g.nonce, "r": good})
    assert list(g.rules) == ["number"]


def test_open_place_changes_nothing():
    w = fresh("knob", "tilt", "number")
    slide(w, "open", "color")
    w.run(1200)
    tap(w)
    assert list(w.game.rules) == ["number"] and not w.game.asking


def test_other_panel_gone():
    w = fresh("knob", "tilt", "number")
    del w.panels["out"]
    w.run(6000)
    assert not w.panels["in"].linked()
    slide(w, "roll", "color")
    tap(w)
    assert w.game.rules["number"].i == "tilt" and len(w.game.rules) == 1


def test_holding_the_wand_on_the_board_asks_once():
    w = fresh("show", "tilt", "color")
    body.tag = BOARD
    w.run(800)
    n = w.game.nonce
    w.run(4000)
    assert w.game.nonce == n


def test_stop_card_and_other_game_cards_end_it():
    for t in ("stop", "jump"):
        w = fresh("knob", "button", "note")
        body.button = True
        w.run(200)
        assert body.duty
        body.tag = t
        w.run(400)
        assert w.game is None and body.duty == 0 and not any([any(c) for c in body.raw]), t


def test_fast_sliding_and_the_refresh_limit():
    """Fast sliding draws once, at the end, and never breaks the refresh limit."""
    w = fresh("knob", launch=False)
    w.run(7000)
    paper = w.panels["in"].epaper
    before = paper.changes
    for n in range(3):
        for i in INPUTS:
            w.slide["in"] = "rbi:" + i
            w.run(160)
            w.slide["in"] = None
            w.run(60)
    w.slide["in"] = "rbi:shake"
    w.run(1500)
    assert paper.changes - before <= 2, paper.changes - before
    for n in range(40):
        w.slide["in"] = "rbi:" + INPUTS[n % 7]
        w.run(1000)
    assert paper.most_partials <= 5, paper.most_partials
    w.run(30000)
    assert paper.partials == 0    # left alone, it cleaned itself
    fulls = paper.fulls
    w.run(60000)
    assert paper.fulls == fulls   # and then stayed still


def test_the_pick_counts_while_the_screen_is_busy():
    w = fresh("knob", launch=False)
    slide(w, "shake", "color")
    w.run(400)
    slide(w, "tilt", "number")
    assert w.panels["in"].epaper.busy()       # still in its first full refresh
    w.run(1100)
    w.launch()
    w.run(1500)
    assert "number" in w.game.rules


def test_first_picture_is_the_pick():
    """The slow first refresh is not spent on an empty frame."""
    w = fresh("knob", launch=False)
    slide(w, "tilt", "number")
    w.run(7000)
    assert w.panels["in"].epaper.changes == 1 and w.panels["in"].plan.shown[1] == "tilt"


def test_stuck_screen_starts_again():
    w = fresh("knob", launch=False)
    w.run(7000)
    p = w.panels["in"]
    p.epaper.jam = True
    w.slide["in"] = "rbi:roll"
    w.run(17000)
    p.epaper.jam = False
    w.run(8000)
    assert p.plan.shown[1] == "roll" and not p.drawing, p.plan.shown


def test_knob_unplugged_and_restarted():
    w = fresh("knob", "tilt", "number", launch=False)
    w.knob.gone = True
    w.run(300)
    w.knob.gone = False
    w.knob.count = 900
    w.run(300)
    assert w.panels["out"].rules.values() == [1, 25]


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
    assert set(ruleboard.TOP) == set(OUTPUTS) - {"open"} == set(STOPS)
    assert set(ruleboard.ENDS) == set(INPUTS) - {"open"}
    for o in STOPS:
        assert STOPS[o][-1] == ruleboard.TOP[o], o
        for k in ("go", "if"):
            assert all([v in STOPS[o] for v in START[k][o]]), (k, o)
    import pictures
    assert set(pictures._INPUT) == set(INPUTS) - {"open"}
    assert [tuple(s) for s in ruleboard.SHAPES] == [tuple(s) for s in pictures.SHAPES]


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
