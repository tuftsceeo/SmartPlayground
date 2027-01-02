"""Both programs in MicroPython itself, not only in ordinary Python:
    micropython tests/upy_boards.py
with the "standard" unix build of v1.28.0 (ports/unix). The same made-up boards as in
test_boards.py. It shows that the language and its small differences are no problem. Speed,
memory and the radio of a real C6 it cannot show."""
import sys
sys.path.insert(0, __file__.rpartition("/")[0] or ".")
from fake_boards import World, game
from fakes import check, clock, done
from fake_wand import Wand
from splat_api import COLOR_RGB

GOT = []


class Log:
    got = GOT


sys.modules["bar_log"] = Log
GAME = """import bar_log
BAR_SPLATS = %d
def play(bar):
    bar_log.bar = bar
    bar.color(bar.splats(), 'turnblue')
    while True:
        for e in bar.tick():
            bar_log.got.append(e[:2])
            if e[0] == 'press':
                bar.color(e[1], 'turngreen')
                bar.note(e[1], 'note_c')
            elif e[0] == 'joined':
                bar.color(e[1], 'turnred')
"""
game("bar_six", GAME % 6)
game("bar_nine", GAME % 9)
GREEN, RED, OFF = [COLOR_RGB["turn" + c] for c in ("green", "red", "off")]
w = World(step_ms=2)


def tap(spot):
    s = w.splat(spot)
    w.ble.press(s, True)
    yield 150
    w.ble.press(s, False)
    yield 150


def start(name):
    w.start(name)
    yield 1000


def steps():
    yield (60000, lambda: w.up() == 12)
    yield 300
    check(w.up() == 12, "12 Splats connect")
    a = Wand(w.air, 101, 3)
    w.wands.append(a)
    yield (3000, a.ready)
    a.bar.color(None, "turnred")
    yield 300
    check(a.bar.splats() == [0, 1, 2] and w.splat(1).color == RED, "a wand borrows 3 and colors them")
    yield from start("bar_six")
    check(w.main.running == "bar_six" and Log.bar.splats() == [0, 1, 2, 3, 4, 5], "a bar game gets 6")
    yield from tap(4)
    yield from tap(1)
    check(GOT == [("press", 1), ("release", 1)] and w.splat(4).color == GREEN, "a press reaches the game")
    check([e[:2] for e in a.got[-2:]] == [("press", 1), ("release", 1)], "and one the wand")
    yield from start("bar_nine")
    yield from start("bad")                 # no such game: ends the bar's
    check(w.main.running is None and not a.off(), "Start of a game the bar doesn't have")
    yield 3000
    yield from start("bar_six")
    del GOT[:]
    lost = w.splat(3)
    w.ble.leave(lost)
    yield 14000
    check(GOT == [("left", 0), ("joined", 0)] and w.main.relay.game.spots[0] == 9 and w.splat(9).color == RED,
          "a lost Splat: after 10 s another has its number")
    w.ble.come_back(lost)
    yield (9000, lambda: w.up() == 12)
    yield 300
    check(w.up() == 12 and lost.color == OFF, "the lost one is available again")
    w.twist.turn(1)
    yield 60
    w.twist.press()
    yield 80
    w.twist.release()
    yield 600
    w.twist.turn(4)
    yield 60
    for ms in (600, 120, 100, 300):         # the second pick, a double press, Switch
        w.twist.press()
        yield 80
        w.twist.release()
        yield ms
    check(w.main.relay.shares[0].spots == [4, 1, 2] and w.main.relay.game.spots[1] == 0, "the knob switches two")
    w.restart_bt()
    yield (5000, lambda: w.up() < 3)
    yield (30000, lambda: w.up() == 12)
    yield 500
    yield from tap(1)
    check(w.up() == 12 and w.main.running == "bar_six" and a.presses()[-1] == ("press", 1), "the Bluetooth board restarts: all goes on")
    addrs = list(w.main.addrs)
    w.main_reset_at = clock.ticks_ms() + 1
    yield (9000, lambda: w.main_boots == 2 and w.up() == 12)
    yield 6000
    yield from start("bar_nine")
    check(w.main.running == "bar_nine" and w.main.addrs == addrs and len(w.main.relay.shares) == 1,
          "the main board restarts: same lights, the wand has asked again, the game starts again")
    w.nfc.put("claim@7a3f")
    yield 1000
    w.nfc.lift()
    yield 1500
    check(w.main.radio.cls == "7a3f", "the claim card")


w.script(steps())
done("upy boards")
