"""The sharing rules (SPEC.md section 2), one by one: python3 tests/test_rules.py [name ...]
Both real programs run. What is checked is what a child or teacher can see: colors, lights,
messages and what a game is told. An error in one rule's test doesn't stop the others."""
from fake_boards import World, game, tmp
import fake_air
from fakes import check, clock, done, machine
import contextlib
import io
import json
import os
import sys
import traceback
import types
import bar_config as cfg
import bar_main
import device_cfg
from fake_wand import Wand
from splat_api import COLOR_RGB

GAME = [n for n in sorted(COLOR_RGB) if n not in ("turnoff", "turnwhite")][:12]   # by the game's number
OFF, WHITE = COLOR_RGB["turnoff"], COLOR_RGB["turnwhite"]
LOG = types.ModuleType("bar_log")
LOG.got, LOG.runs, LOG.C = [], [], GAME
LOG.here = lambda bar: (bar.splats if hasattr(bar, "splats") else bar.spots)()
sys.modules["bar_log"] = LOG
# Colors only at the start: later colors have to come from the bar itself.
PLAY = """
import bar_log
def play(bar):
    bar_log.bar = bar
    bar_log.runs.append(NAME)
    for i in bar_log.here(bar):
        bar.color(i, bar_log.C[i])
    while True:
        bar_log.got += bar.tick()
"""


def put(name, line):
    game(name, f"{line}\nNAME = '{name}'" + PLAY)


for n in (1, 2, 3, 5, 6, 8, 10, 11, 12):
    put(f"need{n}", f"BAR_SPLATS = {n}        # a comment")
for name, line in (("none", ""), ("zero", "BAR_SPLATS = 0"), ("much", "BAR_SPLATS = 13"), ("word", "BAR_SPLATS = 'six'"),
                   ("sum", "BAR_SPLATS = 3 + 3")):
    put("bad_" + name, line)


def world(on=12, more=0):
    """`on` Splats are connected, number n at light n; `more` are switched off."""
    LOG.got, LOG.runs = [], []
    w = World(splats=on + more)
    for s in w.ble.splats:
        s.here = False
    w.run(4000)
    for i, s in enumerate(w.ble.splats[:on]):
        w.ble.come_back(s)
        w.run(9000, lambda: w.up() == i + 1)
    assert [a and a[5] for a in w.main.addrs[:on]] == list(range(1, on + 1)), w.main.addrs
    return w


def wand(w, n, count, **k):
    a = Wand(w.air, n, count, **k)
    w.wands.append(a)
    w.run(2500, lambda: a.ready() or a.off())
    for i in range(count if a.ready() else 0):
        a.bar.color(i, GAME[11 - i])
    w.run(300)
    return a


def start(w, name, ms=700):
    w.start(name)
    w.run(ms)


def lights(w, a):
    """The lights (1 to 12) of a wand's Splats, by its own numbers. None: a gap."""
    m = w.main.relay.members.get(a.me)
    return [None if s is None or s not in w.main.far.up else s + 1 for s in m.share.spots] if m else []


def game_lights(w):
    """The same for the bar game, from the colors its numbers have."""
    shown = {w.ble.at(x).color: i + 1 for i, x in enumerate(w.main.addrs) if x and i in w.main.far.up}
    return [shown.get(COLOR_RGB[c]) for c in GAME]


def dark(w, *which):
    return all(w.splat(i - 1).color == OFF for i in which)


def free(w):
    """How many Splats a wand that asks for too many is told."""
    a = Wand(w.air, 250, 12)
    w.wands.append(a)
    w.run(1500)
    w.wands.remove(a)
    return a.bar.free if a.off() == ["full"] else 12


def reds(w, ms):
    """How often all arms flashed red."""
    seen = [0, False]

    def look(now):
        px = [w.np.led(i) for i in range(96) if i % 8 != 7]
        red = all(r > 20 and not g and not b for r, g, b in px)
        seen[0] += red and not seen[1]
        seen[1] = red
    w.every_ms.append(look)
    w.run(ms)
    w.every_ms.remove(look)
    return seen[0]


def knob(w, picks, name, wait=12000):
    """Pick these lights and choose from the menu, then wait until the pointer is gone."""
    def press(after):
        w.twist.press()
        w.run(80)
        w.twist.release()
        w.run(after)
    menu = w.main.menu
    w.twist.turn(1)
    w.run(60)
    for p in picks:
        w.twist.turn(p - 1 - menu.pointer)       # every light has a Splat here
        w.run(60)
        assert menu.pointer == p - 1, menu.pointer
        press(600)
    press(120)
    press(100)
    assert menu.mode == "menu", menu.mode
    w.twist.turn([m[0] for m in cfg.MENU].index(name) - menu.item)
    w.run(60)
    press(300)
    w.run(wait, lambda: menu.mode == "idle")
    w.run(300)


def told(kind=None):
    return [e[:2] for e in LOG.got if kind in (None, e[0])]


# ─── A1, A2: numbers, and starting ────────────

def a1_exact_number():
    w = world()
    start(w, "need6")
    check(game_lights(w)[:7] == [1, 2, 3, 4, 5, 6, None], "a game that needs 6 gets 6, no more")
    a = wand(w, 101, 3)
    check(lights(w, a) == [7, 8, 9], "a wand that asks while it runs gets 3 of the others")


def a1_given_back():
    w = world()
    a = wand(w, 101, 4)
    start(w, "need6")
    LOG.got.clear()
    a.bar.close()
    w.run(1500)
    check(not LOG.got and len(LOG.here(LOG.bar)) == 6 and dark(w, 1, 2, 3, 4) and free(w) == 6,
          "Splats given back are available, and don't join the running game")


def a1_no_valid_number():
    w = world(3)
    for name in ("none", "zero", "much", "word", "sum"):
        LOG.runs.clear()
        w.start("bad_" + name)
        n = reds(w, 2500)
        check(not LOG.runs and n == 2, f"no valid number ({name}): it doesn't start, the arms pulse red {n} times")


def a2_enough():
    w = world()
    start(w, "need6")
    start(w, "need10")
    check(LOG.runs == ["need6", "need10"] and game_lights(w)[:11] == list(range(1, 11)) + [None] and free(w) == 2,
          "the running game's Splats count: one that needs 10 takes over")


def a2_too_few():
    w = world()
    a = wand(w, 101, 4)
    start(w, "need6")
    was = game_lights(w)
    for name in ("need10", "bad_none"):
        LOG.got.clear()
        w.start(name)
        n = reds(w, 2500)
        w.tap(was[0] - 1)
        check(LOG.runs == ["need6"] and n == 2 and told() == [("press", 0), ("release", 0)] and game_lights(w) == was and not a.off(),
              f"{name}: {n} red pulses, and the running game goes on as it was")


def a2_unknown_game():
    w = world()
    a = wand(w, 101, 4)
    start(w, "need6")
    start(w, "only_on_wands")
    check(w.main.running is None and dark(w, *range(5, 13)) and lights(w, a) == [1, 2, 3, 4] and free(w) == 8,
          "a game the bar doesn't have ends the bar's; the wand keeps its Splats")


def a2_start_again():
    w = world()
    a = wand(w, 101, 4)
    start(w, "need10", 400)
    a.bar.close()
    w.run(200)
    start(w, "need10")
    check(LOG.runs == ["need10"], "Start works again 0.6 s after a refused one")


# ─── A3: lights ───────────────────────────────

def a3_order_and_pairing():
    w = world(5, 2)
    start(w, "need3")
    w.ble.come_back(w.ble.splats[6])
    w.run(9000, lambda: w.up() == 6)
    w.ble.come_back(w.ble.splats[5])
    w.run(9000, lambda: w.up() == 7)
    w.run(300)
    check([x and x[5] for x in w.main.addrs[:8]] == [1, 2, 3, 4, 5, 7, 6, None],
          "new Splats join during a game, each at the first open light")
    check(not told("joined") and dark(w, 6, 7), "but they don't join the game")


def a3_light_shows_holder():
    w = world(4)
    a = wand(w, 101, 2)
    start(w, "need2")
    at = list(w.main.addrs)
    knob(w, (1, 3), "switch")
    mine, games = COLOR_RGB[GAME[11]], COLOR_RGB[GAME[0]]
    check(w.main.addrs == at and w.splat(0).color == games and w.splat(2).color == mine and lights(w, a) == [3, 2],
          "Splats that changed hands stay at their lights, with the new holder's colors")
    check([tuple(w.main.far.leds[i][:3]) for i in (0, 2)] == [games, mine], "and the lights show those")


def a3_spot_held():
    w = world(5, 1)
    w.ble.leave(w.ble.splats[1])
    w.run(15000)
    w.ble.come_back(w.ble.splats[5])
    w.run(9000, lambda: w.up() == 5)
    check([x and x[5] for x in w.main.addrs[:6]] == [1, 2, 3, 4, 5, 6], "a lost Splat's light is held while others are open")


def a3_all_taken():
    w = world(12, 1)
    new = w.ble.splats[12]
    w.ble.come_back(new)
    w.run(13000)
    check(w.up() == 12 and [x[5] for x in w.main.addrs] == list(range(1, 13)), "12 connected: a new Splat is ignored")
    w.ble.leave(w.ble.splats[7])
    w.run(3000)
    w.ble.leave(w.ble.splats[2])
    w.run(6500)
    check(w.main.addrs[7][5] == 8, "a light is held for 10 s though a new Splat is waiting")
    w.ble.press(new, True)
    w.ble.press(new, False)
    w.run(6000, lambda: w.main.addrs[7][5] != 8)
    w.run(200)
    check([x[5] for x in w.main.addrs] == [1, 2, 3, 4, 5, 6, 7, 13, 9, 10, 11, 12], "then the new one gets that of the Splat gone longest")
    w.ble.come_back(w.ble.splats[7])
    w.run(15000, lambda: w.up() == 12)
    check(w.up() == 12 and w.main.addrs[2][5] == 8, "the forgotten one is a new Splat now")


def a3_power():
    """start() itself, with a made-up chip: it is stopped once the spots are decided."""
    class Done(BaseException):
        pass

    class Pin:
        IN, OUT, PULL_UP, OPEN_DRAIN = 0, 1, 2, 7

        def __init__(self, *a, **k):
            if a[0] == cfg.RESET_PIN:
                raise Done()

    class RTC:
        kept = b""

        def memory(self, d=None):
            if d is None:
                return RTC.kept
            RTC.kept = d
    import espnow_manager
    was = bar_main.SPOTS_FILE, espnow_manager.ESPNowManager, dict(machine.__dict__)
    bar_main.SPOTS_FILE = tmp + "/start.json"
    espnow_manager.ESPNowManager = lambda: types.SimpleNamespace(init=lambda: None)
    sys.modules.setdefault("neopixel", types.ModuleType("neopixel"))
    PWRON, HARD, WDT = 1, 2, 3
    machine.Pin, machine.RTC, machine.SoftI2C = Pin, RTC, lambda **k: None
    machine.PWRON_RESET, machine.HARD_RESET, machine.WDT_RESET = PWRON, HARD, WDT
    try:
        for cause, power_was_off, kept, what in (
                (PWRON, True, False, "switched on: no light is taken"), (WDT, False, True, "the watchdog: the lights stay"),
                (HARD, False, True, "a crash or machine.reset(): they stay"), (PWRON, False, True, "a short dip in the power: they stay"),
                (PWRON, True, False, "switched off and on again: none is taken")):
            with open(bar_main.SPOTS_FILE, "w") as f:
                f.write("[]")
            if power_was_off:
                RTC.kept = b""
            machine.reset_cause = lambda: cause
            try:
                bar_main.start()
            except Done:
                pass
            check(os.path.exists(bar_main.SPOTS_FILE) == kept, what)
    finally:
        bar_main.SPOTS_FILE, espnow_manager.ESPNowManager = was[:2]
        machine.__dict__.clear()
        machine.__dict__.update(was[2])


def a3_restart():
    w = world(3)
    w.main_reset_at = clock.ticks_ms() + 1
    w.run(9000, lambda: w.main_boots == 2 and w.up() == 3)
    check(w.main_boots == 2 and [x and x[5] for x in w.main.addrs[:4]] == [1, 2, 3, None], "a restart by itself: every Splat has its light")


# ─── A4: a lost Splat ─────────────────────────

def a4_game():
    w = world(7)
    start(w, "need5")
    LOG.got.clear()
    s = w.ble.splats[2]
    w.ble.leave(s)
    w.run(3500, lambda: told())
    check(told() == [("left", 2)] and LOG.here(LOG.bar) == [0, 1, 3, 4], "1: the game is told at once, and goes on with one fewer")
    LOG.bar.color(2, "turnwhite")
    w.ble.come_back(s)
    w.run(6000, lambda: len(told()) > 1)
    w.run(300)
    check(told() == [("left", 2), ("joined", 2)] and s.color == WHITE, "2: back soon, it has its number and last color")
    LOG.bar.color(2, GAME[2])
    LOG.got.clear()
    w.ble.leave(s)
    w.run(3500, lambda: told())
    t = clock.ticks_ms()
    w.run(9500)
    check(told() == [("left", 2)], "3: for 10 s nobody takes its place")
    w.run(3000, lambda: len(told()) > 1)
    t = clock.ticks_ms() - t
    w.run(300)
    check(told() == [("left", 2), ("joined", 2)] and 9900 <= t < 10600 and game_lights(w)[:5] == [1, 2, 6, 4, 5],
          f"3, 4: after {t} ms an available one has its number and color, at its own light")
    w.tap(5)
    check(told("press") == [("press", 2)], "its presses are that number's")
    w.ble.come_back(s)
    w.run(9000, lambda: w.up() == 7)
    w.run(500)
    check(w.up() == 7 and dark(w, 3) and w.main.addrs[2] == s.addr and len(told("joined")) == 1 and free(w) == 2,
          "6: the replaced one is available again, at its old light")


def a4_wand():
    w = world(5)
    a = wand(w, 101, 3)
    a.got.clear()
    a.bar.color(1, "turnwhite")
    w.run(200)
    w.ble.leave(w.ble.splats[1])
    w.run(3500, lambda: a.got)
    w.run(9500)
    check(a.got == [("lost", 1)] and lights(w, a) == [1, None, 3], "a wand is told at once too")
    w.run(3000, lambda: len(a.got) > 1)
    w.run(300)
    check(a.got == [("lost", 1), ("back", 1)] and lights(w, a) == [1, 4, 3] and w.splat(3).color == WHITE,
          "and gets another Splat after 10 s, same number and color")


def a4_new_one():
    for taken in (False, True):
        n = 12 if taken else 5
        w = world(n, 1)
        start(w, f"need{n}")
        LOG.got.clear()
        w.ble.leave(w.ble.splats[1])
        w.run(16000)
        check(told() == [("left", 1)], "5: with no other Splat the gap stays")
        w.ble.come_back(w.ble.splats[n])
        w.run(9000, lambda: len(told()) > 1)
        w.run(300)
        at = 2 if taken else 6
        check(told() == [("left", 1), ("joined", 1)] and game_lights(w)[1] == at and w.main.addrs[at - 1] == w.ble.splats[n].addr,
              f"3: a new one fills it, at light {at}" + (", as no other is open" if taken else ""))


def a4_oldest_gap_first():
    w = world(8)
    a, b = wand(w, 101, 2), wand(w, 102, 3)
    start(w, "need3")
    LOG.got.clear()
    for s in (4, 1, 6):                  # b's number 2, a's number 1, the game's number 1
        w.ble.leave(w.ble.splats[s])
        w.run(2000)
    w.run(12000)
    w.ble.come_back(w.ble.splats[6])
    w.run(9000, lambda: w.up() == 6)
    w.run(300)
    check(told("joined") == [("joined", 1)], "a Splat that is back at its own empty place stays there")
    knob(w, (8,), "release")             # the game's number 2
    check(lights(w, b) == [3, 4, 8] and lights(w, a) == [1, None], "5: the oldest gap gets the first available Splat")
    c = wand(w, 103, 1)
    check(c.off() == ["full"], "a wand that asks gets none while gaps are open")
    start(w, "only_on_wands")
    w.run(1000)
    check(lights(w, a) == [1, 6] and free(w) == 1, "then the next gap, and only the last one is available")


def a4_release_is_no_gap():
    w = world(6)
    a = wand(w, 101, 2)
    start(w, "need2")
    LOG.got.clear()
    knob(w, (1,), "release")
    knob(w, (3,), "release")
    w.run(12000)
    check(lights(w, a) == [None, 2] and told() == [("left", 0)] and not a.off() and free(w) == 4, "7: Release leaves no gap to fill")


# ─── A5: numbers ──────────────────────────────

def a5_numbers():
    w = world()
    a = wand(w, 101, 4)
    start(w, "need6")
    check(LOG.here(LOG.bar) == [0, 1, 2, 3, 4, 5] and game_lights(w)[:6] == [5, 6, 7, 8, 9, 10], "a game's numbers are 0 to 5, at lights 5 to 10")
    w.tap(6)
    check(told() == [("press", 2), ("release", 2)], "presses have them too")
    LOG.got.clear()
    a.got.clear()
    for i in (4, 0):
        w.ble.press(w.splat(i), True)
    w.run(200)
    knob(w, (5, 1), "switch")
    check(told() == [("press", 0), ("release", 0), ("left", 0), ("joined", 0)], f"switched while pressed: release, left, joined {told()}")
    check(a.got == [("press", 0), ("release", 0), ("lost", 0), ("back", 0)], f"the same for the wand {a.got}")
    for i in (4, 0):
        w.ble.press(w.splat(i), False)
    w.run(300)
    check(len(LOG.got) == 4 and len(a.got) == 4, "letting go is no second release")


def a5_taken_while_pressed():
    w = world(4)
    a = wand(w, 101, 2)
    start(w, "need2")
    LOG.got.clear()
    a.got.clear()
    for i in (0, 2):
        w.ble.press(w.splat(i), True)
    w.run(200)
    knob(w, (1, 3), "release")
    check(told() == [("press", 0), ("release", 0), ("left", 0)] and a.got == [("press", 0), ("release", 0), ("lost", 0)],
          f"taken away while pressed: both still get the release {told()} {a.got}")


# ─── A6: the knob ─────────────────────────────

def a6_menu():
    check([m[0] for m in cfg.MENU] == ["switch", "release", "reset", "unpair", "cancel"] and cfg.MENU_START == "switch",
          "the five entries, Switch first")


def a6_switch():
    w = world(6)
    a = wand(w, 101, 2)
    start(w, "need2")
    knob(w, (2, 4), "switch")
    check(lights(w, a) == [1, 4] and game_lights(w)[:2] == [3, 2] and w.splat(3).color == COLOR_RGB[GAME[10]], "a wand and a game trade")
    knob(w, (1, 4), "switch")
    check(lights(w, a) == [4, 1] and w.splat(0).color == COLOR_RGB[GAME[10]], "two of one wand trade numbers and colors")
    knob(w, (3, 6), "switch")
    check(game_lights(w)[:2] == [6, 2] and dark(w, 3) and free(w) == 2, "with an available one")
    LOG.got.clear()
    w.ble.leave(w.ble.splats[4])
    w.run(4000)
    knob(w, (5, 6), "switch", 0)
    check(told() == [("left", 0)], f"with a disconnected one: the game has a gap {told()}")
    w.run(12000, lambda: len(told()) > 1)
    w.run(300)
    check(told() == [("left", 0), ("joined", 0)] and game_lights(w)[:2] == [3, 2] and dark(w, 6), "which is filled as any other")


def a6_switch_nothing():
    w = world(6)
    a = wand(w, 101, 2)
    start(w, "need2")
    LOG.got.clear()
    a.got.clear()
    colors = [w.splat(i).color for i in range(6)]
    for picks in ((), (1,), (1, 2, 3), (5, 6)):
        knob(w, picks, "switch")
        check(not LOG.got and not a.got and [w.splat(i).color for i in range(6)] == colors, f"Switch with {picks} picked: nothing happens")


def a6_release_reset_unpair():
    w = world(6)
    a = wand(w, 101, 3)
    knob(w, (1,), "release")
    check(lights(w, a) == [None, 2, 3] and dark(w, 1) and w.up() == 6 and free(w) == 4, "Release: available, and still connected")
    a.got.clear()
    n = w.ble.connects
    knob(w, (2,), "reset")
    w.run(5000, lambda: w.up() == 6)
    w.run(300)
    check(w.ble.connects == n + 1 and a.got == [("lost", 1), ("back", 1)] and lights(w, a) == [None, 2, 3] and w.splat(1).color == COLOR_RGB[GAME[10]],
          "Reset: it reconnects, and its holder keeps it")
    knob(w, (3,), "unpair")
    w.run(20000)
    check(w.main.addrs[2] is None and w.up() == 5 and lights(w, a) == [None, 2, None] and free(w) == 4,
          "Unpair: its light is open, it stays away, and the gap is not filled")
    w.run(25000)
    away = w.up() == 5
    w.run(25000, lambda: w.up() == 6)
    check(away and w.main.addrs[2] and w.main.addrs[2][5] == 3, "after 60 s it may join again")
    a.got.clear()
    knob(w, (1, 2), "cancel")
    check(not a.got and w.up() == 6, "Cancel: nothing")


# ─── B2: the class label ──────────────────────

def b2_claim_card():
    with open(device_cfg.PATH, "w") as f:
        f.write("{}")
    w = world(6)
    say = w.teacher.enow.send

    def teacher(**d):
        say(fake_air.BROADCAST, json.dumps(d), False)
        w.run(700)
    a = wand(w, 101, 2, cls="beef")
    teacher(type="start_game", name="need2", cls="beef")
    check(LOG.runs == ["need2"], "without a label it obeys every class")
    w.nfc.put("claim@7a3f")
    n = reds(w, 2500)
    w.nfc.lift()
    w.run(1500)
    check(n == 0 and device_cfg.load().get("cls") == "7a3f", "the card is taken and saved")
    check(a.off() == ["old"], "a wand of another class loses its Splats and is told")
    teacher(type="stop", cls="beef")
    check(w.main.running == "need2", "another class's Stop does nothing now")
    teacher(type="stop", cls="7a3f")
    check(w.main.running is None, "its own does")
    b, c = wand(w, 102, 2, cls="7a3f"), wand(w, 103, 2, cls="beef")
    check(b.ready() and not c.ready(), "only wands of its class find it")
    w.nfc.put("claim@", b"\x04\x09\x09\x09")
    n = reds(w, 2500)
    check(n == 2 and device_cfg.load().get("cls") == "7a3f", "a claim card without an id: two red pulses, nothing changes")


# ─── The example of the work package ──────────

def example():
    w = world(12, 1)
    a = wand(w, 101, 4)
    check(lights(w, a) == [1, 2, 3, 4], "1. wand A asks for 4: lights 1 to 4")
    start(w, "need6")
    check(game_lights(w)[:7] == [5, 6, 7, 8, 9, 10, None] and free(w) == 2, "2. a bar game that needs 6: lights 5 to 10, 2 available")
    b = wand(w, 102, 3)
    check(b.off() == ["full"], "3. wand B asks for 3: full")
    LOG.got.clear()
    a.bar.close()
    w.run(500)
    check(free(w) == 6 and len(LOG.here(LOG.bar)) == 6 and not LOG.got, "4. wand A finishes: 6 available, the bar game stays at 6")
    w.wands.remove(b)
    b = wand(w, 102, 3)
    check(lights(w, b) == [1, 2, 3], "5. wand B asks for 3 again: lights 1 to 3")
    start(w, "only_on_wands")
    check(free(w) == 9, "6. the bar game ends: 9 available")
    knob(w, (2, 4), "switch")
    check(lights(w, b) == [1, 4, 3] and dark(w, 2), "7. Splats 2 and 4 switched: wand B has 1, 3 and 4; Splat 2 is available")
    b.got.clear()
    runs = len(LOG.runs)
    w.start("need10")
    n = reds(w, 2500)
    w.tap(3)
    check(n == 2 and len(LOG.runs) == runs and b.got == [("press", 1), ("release", 1)], "8. a bar game that needs 10: refused, wand B keeps playing")
    dead = w.ble.splats[2]
    w.ble.leave(dead)
    w.run(9500)
    early = lights(w, b)
    w.run(4000)
    check(early == [1, 4, None] and lights(w, b) == [1, 4, 2] and w.main.addrs[2] == dead.addr,
          "9. Splat 3 dies: after 10 s wand B has 1, 2 and 4; light 3 is held")
    w.ble.come_back(w.ble.splats[12])
    w.run(9000, lambda: w.up() == 12)
    w.run(300)
    check(w.main.addrs[2] == w.ble.splats[12].addr and dead.addr not in w.main.addrs and lights(w, b) == [1, 4, 2] and dark(w, 3),
          "10. a new Splat: position 3, available; the dead one is forgotten")


for f in [f for n, f in list(globals().items()) if n[:3] in ("a1_", "a2_", "a3_", "a4_", "a5_", "a6_", "b2_", "exa")]:
    if sys.argv[1:] and not any(f.__name__.startswith(a) for a in sys.argv[1:]):
        continue
    print(f"# {f.__name__}")
    talk, err = io.StringIO(), None
    try:
        with contextlib.redirect_stdout(talk):
            f()
    except (Exception, SystemExit) as e:
        err = e
    print("\n".join([x for x in talk.getvalue().split("\n") if x.startswith(("  ok ", "  FAIL "))]))
    if err:
        last = traceback.extract_tb(err.__traceback__)[-1]
        check(False, f"{f.__name__} ran to its end: {err!r} at {os.path.basename(last.filename)}:{last.lineno}")
done("rules")
