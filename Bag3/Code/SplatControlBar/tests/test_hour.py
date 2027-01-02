"""One simulated hour: python3 tests/test_hour.py [seed [minutes]]. Takes about 2 minutes.
12 Splats, a bar game, a wand with 2 of the Splats. Splats leave and come back, serial
messages get lost or damaged, the cable is off for 4 s, each board restarts once.
How often things go wrong is chosen here, not measured."""
from fake_boards import World, game
from fakes import Random, check, clock, done
from fake_wand import Wand
import contextlib
import io
import sys
import bar_config as cfg
from fake_air import Air

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1
MINUTES = int(sys.argv[2]) if len(sys.argv) > 2 else 60
MIN = 60_000
SOON_MS = 1500           # a press that comes later than this counts as missing

LOG = type(sys)("bar_log")
LOG.got = []             # (ms, spot) of every press the game got
sys.modules["bar_log"] = LOG
game("hour", """import bar_log
def play(bar):
    bar_log.bar = bar
    bar.color(bar.spots(), 'turnblue')
    n = 0
    while True:
        for kind, who, data in bar.tick():
            if kind == 'press':
                bar_log.got.append((bar.ms(), who))
                bar.color(who, 'turngreen')
                bar.sound(who, 'cat') if n % 2 else bar.note(who, 'note_c')
                n += 1
                bar.share({'n': n})
            elif kind in ('release', 'joined'):
                bar.color(who, 'turnblue')
""")

rnd = Random(SEED * 977)
w = World(step_ms=4, seed=SEED, air=Air(lost=5, twice=3, late=5, seed=SEED))
wand = None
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

taps = []                # [ms, spot, must it arrive?]
hands = {}               # Splat number -> [ms of the next move, is it down?]
away = {}                # Splat number -> ms of its return
wand_got = []
where = []               # the spots of the wand's Splats
drops = backs = 0
next_leave = 0
children = False


def steady(spot):
    far = w.main.far if w.main else None
    return bool(far and w.bt and w.main.link.up and w.bt.link.up and spot in far.up
                and not w.u_bt.tx.cut and w.main.bar and not w.main.bar._loading and w.bt.bar.links[spot].ready)


def play(now):
    global next_leave, drops, backs
    while wand and wand.got:
        e = wand.got.pop(0)
        if e[0] == "press":
            wand_got.append((now, where[e[1]]))
        elif e[0] == "off":
            print(f"  the wand lost its Splats: {e[1]}", file=sys.stderr)
    m = wand and w.main and w.main.relay.members.get(wand.me)
    if m:
        where[:] = m.share.spots
    if not children:
        return
    for i, s in enumerate(w.ble.splats):
        h = hands.setdefault(i, [now + rnd.below(3000), False])
        if now >= h[0]:
            h[1] = not h[1]
            h[0] = now + (80 + rnd.below(300) if h[1] else 400 + rnd.below(3000))
            if i in away:
                h[1] = False
                continue
            spot = w.bt.bar._spot_of(s.addr) if w.bt else None
            if h[1] and spot is not None:
                # Not one whose connection has ended or is about to: it left and came back,
                # and the board has not noticed yet.
                taps.append([now, spot, steady(spot) and s.conn is not None and s.lost_at is None])
            w.ble.press(s, h[1])
    if now >= next_leave:
        next_leave = now + 30_000 + rnd.below(60_000)
        i = rnd.below(12)
        if i not in away:
            drops += 1
            away[i] = now + 1000 + rnd.below(60_000)
            w.ble.leave(w.ble.splats[i])
            for t in taps[-30:]:         # it left right after this press
                if t[1] == (w.bt.bar._spot_of(w.ble.splats[i].addr) if w.bt else None) and now - t[0] < 100:
                    t[2] = False
    for i in [i for i in away if now >= away[i]]:
        del away[i]
        backs += 1
        w.ble.come_back(w.ble.splats[i])


def trouble(what):
    """Presses around a restart may get lost: on purpose (SPEC.md)."""
    now = clock.ticks_ms()
    for t in taps[-60:]:
        if now - t[0] < 400:
            t[2] = False
    print(f"  {(now - began) / MIN:4.1f} min: {what}")


def settle():
    w.run(5000, lambda: w.up() < 8)      # first they are gone
    w.run(60_000, lambda: w.main and w.up() + len(away) >= 12)


w.every_ms.append(play)
talk = io.StringIO()
with contextlib.redirect_stdout(talk):
    w.run(60_000, lambda: w.up() == 12)
    wand = Wand(w.air, 101, 2, every=1)
    w.wands.append(wand)
    w.run(3000)
    w.start("hour")
    w.run(1000)
began = clock.ticks_ms()
next_leave = began + 20_000
check(w.up() == 12 and w.main.running == "hour" and len(LOG.bar.spots()) == 10, "12 Splats: 10 in the game, 2 with a wand")
children = True
for part, what in enumerate(("bt", "cable", "main", None)):
    with contextlib.redirect_stdout(talk):
        w.run(MINUTES * MIN // 4 - 5000)
    if what == "bt":
        trouble("the Bluetooth board restarts")
        w.restart_bt()
    elif what == "cable":
        trouble("the serial cable is off for 4 s")
        w.u_main.tx.cut = w.u_bt.tx.cut = True
        with contextlib.redirect_stdout(talk):
                w.run(4000)
        trouble("and on again")
        w.u_main.tx.cut = w.u_bt.tx.cut = False
    elif what == "main":
        trouble("the main board restarts")
        w.main_reset_at = clock.ticks_ms() + 1
        with contextlib.redirect_stdout(talk):
            w.run(12000)          # the wand has asked again by then
            w.start("hour")              # the teacher starts the game again
    with contextlib.redirect_stdout(talk):
        t = clock.ticks_ms()
        settle()
    if what:
        print(f"           all Splats that are here are back after {(clock.ticks_ms() - t) / 1000:.1f} s")
children = False
for s in w.ble.splats:
    if s.down:
        w.ble.press(s, False)
with contextlib.redirect_stdout(talk):
    for i in list(away):
        w.ble.come_back(w.ble.splats[i])
        del away[i]
    w.run(60_000, lambda: w.up() == 12)
    w.run(3000)

got = sorted(LOG.got + wand_got)
waits, open_, free = [], {}, []
for t in taps:
    open_.setdefault(t[1], []).append(t)
for at, spot in got:                     # each belongs to the last press before it
    mine = [t for t in open_.get(spot, ()) if at - SOON_MS <= t[0] <= at]
    if mine:
        open_[spot].remove(mine[-1])
        waits.append(at - mine[-1][0])
    else:
        free.append((at, spot))
missing = [((t[0] - began) / MIN, t[1]) for left in open_.values() for t in left if t[2]]
waits.sort()
must = sum(t[2] for t in taps)
print(f"  {(clock.ticks_ms() - began) / MIN:.1f} min, {len(taps)} presses ({must} on a Splat in use), {len(got)} arrived, "
      f"{len(wand_got)} of them at the wand")
print(f"  press to game: half within {waits[len(waits) // 2]} ms, 99% {waits[len(waits) * 99 // 100]} ms, slowest {waits[-1]} ms")
print(f"  {drops} times a Splat left; serial messages lost {faults['lost']}, damaged {faults['damaged']}; "
      f"slowest main loop {w.slowest} ms")
check(not missing, f"no press on a Splat in use is missing {missing[:5]}")
check(not free, f"no press is made up or doubled {free[:5]}")
check(drops >= MINUTES // 2 and w.up() == 12, "every Splat that left is back at the end")
check(len({bytes(a) for a in w.main.addrs}) == 12 and w.main.addrs == w.bt.bar.addrs(), "12 spots, 12 different Splats, both boards agree")
check(w.bt_boots == 2 and w.main_boots == 2, f"each board started twice, no more ({w.bt_boots}, {w.main_boots})")
check(w.main.running == "hour" and len(w.main.relay.game) == 10 and len(w.main.relay.holders()) == 1, "the game and the wand still have their Splats")
check("FAIL" not in talk.getvalue() and "Traceback" not in talk.getvalue(), "no error on either board")
done("hour")
