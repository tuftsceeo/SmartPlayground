"""The relay, both ends: python3 tests/test_relay.py [seed]
Another seed makes other random numbers, so other messages get lost."""
import fakes
from fakes import Random, check, clock, done
import fake_air
from fake_air import WLAN, Air, device
import json
import sys
import bar_config as cfg
import bar_relay
from bar_relay import Relay
from splat_api import COLOR_RGB
sys.path.insert(0, fakes.HERE + "/../wand")
import splat_bar
from splat_bar import SplatBar

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1


class Os:
    """Repeatable random numbers for both ends."""
    rnd = Random(SEED)

    def urandom(self, n):
        return bytes([self.rnd.below(256) for _ in range(n)])


bar_relay.os = splat_bar.os = Os()
BAD = dict(lost=30, twice=15, late=20)       # percent; far worse than a real room should be


class Bar:
    def __init__(self, air, n=1, spots=12, cls=None, near=-50):
        self.mgr = device(air, n, cls, near)
        self.spots = spots
        self.color = {s: None for s in range(12)}     # what each whole Splat shows
        self.did = []
        self.boot()

    def boot(self):
        self.mgr.enow.box = []
        me = "".join(["%02x" % b for b in self.mgr.enow.mac])
        self.relay = Relay(me, self.send, self.do, self.mgr.cls)
        for s in range(self.spots):
            self.relay.connected(s, True)

    def send(self, text):
        try:
            self.mgr.enow.send(fake_air.BROADCAST, text, False)
            return True
        except OSError:
            return False

    def do(self, spot, name, option):
        self.did.append((spot, name, option))
        if name in COLOR_RGB and option is None:
            self.color[spot] = name

    def step(self):
        if self.mgr.enow.on:
            for _ in range(8):
                kind, data, mac = self.mgr.poll()
                if kind == "raw":
                    self.relay.take(data, mac)
            self.relay.poll()

    def has(self, wand):
        """The spots of a wand's Splats, by its numbers."""
        m = self.relay.members.get(wand.me)
        return list(m.share.spots) if m else []


class Wand:
    def __init__(self, air, n, count, game="memory", group=None, cls=None, every=10):
        self.mgr = device(air, n, cls)
        self.me = "".join(["%02x" % b for b in self.mgr.enow.mac])
        self.want = (count, game, group)
        self.every = every       # ms between two passes of its game
        self.phase = n % every
        self.start()

    def start(self, *want):
        """Its game starts (again), as after a restart: nothing is remembered."""
        self.want = want or self.want
        WLAN.mac = self.mgr.enow.mac
        self.bar = SplatBar(self.mgr, *self.want)
        self.got = []

    def step(self, now):
        if self.mgr.enow.on and now % self.every == self.phase:
            self.got += self.bar.tick(*self.mgr.poll())

    def off(self):
        return [e[1] for e in self.got if e[0] == "off"]

    def ready(self):
        return ("ready", None) in self.got

    def presses(self, i=None):
        return [e for e in self.got if e[0] == "press" and i in (None, e[1])]

    def moves(self, i):
        return [e[0] for e in self.got if e[0] in ("press", "release") and e[1] == i]


class Room:
    def __init__(self, bars=1, spots=12, cls=None, **air):
        air["seed"] = air.get("seed", 1) + 100 * SEED
        self.air = Air(**air)
        self.bars = [Bar(self.air, n + 1, spots, cls) for n in range(bars)]
        self.bar = self.bars[0] if bars else None
        self.wands = []

    def wand(self, *want, n=None, **more):
        w = Wand(self.air, n or 100 + len(self.wands), *want, **more)
        self.wands.append(w)
        return w

    def run(self, ms, until=None):
        for t in range(ms):
            clock.sleep_ms(1)
            now = clock.ticks_ms()
            for b in self.bars:
                b.step()
            for w in self.wands:
                w.step(now)
            if until and t % 10 == 0 and until():
                return t
        return ms

    def all_ready(self):
        return all(w.ready() for w in self.wands)

    def tap(self, spot, ms=60, bar=None):
        r = (bar or self.bar).relay
        r.press(spot, True)
        self.run(ms)
        r.press(spot, False)


print("# One wand, clean air")
R = Room()
w = R.wand(4)
took = R.run(3000, w.ready)
check(w.ready() and R.bar.has(w) == [0, 1, 2, 3] and w.bar.splats() == [0, 1, 2, 3], f"4 Splats after {took} ms")
w.bar.color(2, "turnred")
took = R.run(500, lambda: R.bar.color[2] == "turnred")
check(took <= 20, f"a color arrives in {took} ms")
R.bar.relay.press(3, True)
took = R.run(500, lambda: w.presses())
check(w.presses() == [("press", 3)] and took <= 40 and w.bar.pressed(3), f"a press comes back in {took} ms")
R.bar.relay.press(3, False)
R.run(300)
check(w.moves(3) == ["press", "release"], "and its release")
R.bar.relay.press(7, True)
R.run(300)
check(len(w.presses()) == 1, "a press on a Splat that nobody has goes nowhere")
R.bar.did = []
w.bar.color(None, "turnblue")
w.bar.color(0, "turngreen", "inner")
w.bar.sound(1, "cat")
w.bar.note(2, "note_c", hold=True)
w.bar.note_off(3)
R.run(300)
check(sorted(R.bar.did, key=str) == sorted([(s, "turnblue", None) for s in range(4)] + [
    (0, "turngreen", "inner"), (1, "cat", None), (2, "note_c", "hold"), (3, "note_off", None)], key=str),
    "parts, sounds and notes reach the right Splat")
w2 = R.wand(9)
R.run(1500, w2.off)
check(w2.off() == ["full"] and w2.bar.free == 8, "9 more are refused, and the game learns that 8 are free")
R.run(6000)
check(w2.off() == ["full"] and len(R.bar.relay.shares) == 1, "the refused one stays quiet")
w3 = R.wand(8, "other")
R.run(1500)
check(R.bar.has(w3) == [4, 5, 6, 7, 8, 9, 10, 11], "8 more are given")
w.bar.close()
R.run(50)
check(len(R.bar.relay._free_spots()) == 4 and all(R.bar.color[s] == "turnoff" for s in range(4)),
      "closing frees the Splats at once, dark")
check(w.mgr.enow.peers == [fake_air.BROADCAST], "and leaves no peer behind on the wand")
R = Room(bars=0)
w = R.wand(4)
R.run(8000)
check(w.off() == ["none"], "no bar near: the game is told")


print("# Lost, doubled and late messages")


def busy(R, wands, ms, seed=7, hold=70, pause=130):
    """Children press every Splat that is given, and each wand colors its Splats after
    every press. Returns the presses made: spot -> list of "press"/"release"."""
    rnd = Random(seed)
    made, nexts = {}, {}
    end = clock.ticks_ms() + ms
    names = sorted(n for n in COLOR_RGB if n != "turnoff")
    said = {}
    while clock.ticks_ms() < end:
        now = clock.ticks_ms()
        for s in R.bar.relay.shares:
            for spot in s.spots:
                at = nexts.setdefault(spot, now + rnd.below(pause))
                if now >= at:
                    down = len(made.setdefault(spot, [])) % 2 == 0
                    made[spot].append("press" if down else "release")
                    R.bar.relay.press(spot, down)
                    nexts[spot] = now + (hold if down else pause) + rnd.below(pause)
        seen = [len(w.got) for w in wands]
        R.run(1)
        for w, n in zip(wands, seen):
            for what, i in w.got[n:]:
                if what == "press":
                    name = names[rnd.below(len(names))]
                    w.bar.color(i, name)
                    said[(w, i)] = name
    for spot, m in made.items():
        if len(m) % 2:
            m.append("release")
            R.bar.relay.press(spot, False)
    return made, said


def heard(R, wands, made):
    """Until every wand has seen exactly these presses and releases, in this order."""
    def same():
        return all(R.bar.has(w) and w.moves(i) == made.get(R.bar.has(w)[i], [])
                   for w in wands for i in range(w.want[0]))
    return R.run(15000, same) < 15000


def colored(R, said):
    """Until every Splat has the color its wand sent last."""
    return R.run(15000, lambda: all(R.bar.color[R.bar.has(w)[i]] == name for (w, i), name in said.items())) < 15000


for bad in (dict(lost=30), dict(twice=50), dict(late=50), BAD, dict(lost=60, twice=30, late=30)):
    R = Room(seed=3, **bad)
    ws = [R.wand(4) for _ in range(3)]
    took = again = 0
    while not R.all_ready() and again < 20:
        for w in ws:
            if w.off() == ["none"]:      # it gave up after 6 s: the child starts again
                w.start()
                again += 1
        took += R.run(1000, R.all_ready)
    made, said = busy(R, ws, 15000)
    same = heard(R, ws, made)
    n = sum(len(m) for m in made.values()) // 2
    check(R.all_ready() and same, f"{bad}: ready in {took} ms, {again} started again, all {n} presses arrive once and in order")
    check(colored(R, said), "  and every Splat ends in the color its wand sent last")


print("# Groups")
R = Room(seed=5, **BAD)
a, b, c = R.wand(3, "tag", "red"), R.wand(3, "tag", "red"), R.wand(3, "tag", "blue")
R.run(5000, R.all_ready)
check(R.bar.has(a) == R.bar.has(b) != R.bar.has(c) and len(R.bar.relay.shares) == 2, "a team tag shares its Splats")
made, said = busy(R, [], 8000)
check(heard(R, (a, b, c), made), "every wand of a group gets every press")
a.bar.color(0, "turnred")
R.run(1000)
b.bar.color(0, "turngreen")
R.run(1000)
check(R.bar.color[R.bar.has(a)[0]] == "turngreen", "the newest command wins")
a.bar.close()
R.run(3000)
check(R.bar.has(b) and not b.off(), "one wand that leaves takes nothing from the others")
b.bar.close()
R.run(200)
b.mgr.enow.on = False
R.run(cfg.RELAY_HOLD_MS + 500)
check(len(R.bar.relay.shares) == 1, "the last one frees the group's Splats")
d = R.wand(3, "other", "blue")
R.run(5000, d.ready)
check(R.bar.has(d) and R.bar.has(d) != R.bar.has(c), "the same tag in another game is another group")


print("# Restarts")
R = Room(seed=9, **BAD)
w, x = R.wand(4), R.wand(4, "tag", "red")
y = R.wand(4, "tag", "red")
R.run(5000, R.all_ready)
mine, theirs = R.bar.has(w), R.bar.has(x)
for name in ("turnred", "turnblue", "turngreen", "turnpink"):
    w.bar.color(0, name)
    x.bar.color(0, name)
    R.run(700)
w.start()
x.start()
R.run(5000, R.all_ready)
check(R.bar.has(w) == mine and R.bar.has(x) == theirs, "a wand that restarts gets its Splats back")
check(R.bar.color[mine[0]] == "turnoff" and R.bar.color[theirs[0]] == "turnpink",
      "its own are dark again; a group's are left as the others play")
w.bar.color(0, "turnlime")
x.bar.color(1, "turnlime")
R.run(1500)
check(R.bar.color[mine[0]] == R.bar.color[theirs[1]] == "turnlime", "and they obey it, though it counts from 1 again")
R.tap(mine[0])
R.run(1500)
check(len(w.presses()) == 1, "old presses are not counted")
w.start(2, "memory", None)
R.run(5000, w.ready)
check(len(R.bar.has(w)) == 2 and len(R.bar.relay._free_spots()) == 6, "another number: the old ones go back first")
w.mgr.enow.on = False
R.run(cfg.RELAY_HOLD_MS - 6000)
check(len(R.bar.has(w)) == 2, "the Splats of a silent wand are held")
R.run(7000)
check(not R.bar.has(w) and len(R.bar.relay._free_spots()) == 8 and R.bar.has(x), "for 60 s, and only its own are freed")
w.mgr.enow.on = True
w.got = []
R.run(6000, w.ready)
check(len(R.bar.has(w)) == 2, "back in range later, it gets Splats again if some are free")
w.bar.color(1, "turncyan")
R.run(1000)
old = R.bar.relay._number
R.bar.color = {s: None for s in range(12)}
R.bar.boot()
for q in (w, x, y):
    q.got = []
took = R.run(12000, R.all_ready)
R.run(1500)
check(len(R.bar.has(w)) == 2 and R.bar.has(x) == R.bar.has(y) and len(R.bar.has(x)) == 4,
      f"the bar restarts: everyone has Splats again after {took} ms")
check(R.bar.color[R.bar.has(w)[1]] == "turncyan" and not w.off(), "in the colors they had, and no game is told off")
n = len(w.presses())
R.tap(R.bar.has(w)[1])
R.run(1500)
check(len(w.presses()) == n + 1, "and a press counts once")
R.bar.mgr.enow.on = False
w.got = []
R.run(4000)
check(w.got == [("away", None)], "a bar that is gone: the game is told after 3 s")
R.bar.mgr.enow.on = True
R.run(10000, lambda: len(w.got) > 1)
check(w.got[1:] == [("here", None)], "and when it is back")


print("# The teacher's knob, and bar games")
R = Room()
w, x = R.wand(3), R.wand(2, "tag", "red")
R.run(2000)
R.air.stop = lambda a, b, text: b"bar_free" in text      # every notice is lost
R.bar.relay.free(R.bar.has(w))
R.run(200)
R.air.stop = None
R.run(8000)
check(w.off() == ["knob"] and not R.bar.has(w), "freed Splats stay free, though the notices were lost")
w.start()
R.run(2000)
check(len(R.bar.has(w)) == 3, "until the child starts the game again")
w.bar.color(None, "turnred")
R.run(200)
one, to = R.bar.has(w)[1], R.bar.relay.members[x.me].share.number
w.got, x.got = [], []
R.bar.relay.press(one, True)
R.run(100)
R.bar.relay.move([one], to)
R.run(300)
check(R.bar.has(w)[1] is None and w.got == [("press", 1), ("release", 1), ("lost", 1)] and w.bar.splats() == [0, 2],
      "a moved Splat leaves a hole: the others keep their numbers")
check(R.bar.has(x)[2] == one and x.got == [("back", 2)] and R.bar.color[one] == "turnoff", "its new owner gets it, dark")
R.bar.relay.press(one, False)
R.tap(one)
R.run(300)
check(x.got[1:] == [("press", 2), ("release", 2)] and len(w.got) == 3, "and its presses")
R.bar.relay.move([one], R.bar.relay.members[w.me].share.number)
R.run(500)
check(R.bar.has(w)[1] == one and w.got[3:] == [("back", 1)] and R.bar.color[one] == "turnred",
      "moved back it fills the hole, in the color it had there")
check(not R.bar.relay.move([one], 0), "a share that is gone gets nothing")
R.bar.relay.move(R.bar.has(w), to)
R.run(500)
check(w.off() == ["knob"] and len([s for s in R.bar.has(x) if s is not None]) == 5, "moving all of them ends the old share")
R.bar.relay.connected(one, False)
R.run(300)
check(x.got[-1][0] == "lost", "a Splat that drops out is reported")
R.bar.did = []
x.bar.color(x.got[-1][1], "turnpink")
R.run(300)
check(not R.bar.did, "no command goes to a Splat that is away")
R.bar.relay.connected(one, True)
R.run(300)
check(x.got[-1][0] == "back" and R.bar.color[one] == "turnpink", "but it has its last color when it is back")
R.bar.relay.game(True)
R.run(500)
check(x.off() == ["game"] and not R.bar.relay.shares, "a bar game takes every Splat")
x.start()
R.run(1500)
check(x.off() == ["game"] and not R.bar.relay.shares, "and nobody gets one while it runs")
R.bar.relay.game(False)
x.start()
R.run(1500)
check(x.ready(), "afterwards they do")
R.bar.relay.stop()
R.run(500)
check(x.off() == ["stop"] and len(R.bar.relay._free_spots()) == 12, "holding the knob frees everything")


print("# Two bars")
R = Room(bars=2)
R.bars[1].mgr.enow.near = -40
w, x = R.wand(4), R.wand(4)
R.run(2000)
check(len(R.bars[1].relay.shares) == 2 and not R.bars[0].relay.shares, "the stronger one is chosen")
R.bars[0].mgr.enow.near = -30
w.start()
R.run(2000)
check(len(R.bars[1].relay.shares) == 2 and not R.bars[0].relay.shares, "a restarted wand goes back to the bar that has its Splats")
w.bar.color(0, "turnred")
R.run(300)
check(not R.bars[0].did, "the other bar does nothing")
splits = met = 0
for seed in range(12):
    R = Room(bars=2, seed=seed, **BAD)
    R.bars[0].mgr.enow.near = -40
    ws = [R.wand(3, "tag", "red") for _ in range(4)]
    # Two of them do not hear the first bar at the start.
    deaf = [w.mgr.enow for w in ws[:2]]
    R.air.stop = lambda a, b, text: b in deaf and a is R.bars[0].mgr.enow
    R.run(4000, R.all_ready)
    if not (R.bars[0].relay.shares and R.bars[1].relay.shares):
        continue                         # by chance all went to one bar
    splits += 1
    R.air.stop = None
    R.run(9000, lambda: not R.bars[1].relay.shares)
    R.run(1000)
    met += not R.bars[1].relay.shares and all(R.bar.has(w) == R.bar.has(ws[0]) != [] for w in ws)
    last = R, ws
check(met == splits >= 5, f"a group split over two bars comes together at one, {met} times of {splits}")
R, ws = last
ws[0].bar.color(0, "turnred")
R.run(1500)
R.tap(R.bar.has(ws[0])[0])
R.run(1500)
check(R.bar.color[R.bar.has(ws[0])[0]] == "turnred" and all(len(w.presses()) == 1 for w in ws), "and plays on there")


print("# More than 20 wands")
R = Room(seed=11, **BAD)
ws = [R.wand(4, "tag", "red") for _ in range(25)]
took = R.run(9000, R.all_ready)
check(R.all_ready() and len(R.bar.relay.shares) == 1, f"25 wands in one group: all ready after {took} ms")
sent, us, start = R.air.sent, R.air.us, clock.ticks_ms()
made, said = busy(R, [], 10000)
span = clock.ticks_ms() - start
air, sent = (R.air.us - us) / 10 / span, (R.air.sent - sent) * 1000 // span
n = sum(len(m) for m in made.values()) // 2
check(heard(R, ws, made), f"each hears all {n} presses once, in order")
print(f"        on the air: {sent} messages a second, {air:.0f}% of the time")
for k, w in enumerate(ws):
    w.bar.color(k % 4, "turnred" if k % 2 else "turnblue")
R.run(4000)
check(all(w.bar._out is None and not w.bar._acts for w in ws), "25 commands at once: every one is confirmed")
check(len(R.bar.mgr.enow.peers) == 1, "the bar needs no peers")
R = Room(seed=12, **BAD)
ws = [R.wand(1) for _ in range(25)]
R.run(9000, lambda: all(w.ready() or w.off() for w in ws))
got = [w for w in ws if w.ready()]
check(len(got) == 12 and [w.off() for w in ws if w not in got] == [["full"]] * 13, "25 single wands: 12 get a Splat, 13 are refused")
made, said = busy(R, got, 10000)
check(heard(R, got, made), "and each gets its own presses only")
check(colored(R, said), "and sets its own color only")


print("# Limits and rubbish")
R = Room(cls="7a3f")
game = "a_very_long_game_name_of_forty_letters_x"
R.bar.relay._number = 65000
ws = [R.wand(12, game, "yellow", cls="7a3f") for _ in range(cfg.RELAY_MEMBERS_MAX + 1)]
R.run(6000, lambda: all(w.ready() or w.off() for w in ws))
check(sorted(str(w.off()) for w in ws) == ["['full']"] + ["[]"] * cfg.RELAY_MEMBERS_MAX, "40 wands fit in one group, one more is refused")
R.bar.relay.shares[0].q = 65000
for m in R.bar.relay.members.values():
    m.last = 200
for w in ws:
    w.bar._seq = 200
w = [w for w in ws if w.ready()][0]
for i, name in enumerate(["turnmagenta", "turnyellow", "turnpurple", "turnorange"] * 3):
    w.bar.color(i, name, "inner")
    w.bar.color(i, "turngreen" if i % 2 else name, "outer")
    w.bar.sound(i, "elephant" if i % 2 else "chicken")
R.bar.did = []
R.run(1000)
check(len(R.bar.did) == 36, f"12 different Splats in one go are split over messages; the longest was {R.air.longest} bytes of 240")
x = R.wand(1, cls="beef")
R.run(8000)
check(x.off() == ["none"], "a wand of another class finds no bar")
R = Room()
w = R.wand(2)
R.run(1500)
mac, r = w.mgr._own_mac_str, w.bar._r
R.bar.did = []
bad = [["turnred"], ["soundOff", "0"], ["allTasksOff", "0"], ["turnred", "9"], ["turnred", "x"], ["turnred", "0", "top"],
       ["cat", "0", "inner"], [["a"], "0"], "turnred", 5, [], None, ["note_c", "0", "inner"], ["turnred", 0], ["turnred", "0", []]]
for k, act in enumerate(bad):
    R.bar.relay.take(json.loads(json.dumps(dict(type="bar_cmd", r=r, q=k + 1, do=[act]))), mac)
for d in (dict(type="bar_cmd", r=r), dict(type="bar_cmd", r=r, q="1", do=[]), dict(type="bar_cmd", r=r, q=99, do=5),
          dict(type="bar_ask"), dict(type="bar_ask", r=5), dict(type="bar_ask", r=5, n=13, game="x", b=R.bar.relay.me),
          dict(type="bar_ask", r=5, n=1, game=["x"], b=R.bar.relay.me), dict(type="bar_free"), dict(type="bar_free", r=1),
          dict(type="bar_ask", r=[1], n=1, game="x"), dict(type="bar_ask", r=5, n=1, game="x" * 99, b=R.bar.relay.me)):
    R.bar.relay.take(d, mac)
check(not R.bar.did and R.bar.relay.refused >= len(bad) - 1, "commands that make no sense, or would mute a Splat, do nothing")
w.bar._seq = len(bad)                    # those had its address and used up its numbers
check(not R.bar.relay.take(["stop"], mac) and not R.bar.relay.take({"type": "status_poll"}, mac), "other messages are left alone")
w.bar.color(0, "turnred")
R.run(300)
check(R.bar.has(w) and R.bar.did == [(0, "turnred", None)], "and the wand plays on")
R.bar.mgr.enow.busy = 5
R.bar.relay.press(0, True)
R.run(100)
check(w.presses() == [("press", 0)], "a radio that is busy for a moment loses no press")
R = Room(bars=2)
R.bars[0].relay._send(type="bar_free", to="x", r=1, why="bye")
R.run(200)
check(R.air.sent == 1, "two bars do not answer each other")
w = R.wand(2)
R.run(1500)
for _ in range(600):                     # more than the 255 numbers, and more than 255 presses
    w.bar.color(0, "turnred")
    R.tap(R.bars[0].has(w)[0] if R.bars[0].has(w) else R.bars[1].has(w)[0], 15, R.bars[0] if R.bars[0].has(w) else R.bars[1])
    R.run(25)
R.run(500)
check(len(w.presses()) == 600 and w.bar._out is None, "the numbers may roll over: 600 presses and commands")
check(all(bar_relay.key_number(*k) == splat_bar.key_number(*k) for k in ((None, "red", "tag"), ("7a3f", "blue", "memory"))),
      "both ends number a group the same way")
done("relay")
