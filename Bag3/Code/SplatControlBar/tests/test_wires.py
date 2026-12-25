"""wires.py and c6_wires.py with a made-up reader and knob: python3 tests/test_wires.py [-v]
CPython only, like the script. Times on the wires are computed; the reader's own are guesses."""
import subprocess      # these need the real clock, so before fakes
import tempfile
import threading
import fakes
from fakes import Bus, FakePN532, FakeTwist, Random, check, clock, done
import contextlib
import io
import sys
import types

sys.path.insert(0, fakes.HERE + "/../bench")
clock.ticks_us = lambda: int(clock.us)
import machine
machine.SoftI2C = lambda sda, scl, freq: machine.bus
machine.Pin = lambda n: n
import c6_wires
import wires
from wires import BenchError

c6_wires.select = types.SimpleNamespace(
    poll=lambda: types.SimpleNamespace(register=lambda *a: None, poll=lambda ms: []), POLLIN=1)


class Wires(Bus):
    """Your hands also move while a card is being read."""
    desk = None

    def _device(self, addr, n):
        self.desk.hands()
        return super()._device(addr, n)


class Desk:
    """The board, its reader and knob, and your hands. Stands in for Usb."""

    def __init__(self, trouble=None, says=None):
        self.pn, self.tw = FakePN532(), FakeTwist()
        machine.bus = Wires(self.pn, self.tw)
        machine.bus.desk = self
        self.todo = []           # (ms, what happens)
        self.trouble, self.says = trouble or {}, says or {}
        self.rnd = Random(4)
        self.got = []
        self.board = c6_wires.Tester(22, 23)
        self.do("start")

    def do(self, when):
        if when in self.trouble:
            self.trouble[when](self)

    def hands(self):
        while self.todo and clock.ticks_ms() >= self.todo[0][0]:
            self.todo.pop(0)[1]()

    def nap(self, ms=50):
        end = clock.ticks_ms() + ms
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            while clock.ticks_ms() < end:
                self.hands()
                self.board.step()
                clock.sleep_ms(1)
        self.got += out.getvalue().splitlines()

    def lines(self):
        got, self.got = self.got, []
        return got

    def taps(self, n):
        t = clock.ticks_ms() + 500
        for _ in range(n):
            self.todo += [(t, lambda: self.pn.put("jumpin")), (t + 700, self.pn.lift)]
            t += 2700 + self.rnd.below(500)

    def ask(self, text):
        """What you do when the script asks."""
        for key, answer in self.says.items():
            if key in text:
                return answer
        t = clock.ticks_ms() + 600
        if "Tap the card" in text:
            self.do("card")
            self.taps(10)
        elif "Press the knob" in text:
            self.do("press")
            self.taps(4)
            for _ in range(10):          # some fall into the reading of a card
                self.todo += [(t, self.tw.press), (t + 110, self.tw.release)]
                t += 700 + self.rnd.below(300)
        elif "Turn the knob" in text:
            self.do("turn")
            self.taps(3)
            for _ in range(24):
                self.todo.append((t, lambda: self.tw.turn(1)))
                t += 200 + self.rnd.below(150)
        self.todo.sort(key=lambda x: x[0])
        while self.todo:
            self.nap()
        return ""


def run(trouble=None, says=None):
    clock.sleep_ms(5000)
    bench = wires.Bench(Desk(trouble, says))
    with contextlib.redirect_stdout(io.StringIO()):
        bench.run()
    return bench, bench.summary("test"), [w for o, w in bench.checks if not o]


b, text, bad = run()
if "-v" in sys.argv:
    print(text)
check(not bad and "PASS: all" in text and len(b.parts) == 4, "good wires pass")
both = b.parts[2]
check(both["cards"] == 4 and min(both["reads"]) >= 3, f"the knob is read {min(both['reads'])} times during one card")
check(all(p["unread"] <= 60 for p in b.parts), f"and never waits more than {max(p['unread'] for p in b.parts)} ms")


def later(ms, what):
    return lambda desk: desk.todo.append((clock.ticks_ms() + ms, lambda: what(desk)))


def slow(desk):
    desk.pn.PAGE_MS = 140


def ghost(desk):
    desk.board.bus.i2c.devices[0x3F].turn(1)


for name, trouble, says, word in (
        ("a press that got lost", {}, {"How many presses": "11"}, "11 presses, 10 counted"),
        ("a card that was not read", {}, {"How many taps": "12"}, "12 taps, 10 read"),
        ("a knob that drops off the wires", {"press": later(900, lambda d: setattr(d.tw, "glitches", 1))}, {},
         "Card and presses: both answered every time (knob failed 1"),
        ("a reader that drops off", {"card": later(1500, lambda d: setattr(d.pn, "glitches", 2))}, {},
         "Card only: both answered every time (knob failed 0 times, reader"),
        ("a reader that holds up the knob", {"card": slow}, {}, "Card only: the knob was never unread"),
        ("steps that nobody turned", {"card": later(5000, ghost)}, {}, "Card only: the knob stayed quiet"),
        ("a knob that counts the other way", {"turn": lambda d: setattr(d.tw, "turn", lambda n: FakeTwist.turn(d.tw, -n))},
         {}, "right counts DOWN")):
    b, text, bad = run(trouble, says)
    check([w for w in bad if word in w] and "FAIL" in text, f"{name}: fails and says so")

for gone, word in (("pn", "the reader"), ("tw", "the knob")):
    try:
        run({"start": lambda d: setattr(getattr(d, gone), "gone", True)})
        check(False, f"no {gone}: it stops")
    except BenchError as e:
        check(f"No answer from {word}." in str(e), f"without {word} it stops and says so")
done("test_wires")
