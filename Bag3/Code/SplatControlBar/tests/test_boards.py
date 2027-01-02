"""Both boards with their real programs: python3 tests/test_boards.py
The simulated hour is test_hour.py."""
from fake_boards import World, game, tmp
import fakes
from fakes import check, clock, done
import contextlib
import io
import json
import os
import sys
import bar_config as cfg
from fake_wand import Wand

LOG = type(sys)("bar_log")
LOG.got = []
LOG.ends = []
sys.modules["bar_log"] = LOG
HEAD = "import bar_log\nimport time\n"
LOOP = """
    while True:
        for e in bar.tick():
            bar_log.got.append(e)
"""
game("catch", HEAD + "BAR_SPLATS = 12\ndef play(bar):\n    bar_log.bar = bar\n    bar.color(bar.splats(), 'turnblue')\n" + LOOP)
game("eight", HEAD + "BAR_SPLATS = 8\ndef play(bar):\n    bar_log.bar = bar" + LOOP)
game("big", HEAD + "BAR_SPLATS = 10\ndef play(bar):\n    bar_log.bar = bar" + LOOP)
# Loading and setting up take long: 800 ms on the import.
game("slow", HEAD + "BAR_SPLATS = 12\nfor _ in range(400): time.sleep_ms(1)\ndef play(bar):\n    bar_log.bar = bar" + LOOP)
game("broken", HEAD + "BAR_SPLATS = 2\ndef play(bar):\n    bar.tick()\n    1 / 0\n")
game("empty", "BAR_SPLATS = 2\n")
game("short", HEAD + "BAR_SPLATS = 2\ndef play(bar):\n    bar.wait(300)\n    bar_log.ends.append(1)\n")

BLUE, WHITE = (0, 5, 255), (255, 255, 255)
quiet = io.StringIO()


def world(up=12, **more):
    LOG.got = []
    w = World(**more)
    with contextlib.redirect_stdout(quiet):
        w.run(60000, lambda: w.up() == up)
    return w


def presses():
    return [e[1] for e in LOG.got if e[0] == "press"]


def dark(w, spots=range(12)):
    return all(not any(w.splat(s).color or (0,)) for s in spots)


print("# Pairing and the idle bar")
w = World()
w.run(60000, lambda: w.up() == 12)
t = clock.ticks_ms()
check(w.up() == 12, "12 Splats connect")
check([a is not None for a in w.main.addrs] == [True] * 12 and w.main.addrs == w.bt.bar.addrs(), "both boards agree on the spots")
w.run(1000)
with open(w.spots_file) as f:
    check(len(set(json.load(f))) == 12, "the spots are saved")
check(dark(w), "Splats that nobody has are dark")
w.tap(4)
check(dark(w) and not LOG.got and not any(w.np.shown), "a press on one does nothing")
check(len(w.mgr.enow.air.radios) == 2 and w.main.link.resends < 20, f"the serial link repeats little ({w.main.link.resends})")

print("# A bar game")
w.start("catch")
w.run(500)
check(w.main.running == "catch" and w.splat(0).color == BLUE, "Start from a Dial starts it")
check(any(w.np.shown[:24]), "the rings show what the Splats show")
w.tap(3)
check(LOG.got == [("press", 3, None), ("release", 3, None)], "a press and its release arrive once")
LOG.bar.sound(1, "cat")
LOG.bar.note(2, "note_c", hold=True)
LOG.bar.color([5], "turnred", "inner")
w.ble.writes.clear()
w.run(200)
check(b"\x00\x20" in w.ble.writes and w.splat(2).sounding, "sound and held note")
LOG.bar.note_off(2)
w.run(200)
check(not w.splat(2).sounding, "note_off")
for bad in (lambda b: b.color(0, "red"), lambda b: b.color(12, "turnred"), lambda b: b.sound(0, "x"),
            lambda b: b.note(0, "x"), lambda b: b.color(0, "turnred", "x"), lambda b: b.share({"a": "x" * 140})):
    try:
        bad(LOG.bar)
        check(False, "a bad name raises")
    except (KeyError, ValueError):
        pass
LOG.got.clear()
w.start("catch")
w.run(400)
w.start("catch")
w.run(400)
check(w.main.running == "catch", "copies of Start don't restart it twice")
LOG.got.clear()
s = w.splat(7)
w.ble.press(s, True)
w.run(200)
w.ble.leave(s)
w.run(4000)
check(LOG.got == [("press", 7, None), ("release", 7, None), ("left", 7, None)], "a Splat lost while pressed: release, then left")
check(w.main.far.state[7] == "looking" and 7 not in LOG.bar.splats(), "its ring turns blue")
LOG.bar.color(7, "turnpink")
w.run(11000)
check(w.main.far.state[7] == "error", "yellow after 10 s")
w.ble.come_back(s)                       # nobody has taken its number: none is available
w.run(30000, lambda: 7 in w.main.far.up)
w.run(300)
check(("joined", 7, None) in LOG.got and w.splat(7) is s and s.color and s.color[2], "it comes back to its spot, in the color the game gave it")
w.stop()
w.run(500)
check(w.main.running is None and dark(w), "Stop ends the game, all Splats go dark")
w.start("catch")
w.run(500)
w.start("nosuch")
w.run(500)
check(w.main.running is None and dark(w), "Start of a game the bar doesn't have ends the bar's")
w.start("short")
w.run(1000)
check(LOG.ends == [1] and w.main.running is None and w.main.lights, "a game may end by itself")
for name in ("broken", "empty"):
    with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
        w.start(name)
        w.run(600)
    check(w.main.running is None and w.main_boots == 1 and dark(w), f"a game with an error ({name}) ends, the bar stays up")

print("# Presses while a game loads")
w = world()
w.start("slow")
w.run(150)
for spot in (0, 1, 2):
    w.tap(spot, 60)
check(not w.main.bar and not LOG.got, "three presses during the load")
w.ble.press(w.splat(5), True)            # and one that is held
w.run(3000, lambda: w.main.bar and not w.main.bar._loading)
w.run(300)
check(not presses(), "none of them reaches the game")
w.ble.press(w.splat(5), False)
w.run(200)
check(presses() == [] and not LOG.bar.pressed(5), "a held one brings at most its release")
w.tap(5)
check(presses() == [5], "the next press counts")
# Presses waiting in the other board and on the wire as the game is ready.
LOG.got.clear()
w.stop()
w.run(300)
w.start("slow")
w.run(20)
w.u_bt.tx.cut = True                     # nothing gets through for a while
for spot in (0, 1, 2, 3):
    w.tap(spot, 60)
w.u_bt.tx.cut = False
w.run(3000, lambda: w.main.bar and not w.main.bar._loading)
w.run(500)
check(not presses(), "presses held up on the serial link neither")

print("# Cards and knob")
w = world()
w.nfc.put("catch")
w.run(1500, lambda: w.main.running)
check(w.main.running == "catch" and w.air.sent == 0, "a card starts a game on the bar only: nothing on the radio")
w.nfc.lift()
w.run(3000)
w.nfc.put("stop", b"\x04\x01\x01\x01")
w.run(1500)
check(w.main.running is None, "a stop card stops it")
w.nfc.lift()
w.run(500)
w.start("catch")
w.run(500)
w.twist.press()
w.run(cfg.KNOB_CLEAR_MS + 500 if hasattr(cfg, "KNOB_CLEAR_MS") else 2600)
w.twist.release()
w.run(300)
check(w.main.running is None and dark(w), "holding the knob stops and clears")
w.run(1000)
w.twist.turn(1)
w.run(400)
w.twist.turn(2)
seen = set()
w.every_ms.append(lambda now: seen.add(w.splat(2).color))
w.run(1000)
w.every_ms.clear()
check(len(seen) >= 2, f"the Splat under the pointer blinks: {seen}")
old = w.splat(2)
w.main.relay.free([2], leaving=True)
w.main.far.order(2, "unpair")
w.run(3000)
check(w.main.addrs[2] is None and w.up() == 11 and old.conn is None, "unpair frees the spot")
w.run(20000)
check(w.up() == 11, "and it is not paired again at once")
w.ble.splats.append(type(old)(13))
w.run(30000, lambda: w.up() == 12)
check(w.splat(2).addr == bytes([0xAB, 0x42, 0, 0, 0, 13]), "a new Splat takes the spot")
was = w.splat(6).addr
w.main.far.order(6, "reset")
gone = w.run(800, lambda: 6 not in w.main.far.up)
w.run(20000, lambda: w.up() == 12)
check(gone and w.up() == 12 and w.splat(6).addr == was, "reset: gone for a moment, back in its spot")

print("# Restarts")
LOG.got.clear()
w.start("catch")
w.run(500)
order = list(w.main.addrs)
w.restart_bt()
w.run(cfg.LINK_SILENT_MS // 2)
w.run(60000, lambda: w.up() == 12)
w.run(300)
check(w.up() == 12 and w.main.addrs == order and w.main.running == "catch", "the Bluetooth board restarts: same spots, the game goes on")
check(w.splat(9).color == BLUE, "in the same colors")
n = w.ble.connects
w.main_reset_at = clock.ticks_ms() + 10
w.run(8000, lambda: w.main_boots == 2 and w.up() == 12)
w.run(500)
check(w.up() == 12 and w.ble.connects == n and w.main.addrs == order, "the main board restarts: the Splats stay connected")
check(dark(w) and w.main.running is None, "the game is over and they are dark")
w.bt_hangs = True
b = w.bt_boots
w.run(cfg.WATCHDOG_MS + 3000)
check(w.bt_boots == b + 1 and not w.pin.pulses, "a hanging Bluetooth board is restarted by its own watchdog")
w.run(60000, lambda: w.up() == 12)
check(w.up() == 12, "and everything comes back")

print("# The reset wire")
w.bt.link.poll, w.bt.link.send, w.bt.link.send_now = (lambda: []), (lambda *a, **k: False), (lambda *a: False)
t = clock.ticks_ms()
w.run(20000, lambda: w.pin.pulses)
t = clock.ticks_ms() - t
check(len(w.pin.pulses) == 1 and w.pin.pulses[0] == 10 and 10000 <= t <= 10000 + cfg.LINK_SILENT_MS + 500,
      f"silent, but not hanging: one pulse of {w.pin.pulses} ms after {t} ms")
check(w.pin.level == 1 and w.main.lights.fault, "the wire is let go, the bar shows a fault")
w.run(60000, lambda: w.up() == 12)
w.run(1000)
check(w.up() == 12 and not w.main.lights.fault, "then all is well")
w.u_bt.tx.cut = True
w.run(50000)
check(len(w.pin.pulses) == 3, f"with no answer it tries again every 30 s ({len(w.pin.pulses) - 1})")

print("# No rings, knob or reader; a Bluetooth board that isn't there")
w = world(bare=True)
w.start("catch")
w.run(500)
w.tap(1)
check(w.up() == 12 and presses() == [1], "a bar game runs on two bare boards")
check(w.slowest < 30, f"slowest pass of the main loop {w.slowest} ms")
w.twist.gone = w.nfc.gone = False
w.stop()
w.run(7000)
w.nfc.put("catch")
w.run(2000)
check(w.main.running == "catch", "a reader that appears later works")
w = World(bare=True)
w.bt_on_at = 1 << 60
w.run(9000)
check(w.main.lights.fault and w.main_boots == 1, "alone, the main board runs and shows the fault")

print("# Wands and a bar game: first come, first served")
w = world()
a = Wand(w.air, 101, 4)
w.wands.append(a)
w.run(2000, a.ready)
check(a.ready() and w.main.relay.game is None, "a wand that asks gets 4 Splats")
mine = w.main.relay.shares[0].spots
a.bar.color(None, "turngreen")
w.run(300)
green = w.splat(mine[0]).color
w.start("big")
w.run(600)
check(w.main.running is None and not a.off(), "a bar game that needs 10 does not start, the wand keeps its own")
w.start("eight")
w.run(600)
rest = w.main.relay.game.spots
check(w.main.running == "eight" and rest == [4, 5, 6, 7, 8, 9, 10, 11] and LOG.bar.splats() == list(range(8)),
      "one that needs 8 gets the others, numbered from 0")
LOG.got.clear()
LOG.bar.color(range(8), "turnred")
w.run(300)
check(w.splat(mine[0]).color == green, "a bar game can't color a wand's Splat")
w.tap(mine[1])
w.tap(rest[1])
check(presses() == [1] and a.presses() == [("press", 1)], "presses go to whom the Splat belongs")
b2 = Wand(w.air, 102, 2)
w.wands.append(b2)
w.run(2000)
check(b2.off() == ["full"], "a wand that asks now hears: full")
first = rest[0]
w.main.relay.free([first])
w.run(300)
check(("left", 0, None) in LOG.got and 0 not in LOG.bar.splats(), "the knob takes one out of the game")
w.start("nosuch")
w.run(500)
check(w.main.running is None and not a.off() and w.splat(mine[0]).color == green and dark(w, range(4, 12)), "the game's end leaves the wand alone")
w.stop()
w.run(700)
check(a.off() == ["stop"] and dark(w), "Stop takes everything back")
cfg.RELAY_ON = False
w = world()
a = Wand(w.air, 101, 4)
w.wands.append(a)
w.run(7000)
check(a.off() == ["none"] and not w.main.relay.shares, "with RELAY_ON = False a wand finds no bar")
cfg.RELAY_ON = True

print("# A bar game's wands")
w = world()
air, said = w.air, []


class Kid:
    """A wand's game, as GAMES.md describes it. Not built for real wands yet."""

    def __init__(self, n, r):
        from fake_air import device
        self.mgr = device(air, n)
        self.r, self.role, self.q, self.heard, self.at, self.on = r, None, 0, [], 0, True

    def send(self, **d):
        import fake_air
        self.mgr.enow.send(fake_air.BROADCAST, json.dumps(d), False)

    def step(self, now):
        kind, d, mac = self.mgr.poll()
        me = "".join(["%02x" % b for b in self.mgr.enow.mac])
        if kind == "raw" and d.get("to", me) == me:
            self.heard.append(d)
            if d["type"] == "bar_role":
                self.role = d["role"]
        if self.on and now - self.at >= 2000:
            self.at = now
            self.send(type="bar_in", game="catch", role=self.role, r=self.r)

    def say(self, d, q):
        self.send(type="bar_say", game="catch", r=self.r, q=q, d=d)


k1, k2 = Kid(201, 5), Kid(202, 6)
w.wands += [k1, k2]
w.start("catch")
w.run(3000)
joined = [e[1] for e in LOG.got if e[0] == "wand_joined"]
check(len(joined) == 2 and LOG.bar.wands() == joined, "wands join")
roles = [LOG.bar.deal(x, ("red", "blue")) for x in joined]
w.run(2500)
check(sorted(roles) == ["blue", "red"] and sorted([k1.role, k2.role]) == ["blue", "red"], "roles are dealt evenly and arrive")
LOG.got.clear()
k1.say({"a": 1}, 1)
k1.say({"a": 1}, 1)
w.run(200)
check([e[2] for e in LOG.got if e[0] == "wand"] == [{"a": 1}] and sum(d["type"] == "bar_ok" for d in k1.heard) == 2,
      "a repeated message is answered twice and delivered once")
LOG.bar.share({"score": 3})
k1.heard.clear()
w.run(3100)
n = sum(d.get("s") == {"score": 3} for d in k1.heard)
check(4 <= n <= 5, f"the shared state goes out at once and every second ({n} in 3.1 s)")
k1.r = 9
w.run(2500)
check([e for e in LOG.got if e[0] == "wand_joined"] and len(LOG.bar.wands()) == 2, "a wand that restarts joins again and keeps its role")
k2.on = False
w.run(8500)
check([e[0] for e in LOG.got].count("wand_left") == 1 and len(LOG.bar.wands()) == 1, "a silent one leaves")

done("boards")
