"""Knob: python3 tests/test_knob.py"""
from fakes import Bus, FakeTwist, Pixels, check, clock, done
import bar_config as cfg
from bar_knob import Knob, KnobMenu, Twist
from bar_lights import Lights


class Bar:
    def __init__(self, spots=12):
        self.hw = FakeTwist()
        self.twist = Twist(Bus(self.hw))
        self.knob = Knob(self.twist)
        self.filled = list(range(spots))
        self.holders = [(501, [0, 1]), (502, [4])]
        self.menu = KnobMenu(lambda: self.filled, lambda: self.holders)
        self.lights = Lights(Pixels())
        self.acts = []
        self.run(50)

    def run(self, ms):
        end = clock.ticks_ms() + ms
        while clock.ticks_ms() < end:
            clock.sleep_ms(2)
            self.acts += self.menu.poll(self.knob)
            self.menu.draw(self.lights, self.twist)
        return self

    def turn(self, n):
        self.hw.turn(n)
        return self.run(30)

    def click(self, held=80, after=600):
        self.hw.press()
        self.run(held)
        self.hw.release()
        return self.run(after)

    def double(self, gap=120):
        return self.click(after=gap).click(after=100)

    def picks(self):
        return sorted(self.menu.picks)

    def did(self):
        a, self.acts = [x for x in self.acts if x[0] != "point"], []
        return a


b = Bar().turn(3)
check(b.menu.mode == "select" and b.menu.pointer == 0, "the first turn only wakes the pointer")
b.turn(2)
check(b.menu.pointer == 2 and b.acts[-1] == ("point", 2), "turning moves the pointer and names the Splat to blink")
b.turn(-3)
check(b.menu.pointer == 11, "the pointer wraps around")
b.click()
check(b.picks() == [11], "a press picks")
b.click()
check(b.picks() == [], "another press unpicks")

b = Bar().click()
check(b.menu.mode == "select" and b.picks() == [], "a press from idle wakes and picks nothing")
b.hw.press()
b.run(20)
check(b.lights.picked[0] and b.hw.light() == cfg.WHITE and not b.menu.picks, "a press shows within 20 ms, before it counts")
b.hw.release()
b.run(100).turn(1)
check(b.picks() == [0] and b.menu.pointer == 1, "turning right after a press keeps the pick, on the right Splat")

for gap in (60, 120, 200, 300):
    b = Bar().turn(1).click()
    b.turn(1)
    seen = b.picks()
    b.double(gap)
    if b.menu.mode != "menu" or b.picks() != seen or b.lights.picked[1]:
        break
else:
    gap = None
check(gap is None, "two quick presses open the menu and leave the picks alone")
check(b.menu.item == 3 and b.hw.light() == (0, 0, 255), "the menu starts at move, shown on the knob")
check(Bar().double().menu.mode == "menu", "two quick presses work from idle too")
b = Bar().turn(1).click(after=450).click(after=600)
check(b.menu.mode == "select" and b.picks() == [], "two slow presses are two presses")

b = Bar().turn(1).click()
b.turn(4).click().double().turn(-2).click()
check(b.did() == [("reset", [0, 4])] and b.menu.mode == "select", "reset goes to all picks")
b.double().turn(-3)
check(b.hw.light() == (255, 0, 0), "disconnect is red")
b.click(held=80, after=10)
check(b.did() == [("disconnect", [4])], "with no picks the pointed Splat is meant, and it acts on release")
b.click(after=600)
check(b.menu.mode == "select", "a press right after a menu choice does not reopen the menu")
b = Bar().double().turn(1).click()
check(b.did() == [] and b.menu.mode == "select", "cancel does nothing")

b = Bar().turn(1).click()
b.turn(2).click().double().turn(-1).click()
check(b.did() == [("free", [0, 2])] and b.menu.mode == "select", "free goes to all picks")

b = Bar().turn(1).turn(3).click().double().click()
check(b.menu.mode == "move" and b.lights.holder and b.lights.pointer is None
      and [i for i in range(12) if b.lights.picked[i]] == [0, 1], "move shows the Splats of the first wand or group")
b.turn(1)
check([i for i in range(12) if b.lights.picked[i]] == [4] and not b.did(), "turning shows the next one's")
b.turn(1)
check(b.menu.holder == 501, "and starts over after the last")
b.turn(-1).click()
check(b.did() == [("move", [3], 502)] and b.menu.mode == "idle" and not b.lights.holder, "a press moves the picks there")
b = Bar().turn(1).click().double().click()
b.turn(1)
b.holders.pop()
b.run(20)
check(b.menu.mode == "select" and b.picks() == [0], "a wand that leaves meanwhile: back to the picks, nothing moved")
b.holders = []
b.double().click()
check(b.menu.mode == "select" and not b.did(), "nobody has Splats: move does nothing")

for start in ("idle", "select", "menu", "move"):
    b = Bar()
    if start != "idle":
        b.turn(1).click()
    if start in ("menu", "move"):
        b.double()
    if start == "move":
        b.click()
    ok = b.menu.mode == start
    b.did()
    b.hw.press()
    b.run(1900)
    early = b.did()
    b.run(200)
    late = b.did()
    b.hw.release()
    b.run(600)
    check(ok and not early and late == [("stop_clear",)] and not b.did() and b.menu.mode == "idle",
          f"holding 2 s from {start} stops and clears, once, and does nothing else")

b = Bar().turn(1).click()
b.run(9200)
check(b.menu.mode == "select", "knob mode lasts")
b.run(600)
check(b.menu.mode == "idle" and not any(b.lights.picked) and b.acts[-1] == ("point", None), "until 10 s without use")

b = Bar(0)
b.turn(1).click()
check(b.menu.mode == "idle", "with no Splats the knob stays idle")
b = Bar()
b.filled = [2, 5, 9]
b.turn(1).turn(1)
check(b.menu.pointer == 5, "the pointer visits only spots with a Splat")
b.click()
b.filled = [2, 9]
b.run(20)
check(b.menu.pointer == 2 and b.picks() == [], "a freed spot is dropped")
b.menu.fault = True
b.run(20).click()
check(b.menu.mode == "idle" and not b.did(), "during a bar fault the knob does nothing")

# Slow reads: a card can keep the loop away for a while.
b = Bar().turn(1)
b.hw.press()
b.hw.release()
b.hw.turn(3)
clock.sleep_ms(300)
b.run(600)
check(b.menu.pointer == 3 and b.picks() == [3], "turns and one press during a 300 ms stall are kept")

# The Twist's pressed bit can end up inverted.
b = Bar().turn(1)
b.hw.press()
b.run(80)
b.hw.lose_edge()                 # so the release leaves "pressed" set
b.hw.release()
b.run(3000)
check(not b.did() and b.picks() == [0], "a lost edge does not turn into a hold")
b.turn(1).click()
check(b.picks() == [0, 1], "and the next press counts normally")
b.hw.press()
b.run(50)
b.hw.gone = True
b.run(3000)
check(not b.did() and not b.twist.ok, "a knob that vanishes mid-press does not hold")
b.hw.gone = False
b.run(50)
b.hw.release()
b.run(600)
b.did()
b.turn(1).click()
check(b.twist.ok and b.menu.mode == "select" and not b.did(), "and works when it is back")
b.hw.regs[5], b.hw.regs[6] = 0xFF, 0x7F
b.run(20)
at = b.menu.pointer
b.turn(1)
check(b.menu.pointer == (at + 1) % 12, "the step count may roll over")

# The switch may bounce: extra edges as it closes or opens. Not measured yet.
for where in ("press", "release", "both"):
    for split in range(3):       # edges that fall before the next read
        b = Bar().turn(1)
        for _ in range(3):
            for edge, end in ((b.hw.press, "press"), (b.hw.release, "release")):
                edges = [edge]
                if where in (end, "both"):
                    other = b.hw.release if edge == b.hw.press else b.hw.press
                    edges = [edge, other, edge]
                for i, e in enumerate(edges):
                    if i and i == split:
                        b.run(cfg.KNOB_POLL_MS)
                    e()
                b.run(80 if end == "press" else 600)
        if b.menu.mode != "select" or b.picks() != [0] or b.did():
            break
    else:
        continue
    break
else:
    where = None
check(where is None, "a bouncing press or release counts once")
b = Bar().turn(1)
b.hw.press()
b.hw.release()
b.hw.press()
b.run(2100)
b.hw.release()
b.run(600)
check(b.did() == [("stop_clear",)], "holding still stops the game when the press bounced")
b = Bar().turn(1).click()
b.hw.press()
b.hw.release()
b.hw.press()
b.run(80)
b.hw.release()
b.run(120).click()
check(b.menu.mode == "menu" and b.picks() == [0], "a double press works when it bounces")

b = Bar().turn(1)
b.hw.lose_edge()                 # the press goes unseen, so the release leaves "pressed" set
b.click(after=3000)
n = len(b.did())
for _ in range(5):
    b.click(after=3000)
check(n <= 1 and not b.did(), "after a lost press edge, at most one false hold: the next press corrects it")

# A short loss of the Twist, 100 ms, at any point of a press.
for at in range(0, 200, 10):
    b = Bar().turn(1)
    b.hw.press()
    b.run(at)
    b.hw.gone = True
    b.run(50)
    if at < 80:
        b.hw.release()
    b.run(50)
    b.hw.gone = False
    b.run(30)
    if at >= 80:
        b.hw.release()
    b.run(4000)
    if b.did():
        break
    b.turn(1)
    seen = b.picks()
    b.click()
    if b.did() or b.picks() == seen:
        break
else:
    at = None
check(at is None, "a 100 ms dropout in a press never stops the game, and the next press works")
done("knob")
