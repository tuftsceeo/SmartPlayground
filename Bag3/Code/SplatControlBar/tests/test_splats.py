"""The bar's Splats: sleeping, lost and returning ones: python3 tests/test_splats.py"""
import json
import fakes
from fakes import Random, check, clock, done
import fake_ble
from fake_ble import BLE, Splat
import bar_config as cfg
import bar_splats
from bar_relay import Relay
from splat_api import COLOR_RGB

COLORS = ("turnred", "turngreen", "turnblue", "turnyellow")


class Play:
    """A bar in use. Splats 0-3 are pressed by hand() on their own rhythm."""

    def __init__(self, awake, count=4):
        BLE.one = None
        self.ble = BLE()
        self.ble.splats = [Splat(i + 1, i in awake) for i in range(count)]
        self.bar = bar_splats.BarSplats(4)
        self.log = []            # (ms, spot, pressed)
        self.links = []          # (ms, spot, what)
        self.hands = {}          # splat index -> [next ms, down, period]
        self.sent = []           # (ms, splat index, pressed)
        self.waits = []          # ms from a hand to the game, matched per Splat
        self.open = {}

    def splat(self, i):
        return self.ble.splats[i]

    def spot(self, i):
        return self.bar._spot_of(self.splat(i).addr)

    def step(self):
        clock.sleep_ms(1)
        now = clock.ticks_ms()
        for i, h in self.hands.items():
            if now >= h[0]:
                h[1] = not h[1]
                h[0] = now + (120 if h[1] else h[2])
                self.ble.press(self.splat(i), h[1])
                self.sent.append((now, i, h[1]))
                self.open.setdefault(i, []).append(now)
        self.ble.run()
        self.bar.service()
        while True:
            ev = self.bar.next_press()
            if ev is None:
                break
            self.log.append((now, ev[0], ev[1]))
            for i in self.hands:
                if self.spot(i) == ev[0] and self.open.get(i):
                    self.waits.append(now - self.open[i].pop(0))
        while self.bar.changes:
            spot, what = self.bar.changes.pop(0)
            self.links.append((now, spot, what))
            if what != "lost":
                self.bar.splats[spot].color(COLORS[spot])

    def run(self, ms, until=None):
        start = clock.ticks_ms()
        while clock.ticks_ms() - start < ms:
            self.step()
            if until and until():
                break
        return clock.ticks_ms() - start

    def up(self, i):
        spot = self.spot(i)
        return spot is not None and self.bar.links[spot].ready

    def all_up(self, which):
        return all(self.up(i) for i in which)

    def play(self, which, period=300):
        now = clock.ticks_ms()
        self.hands = {i: [now + 50 * i, False, period] for i in which}
        self.sent, self.log, self.waits, self.open = [], [], [], {}

    def rest(self):
        """Let every hand go, then wait until all is told."""
        self.run(2000, lambda: not any(h[1] for h in self.hands.values()))
        self.hands = {}
        self.run(400)

    def same(self, which):
        """Every press and release reached the game, in order, at its spot."""
        return all([d for t, i, d in self.sent if i == w]
                   == [d for t, s, d in self.log if s == self.spot(w)] for w in which)


print("# Three asleep at the start, woken one by one during play")
p = Play(awake=(2,))
p.run(10000, lambda: p.all_up((2,)))
check(p.spot(2) == 0, "the only awake Splat gets spot 1")
p.play((2,))
p.run(8000)
check(p.ble.connects == 1, "sleeping Splats are never tried")
for i in (0, 3, 1):
    p.splat(i).tap()
    took = p.run(10000, lambda: p.all_up((i,)))
    check(took < 4000, f"Splat {i + 1} woken by a tap joins in {took} ms")
check([p.spot(i) for i in (2, 0, 3, 1)] == [0, 1, 2, 3], "spots fill in the order they woke")
p.rest()
check(len(p.log) > 40 and p.same((2,)), f"no press of the first one lost meanwhile ({len(p.log) // 2})")
alone = max(p.waits)
check(alone <= 60, f"and none slow: {alone} ms at most")

print("# A full bar")
extra = Splat(9)
p.ble.splats.append(extra)
p.run(5000)
check(not p.bar.searching and p.ble.connects == 4, "no search and no fifth Splat")
extra.here = False

print("# Three drop out in mid-game: one switched off, one out of range, one that sleeps")
colors = {i: p.splat(i).color for i in range(4)}
p.play(range(4))
p.run(5000)
quick = max(p.waits)
p.rest()
check(p.same(range(4)), f"four Splats at once: {len(p.log) // 2} presses, slowest {quick} ms")
p.play((2,))
tries = p.ble.connects
for i in (0, 1, 3):
    p.ble.leave(p.splat(i))
p.run(20000)
check(p.links[-3:] and all(l[2] == "lost" for l in p.links[-3:]) and len(p.bar.missing) == 3,
      "all three are reported lost")
check(p.ble.connects == tries, "none is tried while it is away")
check(p.bar.searching, "the bar keeps searching")
s = p.ble.scans[-1]
check((s[1], s[2]) == cfg.SEARCH_LIGHT, "lightly, because one is connected")
p.splat(3).here = True
p.splat(3).awake = False                 # on, but asleep
for i in (1, 0):
    p.ble.come_back(p.splat(i))
    took = p.run(10000, lambda: p.all_up((i,)))
    check(took < 4000, f"Splat {i + 1} is back in {took} ms, with another still asleep")
p.run(3000)
p.splat(3).tap()
took = p.run(10000, lambda: p.all_up((3,)))
check(took < 4000, f"the sleeping one is back {took} ms after a tap")
check([p.spot(i) for i in (2, 0, 3, 1)] == [0, 1, 2, 3], "all on their own spots")
p.run(500)
check({i: p.splat(i).color for i in range(4)} == colors, "with their own colors")
p.rest()
check(p.same((2,)), f"no press of the one that stayed was lost ({len(p.log) // 2})")
check(max(p.waits) <= 60, f"and none slow: {max(p.waits)} ms at most")
p.play(range(4))
p.run(4000)
p.rest()
check(p.same(range(4)), "all four play on")

print("# All four lost at once")
for i in range(4):
    p.ble.leave(p.splat(i))
p.run(5000)
s = p.ble.scans[-1]
check((s[1], s[2]) == cfg.SEARCH_FULL, "nobody left: full search")
for i in range(4):
    p.ble.come_back(p.splat(i))
took = p.run(15000, lambda: p.all_up(range(4)))
check(took < 8000 and [p.spot(i) for i in (2, 0, 3, 1)] == [0, 1, 2, 3], f"all back on their spots in {took} ms")

print("# One Splat that can be heard but not connected")
p.ble.leave(p.splat(0))
p.ble.leave(p.splat(1))
p.run(4000)
p.splat(0).refuses = True
p.ble.come_back(p.splat(0))
p.play((2, 3))
p.run(3000)
p.ble.come_back(p.splat(1))
took = p.run(20000, lambda: p.all_up((1,)))
check(took < 6000, f"holds up another's return for {took} ms, not 20 s")
p.rest()
check(p.same((2, 3)) and max(p.waits) <= 60, f"and slows no press: {max(p.waits)} ms at most")
p.splat(0).refuses = False
p.run(10000, lambda: p.all_up((0,)))
check(p.all_up((0,)), "it is back once it lets us")

print("# Lost while pressed; a missing announcement")
p.log = []
p.ble.press(p.splat(1), True)
p.run(300)
p.ble.leave(p.splat(1))
p.run(4000)
check([e[1:] for e in p.log] == [(3, True), (3, False)], "a press held at the loss is released")
p.ble.come_back(p.splat(1))
p.run(10000, lambda: p.all_up((1,)))
p.log = []
p.run(500)
p.splat(1).skip = 1
p.ble.press(p.splat(1), True)
p.run(900)
p.ble.press(p.splat(1), False)
p.run(900)
check([e[1:] for e in p.log] == [(3, True), (3, False)], "a press never announced is found by asking")

print("# A connect that completes just as it is given up")
q = Play(awake=())
q.splat(0).refuses = True
q.splat(0).tap()
q.run(10000, lambda: q.ble.pending)
q.run(1000)
q.bar.links[0]._give_up(clock.ticks_ms())        # gives up while pending: cancels
q.run(3)
q.splat(0).refuses = False
check(q.run(10000, lambda: q.all_up((0,))) < 9000, "a given-up connect does not block the next")
q = Play(awake=())
q.splat(0).refuses = True
q.splat(0).tap()
q.run(10000, lambda: q.ble.pending)
q.ble.late = True
q.bar.links[0]._give_up(clock.ticks_ms())
q.splat(0).refuses = False
q.run(10000, lambda: q.all_up((0,)))
check(q.all_up((0,)) and q.splat(0).conn == q.bar.links[0]._conn_handle,
      "one that completes too late is closed, and the Splat joins again")

print("# A new Splat that never works")
q = Play(awake=(0,))
q.splat(0).refuses = True
q.run(1500)
q.splat(1).tap()
q.run(20000, lambda: q.all_up((1,)))
check(q.all_up((1,)), "does not stop the next one")
q.splat(0).here = False
q.run(12000)
q.splat(2).tap()
q.splat(3).tap()
q.run(9000, lambda: q.all_up((2, 3)))
check(q.all_up((2, 3)), "and others still join")

q = Play(awake=(0,))
q.splat(0).refuses = True
q.run(20000, lambda: q.ble.connects == cfg.NEW_TRIES)
q.splat(0).refuses = False
q.run(700)
check(q.all_up((0,)) and q.ble.connects == cfg.NEW_TRIES, "one that works on its last try keeps its spot")

print("# No spot free: a new Splat takes the spot of the one away longest")
q = Play(awake=(0, 1, 2, 3))
q.run(9000, lambda: q.all_up(range(4)))
at = [q.spot(i) for i in range(4)]
new = Splat(9, False)
q.ble.splats.append(new)
q.ble.leave(q.splat(2))
q.run(2000)
q.ble.leave(q.splat(1))
q.run(4000)
new.tap()
q.run(5000)
check(q.spot(4) is None and q.ble.connects == 4, "not before one is away for 10 s")
q.run(6000, lambda: q.all_up((4,)))
check(q.spot(4) == at[2] and q.spot(2) is None and q.spot(1) == at[1], "then it has that spot, and the other is held")
q.ble.come_back(q.splat(2))
q.run(1000)
check(q.spot(2) is None, "the forgotten one waits")
q.run(12000, lambda: q.all_up((2,)))
check(q.spot(2) == at[1], "and gets the next spot that is free for it, as a new one")
q.ble.come_back(q.splat(1))
q.run(20000)
check(not q.up(1) and q.all_up((0, 2, 3, 4)), "with all connected, one more is ignored")
q.splat(1).here = False
q.ble.leave(q.splat(0))
q.run(13000)
q.splat(1).refuses = True
q.ble.come_back(q.splat(1))
q.run(4000, lambda: q.bar._before[at[0]])
check(q.bar.addrs()[at[0]] == q.splat(0).addr, "while a new one is tried, the spot still belongs to the old one")
q.ble.come_back(q.splat(0))
q.run(40000, lambda: q.all_up((0,)))
check(q.spot(0) == at[0], "one that never works gives the spot back")
q.bar.do(at[0], "unpair")
q.run(2000)
check(q.spot(0) is None, "unpair frees a spot")

print("# Pairing closed; letting go")
q = Play(awake=(0,))
q.run(9000, lambda: q.all_up((0,)))
q.bar.pairing = False
q.splat(1).tap()
q.run(5000)
check(q.spot(1) is None and not q.bar.searching, "no new Splat, and no search with nobody missing")
real, clock.sleep_ms = clock.sleep_ms, lambda ms: (real(ms), q.ble.run())
q.bar.close_all()
clock.sleep_ms = real
check(all(s.conn is None for s in q.ble.splats) and not q.ble.scan, "close_all() leaves none connected")

print("# Five minutes of drops, sleep and presses at random")
fake_ble.SLEEP_MS = 15000
p = None
q = Play(awake=(0, 1, 2, 3))
q.run(15000, lambda: q.all_up(range(4)))
home = [q.spot(i) for i in range(4)]
rnd = Random(11)
q.play((0,), 200)
drops = 0
away = {}
slowest = 0
end = clock.ticks_ms() + 300000
ok = True
while clock.ticks_ms() < end:
    q.run(200 + rnd.below(1500))
    i = 1 + rnd.below(3)
    if i in away:
        if rnd.below(3) == 0:
            q.ble.come_back(q.splat(i))
            del away[i]
    elif q.up(i) and rnd.below(4) == 0:
        q.ble.leave(q.splat(i))
        away[i] = 1
        drops += 1
    elif not q.up(i) and q.splat(i).conn is None:
        q.splat(i).tap()
    ok = ok and [q.spot(i) for i in range(4)] == home
for i in range(4):
    q.ble.come_back(q.splat(i))
took = q.run(20000, lambda: q.all_up(range(4)))
q.rest()
check(ok and drops > 30, f"{drops} drops, and every Splat kept its spot")
check(q.same((0,)), f"the Splat that stayed: all {len(q.log) // 2} presses arrived in order")
check(max(q.waits) <= 60, f"slowest {max(q.waits)} ms")
check(q.all_up(range(4)), f"all back at the end, in {took} ms")
sent = q.ble.writes

# Faults Bug Review proved in the shared driver (REVIEW.md S2, S3, S9, S10).
q = Play({0, 1, 2, 3})
q.run(500)
for bad in (b"\x05", b"\x03\x09", b"\x1e\xff\x00", b"\x02\x09\xff", b"\xff" * 5):
    q.ble.tell(5, (0, b"\1\2\3\4\5\6", 0, -50, bad))
q.run(8000, lambda: q.all_up(range(4)))
check(q.all_up(range(4)), "broken adverts from another device stop nothing")
check(q.bar.errors > 0, "and are counted")

q = Play({0, 1, 2, 3})
q.ble.deaf = 2
q.run(15000, lambda: q.all_up(range(4)))
q.run(1000)
for i in range(4):
    q.ble.press(q.splat(i), True)
    q.run(200)
    q.ble.press(q.splat(i), False)
    q.run(200)
check(q.all_up(range(4)) and len(q.log) == 8, "a refused subscribe is tried again: all four report presses")

for what in ("subscribe", "setup"):
    q = Play({0, 1})
    q.run(5000, lambda: q.all_up((0,)))
    q.ble.clings = 3
    if what == "subscribe":
        q.ble.deaf = 1
    else:                                # connected, but its services never answer
        real = q.ble.gattc_discover_services
        q.ble.gattc_discover_services = lambda conn: None
        q.run(3000, lambda: q.ble.of(q.bar.links[1]._conn_handle))
        q.run(cfg.READY_MS + 200)
        q.ble.gattc_discover_services = real
    q.run(15000, lambda: q.all_up((0, 1)))
    q.run(1500)
    q.run(8000, lambda: q.all_up((0, 1)))
    q.log = []
    q.ble.press(q.splat(1), True)
    q.run(300)
    check(q.all_up((0, 1)) and len(q.log) == 1,
          f"after a failed {what}, a refused disconnect is tried again: the Splat works")

q = Play({0, 1})
q.run(5000, lambda: q.all_up((0, 1)))
q.ble.press(q.splat(0), True)
q.run(100)
q.bar.splats[0].note("note_c", hold=True)
q.run(700)
on = q.splat(0).sounding
q.ble.leave(q.splat(0))
q.bar.splats[0].note_off()       # into the dead connection
q.run(4000)
q.ble.come_back(q.splat(0))
q.run(6000, lambda: q.up(0))
q.run(300)
check(on and not q.splat(0).sounding, "a note whose stop was lost ends when the Splat is back")

q = Play({0})
q.run(5000, lambda: q.up(0))
for link in q.bar.links:         # as after 7 days without a press
    link._last_change = clock.ticks_add(clock.ticks_ms(), 200_000_000)
q.run(1000)
q.ble.press(q.splat(0), True)
q.run(200)
check(q.log and q.log[-1][2], "a press counts after days without one")
# The relay on top: a wand's messages, the shared driver, made-up Splats.
said = []
q = Play({0, 1, 2, 3})
relay = Relay("b" * 12, lambda text: said.append(json.loads(text)) or True, q.bar.do)


def lend(ms, until=None):
    """q.run(), with the relay in the loop, as the main program will have it."""
    for _ in range(ms):
        links, log = len(q.links), len(q.log)
        q.step()
        for t, spot, what in q.links[links:]:
            relay.connected(spot, what != "lost")
        for t, spot, down in q.log[log:]:
            relay.press(spot, down)
        relay.poll()
        if until and until():
            return


def tell(kind, **d):
    relay.take(dict(type=kind, r=7, **d), "AA:AA:AA:AA:AA:AA")


lend(9000, lambda: q.all_up(range(4)))
tell("bar_ask", n=3, game="memory", a=0, b="b" * 12)
give = said[-2] if said[-1]["type"] != "bar_give" else said[-1]
check(give["sp"] == "123" and give["c"] == 7, "the relay lends three Splats")
who = [[i for i in range(4) if q.spot(i) == s][0] for s in range(4)]
q.ble.press(q.splat(who[1]), True)
lend(100)
tell("bar_cmd", q=1, do=[["turnred", "02"], ["turnblue", "1"], ["note_c", "1", "hold"]])
lend(500)
check([q.splat(who[s]).color for s in range(3)] == [COLOR_RGB[c] for c in ("turnred", "turnblue", "turnred")]
      and [q.splat(who[s]).sounding for s in range(4)] == [False, True, False, False], "a wand's colors and held note reach them")
q.ble.press(q.splat(who[1]), False)
q.ble.press(q.splat(who[2]), True)
lend(200)
check(said[-1]["type"] == "bar_state" and said[-1]["d"] == 4 and said[-1]["n"] == "000101", "a real press goes out to the wand")
q.ble.press(q.splat(who[2]), False)
q.ble.leave(q.splat(who[0]))
lend(9000, lambda: not q.up(who[0]))
lend(300)
check(said[-1]["c"] == 6, "so does a lost Splat")
tell("bar_cmd", q=2, do=[["turngreen", "0"]])
q.ble.come_back(q.splat(who[0]))
lend(9000, lambda: q.up(who[0]))
lend(500)
check(said[-1]["c"] == 7 and q.splat(who[0]).color == COLOR_RGB["turngreen"], "back again, it gets the color it missed")
tell("bar_free", b="b" * 12)
lend(500)
check(all(q.splat(who[s]).color == COLOR_RGB["turnoff"] for s in range(3)) and not q.splat(who[1]).sounding,
      "given back, they are dark and silent")
check(all(w not in (b"\x02\x00", b"\x04\x00") for w in sent), "no mute command (the fake refuses them)")
done("test_splats")
