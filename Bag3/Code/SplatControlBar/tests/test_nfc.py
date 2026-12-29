"""Card reader and knob on one bus: python3 tests/test_nfc.py"""
from fakes import Bus, FakePN532, FakeTwist, check, clock, done
import bar_config as cfg
from bar_knob import Knob, Twist
from bar_nfc import BarPN532, CardReader


class Bar:
    def __init__(self):
        self.pn = FakePN532()
        self.tw = FakeTwist()
        bus = Bus(self.pn, self.tw)
        self.knob = Knob(Twist(bus))
        self.cards = CardReader(BarPN532(bus), {"jumpin", "stop"}, {"getcode"}, self.between, self.tap,
                                lambda: self.bad.append(clock.ticks_ms()))
        self.bad = []            # when a card was refused
        self.taps = []           # pages read when each tap was seen
        self.got = []
        self.events = []
        self.passes = 0
        self.mid = None          # (page, call): something that happens mid-read
        self.gap = 0             # longest time the knob went unread, ms
        self._last = clock.ticks_ms()

    def tap(self):
        self.taps.append(self.pn.pages)

    def between(self):
        if self.mid and self.pn.pages >= self.mid[0]:
            self.mid[1]()
            self.mid = None
        self.events += self.knob.poll()
        now = clock.ticks_ms()
        self.gap = max(self.gap, now - self._last)
        self._last = now
        self.passes += 1

    def run(self, ms):
        end = clock.ticks_ms() + ms
        while clock.ticks_ms() < end:
            self.between()
            r = self.cards.poll()
            if r:
                self.got.append(r[0])
            clock.sleep_ms(1)
        return self


b = Bar().run(100)
b.gap = 0
b.run(5000)
check(b.pn.searches == 1 and b.pn.begins == 1 and b.cards.ok, "one search waits for a card")
check(b.gap <= 5, f"with no card the loop never stalls (longest pass {b.gap} ms)")

b.pn.put("jumpin")
b.gap = 0
b.passes = 0
b.run(400)
check(b.got == ["jumpin"], "a card is read once")
check(b.taps == [0], "the tap is announced before the first page is read")
check(b.gap <= 60, f"knob and lights keep running during the read (longest wait {b.gap} ms)")
b.run(5000)
check(b.got == ["jumpin"] and len(b.taps) == 1 and not b.bad and b.pn.pages <= 17, "a card left lying is not read again")
b.pn.lift()
b.run(2000)
b.pn.put("jumpin")
b.run(500)
check(b.got == ["jumpin"] * 2, "the same card counts again after it was lifted")
b.pn.put("stop", b"\x04\x55\x66\x77")
b.run(700)
check(b.got[-1] == "stop" and len(b.got) == 3, "another card counts at once")
check(not b.bad, "no known card is called bad")

for text, want in (("splat-AB4200007EB6", "splat-ab4200007eb6"), ("getcode:jumpin@7a3f",) * 2, ("hello", None)):
    b.pn.lift()
    b.run(2000)
    b.pn.put(text)
    n = len(b.taps)
    b.bad = []
    at = clock.ticks_ms()
    b.run(1500)           # an unknown card is read three times
    check(len(b.taps) == n + 1, "one announcement per tap")
    check(len(b.bad) == (want is None), "called bad once" if want is None else "not called bad")
    if want is None:
        late = b.bad[0] - at
        b.run(5000)
        check(len(b.bad) == 1 and b.got.count(None) == 1, f"left lying: not again (bad after {late} ms)")
    check(b.got[-1] == want, f"card {text} gives {want}")

b.pn.lift()
b.run(2000)
b.events = []


def use():
    b.tw.turn(5)
    b.tw.press()


b.mid = (b.pn.pages + 3, use)
b.pn.put("jumpin")
b.run(300)
b.tw.release()
b.run(900)
check(b.mid is None and b.got[-1] == "jumpin" and sum(n for e, n in b.events if e == "turn") == 5
      and ("press", 0) in b.events, "turning and pressing in the middle of a read works")

n = len(b.got)
b.pn.lift()
b.run(2000)
b.mid = (b.pn.pages + 2, b.pn.lift)
b.pn.put("jumpin")
b.run(3000)
check(b.cards.ok and b.got[n:] == [None] and len(b.bad) == 2, "a card pulled away mid-read is called bad, once")
b.mid = (b.pn.pages + 2, b.pn.lift)
b.pn.put("jumpin")
b.run(200)
b.pn.put("jumpin")
b.run(1500)
check(b.got[n + 1:] == ["jumpin"] and len(b.bad) == 2, "back within half a second: read, not called bad")
b.pn.lift()
b.run(2000)
b.mid = (b.pn.pages + 2, b.pn.lift)
b.pn.put("jumpin")
b.run(900)
b.pn.put("jumpin")
b.run(600)
check(b.got[n + 2:] == [None, "jumpin"] and len(b.bad) == 3, "called bad, then tapped again soon: read")
b.pn.lift()
b.run(2000)
b.pn.put("stop")
b.run(600)
check(b.got[-1] == "stop", "and the next card reads")
b.pn.lift()

b.pn.gone = True
b.run(3000)
check(not b.cards.ok, "a reader that vanishes is noticed")
b.pn.gone = False
b.run(cfg.READER_RETRY_MS + 200)
b.pn.put("jumpin", b"\x04\x01\x01\x01")
b.run(600)
check(b.cards.ok and b.got[-1] == "jumpin", "and comes back by itself")
b.pn.lift()
b.run(300)
n = b.pn.searches
b.run(cfg.READER_REFRESH_MS + 500)
check(b.pn.searches == n + 1, "a long search is restarted")
b.pn.silent = True
b.gap = 0
b.run(30_000)
check(not b.cards.ok and b.gap < 2500, f"a silent reader blocks for at most {b.gap} ms, under the watchdog")
for bad in (1, 2, 3):
    b = Bar().run(100)
    b.pn.bad_pages = bad
    b.pn.put("jumpin")
    b.run(1500)
    if b.got != (["jumpin"] if bad < 3 else [None]):
        break
else:
    bad = None
check(bad is None, "a card whose first read fails is tried 3 times while it lies there, then counts as unknown")
b = Bar()
b.pn.glitches = 1                # at power-on
b.run(100)
b.pn.put("jumpin")
b.run(400)
check(b.got == ["jumpin"], "one bus error at power-on costs no card")
b.pn.lift()
b.run(2000)
b.pn.glitches = 1                # and later
b.run(50)
b.pn.put("stop")
b.run(400)
check(b.got[-1] == "stop", "nor does one later")
b.pn.lift()
b.pn.gone = True
b.run(300)
n = b.pn.begins
b.pn.gone = False
b.run(3000)
check(b.pn.begins == n and not b.cards.ok, "after a second failure it waits 5 s")
b = Bar()
b.pn.gone = True
b.tw.turn(0)
b.run(300)
b.tw.turn(2)
b.run(50)
check(("turn", 2) in b.events, "the knob works without a reader")
done("nfc")
