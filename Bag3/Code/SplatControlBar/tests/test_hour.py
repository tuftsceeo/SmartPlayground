"""One simulated hour: python3 tests/test_hour.py [seed [minutes]]. Takes about 3 minutes.
12 Splats and a spare, two wands that play alone, a group of two, bar games. All the time
children press, Splats leave and come back, and messages get lost or damaged on the wire
and in the air. A teacher does what a teacher does, in scenes: each rule of SPEC.md
section 2 comes up several times. The cable is off for 4 s, and each board restarts once.
How often things go wrong is chosen here, not measured."""
from fake_boards import World, game
from fakes import Random, check, clock, done
from fake_wand import Wand
import contextlib
import fake_air
import io
import json
import os
import sys
import traceback
import bar_config as cfg
from fake_air import Air
from splat_api import COLOR_RGB

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1
MINUTES = int(sys.argv[2]) if len(sys.argv) > 2 else 60
MIN = 60_000
SOON_MS = 1500           # a press that comes later than this counts as missing
WAY_MS = 400             # a press may be on its way this long
CLASS = "7a3f"

LOG = type(sys)("bar_log")
LOG.got = []             # (ms, who has the Splats, number) of every press a game got
sys.modules["bar_log"] = LOG
GAME = """import bar_log
BAR_SPLATS = %d
def play(bar):
    bar.color(bar.splats(), 'turnblue')
    n = 0
    while True:
        for kind, who, data in bar.tick():
            if kind == 'press':
                bar_log.got.append((bar.ms(), bar._has, who))
                bar.color(who, 'turngreen')
                bar.sound(who, 'cat') if n %% 2 else bar.note(who, 'note_c')
                n += 1
                bar.share({'n': n})
            elif kind in ('release', 'joined'):
                bar.color(who, 'turnblue')
"""
for n in range(1, 13):
    game(f"hour{n}", GAME % n)

rnd = Random(SEED * 977)
dice = Random(SEED * 31)
os.urandom = lambda n: bytes([dice.below(256) for _ in range(n)])       # so that a seed gives the same hour again
w = World(splats=13, step_ms=4, seed=SEED, air=Air(lost=5, twice=3, late=5, seed=SEED))
ble = w.ble
faults = {"lost": 0, "damaged": 0}


def hurt(d):
    x = rnd.below(1000)
    if x < 20:
        faults["lost"] += 1
        return b""
    if x < 30:
        faults["damaged"] += 1
        i = rnd.below(len(d))
        return d[:i] + bytes([d[i] ^ 1 + rnd.below(255)]) + d[i + 1:]
    return d


for uart in (w.u_main, w.u_bt):
    uart.tx.hurt = hurt


# ─── Every press, and who has to get it ───────

class Tap:
    def __init__(self, at, spot, has, number, to, must):
        self.at, self.spot, self.has, self.number = at, spot, has, number
        self.to = [(x, number) for x in to]      # (receiver, number): one arrival each
        self.maybe = []          # who else had this Splat soon after
        self.must = must


taps = []
new = []                         # the taps younger than SOON_MS
got = []                         # (ms, receiver, number)
hands = {}                       # Splat -> [ms of the next move, is it down?]
away = {}                        # Splat -> ms of its return
off = []                         # (wand, why)
bad = []                         # what broke a rule
plays = {}                       # wand -> the share it has heard "ready" for
done_ = {}                       # scene -> how often
drops = 0
next_leave = 0
children = calm = False          # calm: no Splat leaves by chance


def has(spot):
    """(holder, its number, [receivers])"""
    relay = w.main.relay
    h, i = relay._holder(spot)
    if h is None:
        return None, None, []
    return h, i, [h] if h is relay.game else [m.who for m in h.members if m]


def steady(spot, h):
    far, bar = w.main.far, w.main.bar
    return bool(w.bt and w.main.link.up and w.bt.link.up and spot in far.up and not w.u_bt.tx.cut
                and w.bt.bar.links[spot].ready and spot not in w.main.relay._leaving
                and (h is not w.main.relay.game or bar and bar._has is h and not bar._loading))


def watch(now):
    global new
    got.extend(LOG.got)
    del LOG.got[:]
    for a in wands:
        while a.got:
            e = a.got.pop(0)
            if e[0] == "press":
                got.append((now, a.me, e[1]))
                a.bar.color(e[1], "turnred")
            elif e[0] in ("release", "back"):
                a.bar.color(e[1], "turnyellow")
            elif e[0] == "ready":
                a.on = True
                m = w.main and w.main.relay.members.get(a.me)
                plays[a.me] = m.share if m else None
            elif e[0] == "off":
                a.on = False
                off.append((a, e[1]))
    new = [t for t in new if now - t.at <= SOON_MS]
    if not w.main:
        return
    for t in new:
        h, i, to = has(t.spot)
        if h is not t.has or i != t.number:
            if now - t.at < WAY_MS:
                t.must = False           # the Splat changed hands with the press on its way
        # Also a wand that joined its group just now.
        t.maybe += [(x, i) for x in to if (x, i) not in t.maybe and (x, i) not in t.to]
    relay = w.main.relay
    mine = [x for h in relay._holders() for x in h.spots if x is not None]
    if len(mine) != len(set(mine)):
        bad.append(f"a Splat has two holders: {mine}")
    if w.main.running and relay.game and w.main.bar and w.main.bar._has is relay.game:
        if len(relay.game.spots) != int(w.main.running[4:]):
            bad.append(f"{w.main.running} has {len(relay.game.spots)} places")


def play(now):
    global next_leave, drops
    watch(now)
    if not children:
        return
    for i, s in enumerate(ble.splats):
        h = hands.setdefault(i, [now + rnd.below(3000), False])
        if now < h[0]:
            continue
        h[1] = not h[1]
        h[0] = now + (80 + rnd.below(300) if h[1] else 400 + rnd.below(3000))
        if not s.here:
            h[1] = False
            continue
        spot = w.bt.bar._spot_of(s.addr) if w.bt else None
        if h[1] and spot is not None and w.main:
            who, number, to = has(spot)
            # Not one whose connection has ended or is about to: it left and came back,
            # and the board has not noticed yet.
            # A wand plays from its "ready" on, also after the main board's restart. Before that
            # it need not get the press, but may.
            late = [x for x in to if isinstance(x, str) and plays.get(x) is not who]
            to = [x for x in to if x not in late]
            t = Tap(now, spot, who, number, to,
                    bool(to) and steady(spot, who) and s.conn is not None and s.lost_at is None)
            t.maybe = [(x, number) for x in late]
            taps.append(t)
            new.append(t)
        ble.press(s, h[1])
    if now >= next_leave:
        next_leave = now + 30_000 + rnd.below(60_000)
        i = rnd.below(13)
        if not calm and ble.splats[i].here:
            away[i] = now + 1000 + rnd.below(60_000)
            leave(i)
    for i in [i for i in away if now >= away[i]]:
        del away[i]
        ble.come_back(ble.splats[i])


def leave(i):
    global drops
    drops += 1
    s = ble.splats[i]
    spot = w.bt.bar._spot_of(s.addr) if w.bt else None
    for t in new:                        # it left right after this press
        if t.spot == spot and clock.ticks_ms() - t.at < 100:
            t.must = False
    ble.leave(s)


def trouble(what):
    """Presses around a restart may get lost: on purpose (SPEC.md)."""
    now = clock.ticks_ms()
    for t in new:
        if now - t.at < WAY_MS:
            t.must = False
    print(f"  {(now - began) / MIN:4.1f} min: {what}")


# ─── The teacher ──────────────────────────────
# A scene is a generator: it yields ms to wait, or (ms at most, until).

wands = []
RED = []                         # when the arms flashed red for a refusal


def free():
    return w.main.relay._available()


def idle_wands():
    return [a for a in alone if not a.on]


def send(**d):
    d["cls"] = CLASS
    w.teacher.enow.send(fake_air.BROADCAST, json.dumps(d), False)


def press_start(name):
    """One message, which may get lost. The teacher sees that nothing happened, and presses
    again."""
    for _ in range(6):
        n = len(RED)
        send(type="start_game", name=name)
        yield (1500, lambda: w.main.running == name or len(RED) > n)
        if w.main.running == name or len(RED) > n:
            return
    bad.append(f"Start {name} does nothing")


def start(n):
    was = w.main.running
    yield from press_start(f"hour{n}")
    yield 300
    if w.main.running != f"hour{n}":
        bad.append(f"hour{n} did not start after {was}, {len(free())} available")


def all_here():
    """Nobody is away and nothing is open."""
    global calm
    calm = True
    for i in list(away):
        del away[i]
        ble.come_back(ble.splats[i])
    yield (90_000, lambda: w.up() == 12)
    yield 11_000
    if w.up() != 12:
        bad.append(f"only {w.up()} Splats came back")


def knob(picks, name):
    """Pick these spots and choose from the menu."""
    def press(after):
        w.twist.press()
        yield 80
        w.twist.release()
        yield after
    menu = w.main.menu
    yield (15_000, lambda: menu.mode == "idle")
    w.twist.turn(1)
    yield 60
    for p in picks:
        filled = [i for i, a in enumerate(w.main.addrs) if a]
        w.twist.turn(filled.index(p) - filled.index(menu.pointer))
        yield 60
        if menu.pointer != p:
            bad.append(f"the pointer is at {menu.pointer}, not {p}")
        yield from press(600)
    yield from press(120)
    yield from press(100)
    w.twist.turn([m[0] for m in cfg.MENU].index(name) - menu.item)
    yield 60
    if menu.mode != "menu" or cfg.MENU[menu.item][0] != name:
        bad.append(f"the menu is not at {name}")
    yield from press(300)
    for t in new:                        # pressed while the bar ended its connection
        if name in ("reset", "unpair") and t.spot in picks:
            t.must = False


def used():
    """Spots in use and connected."""
    return [x for h in w.main.relay._holders() for x in h.spots if x in w.main.far.up]


def at(spot):
    return w.main.relay._holder(spot)


def s_wand():
    """A wand asks, or ends its game."""
    a = alone[rnd.below(2)]
    if a.on:
        mine = [x for x in w.main.relay.members[a.me].share.spots if x is not None]
        a.bar.close()
        yield 2500
        a.on = False
        if a.me in w.main.relay.members or any(at(x)[0] and at(x)[0] in w.main.relay.shares and a.me in has(x)[2] for x in mine):
            bad.append("a wand's Splats are not given back")
        return
    n = 1 + rnd.below(4)
    yield from asks([a], n, "memory", None)


def asks(who, n, name, group):
    before = len(off)
    enough = len(free()) >= n
    for a in who:
        a.start(n, name, group)
        a.want = (n, name, group)
        yield 150
    yield (6000, lambda: all(a.on for a in who) or len(off) - before >= len(who))
    yield 300
    if len(off) == before and not all(a.on for a in who):
        bad.append(f"{name} {n}: no answer")
    if all(a.on for a in who):
        if len(w.main.relay.members[who[0].me].share.spots) != n:
            bad.append(f"{name} has not {n}")
        for a in who:
            a.bar.color(None, "turnyellow")
    elif enough and calm:                # else one may have left just then
        bad.append(f"{name} {n} refused with enough")


def s_group():
    """Two wands of a group share Splats."""
    if group[0].on or group[1].on:
        for a in group:
            a.bar.close()
        yield 2500
        for a in group:
            a.on = False
            if a.me in w.main.relay.members:
                bad.append("the group still has Splats")
        return
    yield from asks(group, 2 + rnd.below(2), "duo", "g1")
    m = [w.main.relay.members.get(a.me) for a in group]
    if all(m) and m[0].share is not m[1].share:
        bad.append("the group has two shares")


def s_game():
    """Another bar game, as large as fits with room for one that leaves."""
    game = w.main.relay.game
    have = len(free()) + (len([x for x in game.spots if x in w.main.far.up]) if game else 0) - w.main.relay._gaps()
    if have > 2:
        yield from start(1 + rnd.below(have - 2))


def s_refused():
    """One that needs more than there are."""
    if not w.main.relay.shares:
        yield from asks([alone[0]], 2, "memory", None)
    if not w.main.relay.shares:
        return
    was, run, n = w.main.relay.game, w.main.running, len(RED)
    had = [list(s.spots) for s in w.main.relay.shares]
    yield from press_start("hour12")
    yield 600
    if w.main.relay.game is not was or w.main.running != run or len(RED) == n or len(had) != len(w.main.relay.shares):
        bad.append(f"a refused Start changed something: {run} -> {w.main.running}")


def s_end():
    """Start of a game the bar doesn't have, then another."""
    shares = len(w.main.relay.shares)
    for _ in range(6):
        send(type="start_game", name="only_on_wands")
        yield (1000, lambda: w.main.running is None)
        if w.main.running is None:
            break
    if w.main.running or len(w.main.relay.shares) != shares:
        bad.append("a game of the wands does not end the bar's")
    yield 3000
    yield from s_game()


def card(text, uid):
    w.nfc.put(text, bytes([4, rnd.below(250), uid, 1]))
    yield 1200
    w.nfc.lift()
    yield 1000


def s_card():
    """A game's card, a claim card with the same label, or a card for a game nobody has."""
    k = rnd.below(3)
    shares = list(w.main.relay.shares)
    if k == 0:
        if len(free()) - w.main.relay._gaps() > 1:
            yield from card("hour1", 1)
            if w.main.running != "hour1":
                bad.append("the card does not start its game")
    elif k == 1:
        run = w.main.running
        yield from card(f"claim@{CLASS}", 2)
        if w.main.running != run or w.main.radio.cls != CLASS or w.main.conf.get("cls") != CLASS:
            bad.append("the claim card")
    else:
        yield from card("getcode@nowhere", 3)
        yield (20_000, lambda: w.main.next is None and not w.main.ending)
        yield 1500
        yield from s_game()
    if [s for s in shares if s not in w.main.relay.shares and any(x is not None for x in s.spots)]:
        bad.append("a card took a wand's Splats")


def s_switch():
    x = used()
    if not x:
        return
    a = x[rnd.below(len(x))]
    b = [i for i, ad in enumerate(w.main.addrs) if ad and i != a]
    b = b[rnd.below(len(b))]
    was = at(a), at(b)
    yield from knob((a, b), "switch")
    # Only if nothing else happened to them meanwhile.
    if calm and (at(b), at(a)) != was:
        bad.append(f"Switch {a} {b}")


def s_release():
    x = used()
    if x:
        a = x[rnd.below(len(x))]
        h, i = at(a)
        yield from knob((a,), "release")
        yield 500
        if at(a)[0] is h or h.spots[i] is not None:
            bad.append("Release")
        for a in wands:                  # its last Splat: that ends its game
            a.on = a.on and a.me in w.main.relay.members


def s_reset():
    x = used()
    if x:
        a = x[rnd.below(len(x))]
        was = at(a)
        yield from knob((a,), "reset")
        yield (8000, lambda: a in w.main.far.up)
        if calm and at(a) != was:
            bad.append("Reset: another holder")


def s_unpair():
    x = used()
    if x:
        a = x[rnd.below(len(x))]
        addr = w.main.addrs[a]
        h, i = at(a)
        yield from knob((a,), "unpair")
        yield 3000
        if w.main.addrs[a] == addr or h.spots[i] is not None:
            bad.append("Unpair")
        for a in wands:
            a.on = a.on and a.me in w.main.relay.members


def s_cancel():
    x = used()
    if x:
        was = [list(h.spots) for h in w.main.relay._holders()]
        yield from knob(x[:2], "cancel")
        if calm and [list(h.spots) for h in w.main.relay._holders()] != was:
            bad.append("Cancel")


def s_stop():
    """The knob held, then all begin again."""
    w.twist.press()
    yield 2600
    w.twist.release()
    yield 1500
    if w.main.relay.game or w.main.relay.shares or w.main.running:
        bad.append("holding the knob does not stop all")
    for a in wands:
        a.on = False
    yield from s_wand()
    yield from s_group()
    yield from s_game()


def s_replaced():
    """A lost Splat's place goes to an available one."""
    yield from all_here()
    game = w.main.relay.game
    if not game or not any(x is not None for x in game.spots) or len(free()) < 2:
        for a in alone:
            if a.on:
                a.bar.close()
                yield 2000
                a.on = False
        yield from start(4)
    hs = [h for h in w.main.relay._holders() if any(x in w.main.far.up for x in h.spots)]
    h = hs[rnd.below(len(hs))]
    i = [i for i, x in enumerate(h.spots) if x in w.main.far.up][0]
    spot, first = h.spots[i], free()[0]
    s = ble.at(w.main.addrs[spot])
    leave(ble.splats.index(s))
    yield 9000
    early = h.spots[i]
    yield 5000
    if early != spot or h.spots[i] != first:
        bad.append(f"replaced by an available one: {spot}, {early}, {h.spots[i]}, not {first}")
    ble.come_back(s)
    yield (20_000, lambda: w.up() == 12)
    if spot not in free():
        bad.append("the replaced one is not available")


def s_new():
    """A lost Splat's place goes to a new one: none is available."""
    global spare
    yield from all_here()
    game = w.main.relay.game
    yield from start(len(free()) + (len([x for x in game.spots if x is not None]) if game else 0))
    game = w.main.relay.game
    i = rnd.below(len(game.spots))
    spot = game.spots[i]
    s = ble.at(w.main.addrs[spot])
    leave(ble.splats.index(s))
    yield 14_000
    if game.spots[i] != spot or spot in w.main.far.up:
        bad.append("the gap is filled, but with what?")
    ble.come_back(spare)
    yield (15_000, lambda: spot in w.main.far.up)
    yield 300
    if w.main.relay.game is not game or game.spots[i] != spot or w.main.addrs[spot] != spare.addr:
        bad.append("a new Splat does not fill the gap")
    spare = s
    yield from s_game()


SCENES = (s_wand, s_group, s_game, s_refused, s_wand, s_end, s_card, s_switch, s_release, s_reset, s_wand, s_unpair, s_cancel,
          s_stop, s_replaced, s_new, s_card, s_switch, s_group)


def teacher():
    global calm
    while True:
        deck = list(SCENES)
        while deck:
            f = deck.pop(rnd.below(len(deck)))
            n = len(bad)
            # A quiet room half the time: then the result is certain, and checked.
            calm = rnd.below(2) == 0
            if calm:
                yield from all_here()
            yield from f()
            calm = False
            done_[f.__name__[2:]] = done_.get(f.__name__[2:], 0) + 1
            if len(bad) > n:
                print(f"  {(clock.ticks_ms() - began) / MIN:4.1f} min, {f.__name__[2:]}: {bad[n:]}", file=sys.stderr)
            yield 3000 + rnd.below(10_000)
            while pause:
                yield 200


show = teacher()
pause = acting = False
wake = (0, None)


def act(now):
    """Runs the teacher's scenes."""
    global wake
    if acting and w.main and (now >= wake[0] or wake[1] and wake[1]()):
        try:
            x = next(show)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            raise
        wake = (now + x[0], x[1]) if isinstance(x, tuple) else (now + x, None)


def note_red(board):
    if board is w.main:
        real = board.lights.failed

        def failed():
            RED.append(clock.ticks_ms())
            real()
        board.lights.failed = failed


w.on_boot = note_red
w.every_ms += [play, act]
talk = io.StringIO()
spare = ble.splats[12]
spare.here = False


def run(ms, until=None):
    with contextlib.redirect_stdout(talk):
        return w.run(ms, until)


def between():
    """Until the teacher has finished a scene."""
    global pause
    pause = True
    run(150_000, lambda: show.gi_yieldfrom is None and not calm and wake[1] is None and wake[0] - clock.ticks_ms() <= 200)


def settle():
    run(5000, lambda: w.up() < 8)        # first they are gone
    run(60_000, lambda: w.main and w.up() + len(away) >= 12)


run(60_000, lambda: w.up() == 12)
run(1)
alone = [Wand(w.air, 101, 2, cls=CLASS, every=1), Wand(w.air, 102, 2, cls=CLASS, every=1)]
group = [Wand(w.air, 103, 2, "duo", "g1", cls=CLASS, every=1), Wand(w.air, 104, 2, "duo", "g1", cls=CLASS, every=1)]
wands += alone + group
for a in wands:
    a.on = False
w.wands += wands
w.nfc.put(f"claim@{CLASS}", b"\x04\x01\x02\x03")
run(1500)
w.nfc.lift()
run(2500)
began = clock.ticks_ms()
next_leave = began + 20_000
check(w.up() == 12 and w.main.radio.cls == CLASS and w.main.relay.game is None, "12 Splats, and the bar has a class label")
children = acting = True
for what in ("bt", "cable", "main", None):
    pause = False
    run(MINUTES * MIN // 4 - 5000)
    between()
    acting = False
    had = [a for a in wands if a.on]
    if what == "bt":
        trouble("the Bluetooth board restarts")
        w.restart_bt()
    elif what == "cable":
        trouble("the serial cable is off for 4 s")
        w.u_main.tx.cut = w.u_bt.tx.cut = True
        run(4000)
        trouble("and on again")
        w.u_main.tx.cut = w.u_bt.tx.cut = False
    elif what == "main":
        was = w.main.running
        w.main_reset_at = clock.ticks_ms() + 1
        run(100, lambda: w.main is None)
        trouble("the main board restarts")   # now, and not when it was ordered
    t = clock.ticks_ms()
    settle()
    if what:
        print(f"           all Splats that are here are back after {(clock.ticks_ms() - t) / 1000:.1f} s")
    run(12_000)
    if had != [a for a in wands if a.on] and what:
        bad.append(f"after {what}: {len(had)} wands had Splats, now {len([a for a in wands if a.on])}")
    wake = (0, None)
    acting = what is not None
children = False
for s in ble.splats:
    if s.down:
        ble.press(s, False)
for i in list(away):
    ble.come_back(ble.splats[i])
    del away[i]
run(90_000, lambda: w.up() == 12)
run(13_000)

free_, waits = [], []
by = {}
for t in taps:
    t.left = list(t.to)
    for x in range(-1, 2):
        by.setdefault(t.at // SOON_MS + x, []).append(t)
for ms, who, number in sorted(got, key=lambda g: g[0]):
    # each belongs to the last press before it
    near = [t for t in by.get(ms // SOON_MS, ()) if ms - SOON_MS <= t.at <= ms]
    mine = [t for t in near if (who, number) in t.left]
    if mine:
        mine[-1].left.remove((who, number))
        waits.append(ms - mine[-1].at)
    else:
        mine = [t for t in near if (who, number) in t.maybe]
        if mine:
            mine[-1].maybe.remove((who, number))
        else:
            free_.append((round((ms - began) / MIN, 2), number))
missing = [(round((t.at - began) / MIN, 2), t.spot, [x[1] for x in t.left]) for t in taps if t.must and t.left]
waits.sort()
must = sum(t.must for t in taps)
print(f"  {(clock.ticks_ms() - began) / MIN:.1f} min, {len(taps)} presses ({must} on a Splat in use), {len(got)} arrived, "
      f"{len([g for g in got if isinstance(g[1], str)])} of them at wands")
print(f"  press to game: half within {waits[len(waits) // 2]} ms, 99% {waits[len(waits) * 99 // 100]} ms, slowest {waits[-1]} ms")
print(f"  {drops} times a Splat left; serial messages lost {faults['lost']}, damaged {faults['damaged']}; "
      f"slowest main loop {w.slowest} ms")
print("  scenes: " + ", ".join([f"{k} {v}" for k, v in sorted(done_.items())]))
check(not missing, f"no press on a Splat in use is missing {len(missing)} {missing[:5]}")
check(not free_, f"no press is made up or doubled {len(free_)} {free_[:5]}")
check(not bad, f"every scene went by the rules {bad[:5]}")
check(MINUTES < 60 or len(done_) == len(set(SCENES)), "every scene came up")
check(drops >= MINUTES // 3 and w.up() == 12, "every Splat that left is back at the end")
check(len({bytes(a) for a in w.main.addrs}) == 12 and w.main.addrs == w.bt.bar.addrs(), "12 spots, 12 different Splats, both boards agree")
want = {}
for h in w.main.relay._holders():
    want.update({x: h.looks[i].get(None, "turnoff") for i, x in enumerate(h.spots) if x is not None})
wrong = [x for x in range(12) if w.splat(x).color != COLOR_RGB[want.get(x, "turnoff")]]
check(not wrong, f"at the end every Splat has its holder's color, and the others are dark {wrong}")
check(w.bt_boots == 2 and w.main_boots == 2, f"each board started twice, no more ({w.bt_boots}, {w.main_boots})")
check("FAIL" not in talk.getvalue() and "Traceback" not in talk.getvalue(), "no error on either board")
done("hour")
