"""The bench script and its C6 side, played by a made-up person: python3 tests/test_bench.py
CPython only, like the script."""
import subprocess      # these need the real clock, so before fakes
import statistics
import tempfile
import fakes
from fakes import check, clock, done
from fake_ble import BLE, Splat
import fake_ble
import contextlib
import io
import json
import sys

sys.path.insert(0, fakes.HERE + "/../bench")
import c6_four
import four_splats
c6_four.cfg.SPLAT_LIMIT = 4

fake_ble.SLEEP_MS = 40000


class Person:
    """The USB link, and somebody who does what the script asks."""

    def __init__(self, fault=None):
        BLE.one = None
        self.fault = fault
        self.ble = BLE()
        self.ble.splats = [Splat(i + 1, awake=False) for i in range(4)]
        self.out, self.inn, self.plan = [], [], []
        self.gone = False
        self.c6 = c6_four.Tester(self)
        self.taps = 0
        if fault == "lose":
            real, n = self.c6.bar.next_press, []

            def leaky():
                ev = real()
                if ev and ev[1]:
                    n.append(1)
                    if len(n) == 7:
                        return None
                return ev
            self.c6.bar.next_press = leaky

    # C6 side
    def read(self):
        return self.inn.pop(0) if self.inn else None

    def write(self, s):
        self.out.append(s)

    # laptop side
    def lines(self):
        got, self.out = self.out, []
        return got

    def send(self, s):
        self.inn.append(s)

    def nap(self):
        self.go(50)

    def go(self, ms):
        for _ in range(ms):
            clock.sleep_ms(1)
            now = clock.ticks_ms()
            for job in [j for j in self.plan if j[0] <= now]:
                self.plan.remove(job)
                job[1]()
            self.ble.run()
            if self.gone:
                continue
            if self.fault == "slow" and self.c6.bar.searching and len(self.c6.bar.missing) == 2:
                clock.sleep_ms(200)
            self.c6.heard = now
            self.c6.step()
            if self.c6.done:
                sleep, clock.sleep_ms = clock.sleep_ms, lambda ms: (sleep(ms), self.ble.run())
                self.c6.stop()
                clock.sleep_ms = sleep
                self.gone = True

    def at(self, name):
        """The Splat showing that color."""
        spot = four_splats.NAMES.index(name)
        return [s for s in self.ble.splats if s.addr == self.c6.bar.links[spot].addr][0]

    def later(self, ms, do):
        self.plan.append((clock.ticks_ms() + ms, do))

    def told(self, text):
        """What the script printed."""
        if "Tap ONE" in text:
            s = self.ble.splats[(2, 0, 3, 1)[self.taps]]
            self.taps += 1
            self.later(1500, s.tap)
        if "RED and the GREEN Splat off" in text:
            self.later(1000, lambda: self.ble.leave(self.at("red")))
            self.later(1700, lambda: self.ble.leave(self.at("green")))
        if "Switch GREEN on" in text:
            self.later(1000, lambda: self.ble.come_back(self.at("green")))
            if self.fault != "stay":
                self.later(3000, lambda: self.ble.come_back(self.at("red")))
        if "Tap PURPLE, then" in text:
            self.later(1000, lambda: self.at("purple").tap())
            self.later(4000, lambda: self.at("yellow").tap())

    def ask(self, text):
        if "3 times" in text or "5 times" in text:
            names, n = (four_splats.NAMES, 3) if "3 times" in text else (("purple", "yellow"), 5)
            for name in names:
                for _ in range(n):
                    s = self.at(name)
                    if self.fault == "light" and name == "yellow" and _ == 1:
                        self.go(700)         # too light: the Splat notices nothing
                        continue
                    self.ble.press(s, True)
                    self.go(150)
                    self.ble.press(s, False)
                    self.go(550)
        return ""


class Heard(io.StringIO):
    def write(self, s):
        self.person.told(s)
        return super().write(s)


def play(fault=None):
    out = Heard()
    out.person = person = Person(fault)
    b = four_splats.Bench(person)
    with contextlib.redirect_stdout(out):
        try:
            b.run()
        except four_splats.BenchError as e:
            b.checks.append((False, str(e)))
        b.finish()
    return b, person, out.getvalue()


def failed(b):
    return [w for o, w in b.checks if not o]


b, person, text = play()
print(text)
print(b.summary("Made-up run."))
check(not failed(b) and len(b.checks) == 14, f"a good run passes all {len(b.checks)} checks")
check(all(s.conn is None for s in person.ble.splats), "every Splat is let go at the end")
check(json.loads(json.dumps(b.results()))["steps"][0]["game"] == 12, "the results can be saved")
for fault, word in (("slow", "message to game"), ("lose", "bar lost"), ("light", "look at the taps"),
                    ("stay", "red: did not come back")):
    b, person, text = play(fault)
    check(any(word in w for w in failed(b)), f"fault '{fault}' is found: {failed(b)}")
done("test_bench")
