"""Traffic light mode and feedback, simulated. Run: python3 tests/test_traffic.py"""
import time

import tlsim
from tlsim import Chain, lights, lit, most_flashes, wandsim

import lights as L
import tl_config as cfg
import traffic as T

check = wandsim.Checker()


def new():
    tlsim.fresh()
    leds = L.Lights()
    t = T.TrafficLight(leds)
    t.draw()
    return leds, t


leds, t = new()
check("starts on red, both sides", lit() == "a:100 b:100" and lights()["a"][0][0] == 24)
for name, want in (("yellow", "010"), ("green", "001"), ("red", "100"), ("red", "100")):
    t.press(name)
    check("%s shows only its own light" % name, lit() == "a:%s b:%s" % (want, want), lit())
for name in ("red", "yellow", "green"):
    t.press(name)
check("several at once: the last one wins", lit() == "a:001 b:001")

for _ in range(599):
    time.sleep_ms(1000)
    t.tick()
bright = lights()["a"][2][1]
time.sleep_ms(1000)
t.tick()
dim = lights()["a"][2][1]
check("dims after 10 minutes, not before, and not off", bright == 18 and 0 < dim < bright, "%d -> %d" % (bright, dim))
for _ in range(100):
    time.sleep_ms(60000)
    t.tick()
check("still on after 100 more minutes", lit() == "a:001 b:001")
t.touch()
check("a card wakes it with the same light", lights()["a"][2][1] == 18)
time.sleep_ms(cfg.LEFT_ALONE_MS)
t.tick()
t.press("red")
check("a button wakes it and picks its light", lights()["a"][0][0] == 24 and lit() == "a:100 b:100")


def timed(fn, *a):
    Chain.log = Chain.log[-1:]
    t0 = time.ticks_ms()
    fn(*a)
    return time.ticks_ms() - t0


for light in ("red", "yellow", "green"):
    leds, t = new()
    t.press(light)
    time.sleep_ms(2000)
    before = Chain.log[-1][1]
    ms = timed(T.card_read, leds)
    peak = max(Chain.log, key=lambda e: sum(e[1]))[1]
    r, g, b = lights(peak)["a"][0]
    check("card read on %s: a soft pale purple pulse, 0.3 s, back" % light,
          ms <= 350 and lit(peak) == "a:111 b:111" and b > r > g > 0 and Chain.log[-1][1] == before, "%d ms" % ms)
    time.sleep_ms(2000)
    ms = timed(T.failed, leds)
    allred = [e for e in Chain.log if all(lights(e[1])[s][k] == (24, 0, 0) for s in "ab" for k in range(3))]
    groups = 1 + sum(1 for a, b in zip(allred, allred[1:]) if b[0] - a[0] > 200)
    check("didn't work on %s: every light red twice, then back" % light,
          groups == 2 and Chain.log[-1][1] == before, "%d pulses, %d ms" % (groups, ms))
    check("...within the flash limit", most_flashes() <= 3, str(most_flashes()))
    time.sleep_ms(2000)
    timed(T.busy, leds)
    top = [e[0] for e in Chain.log if all(v == (24, 6, 0) for s in "ab" for v in lights(e[1])[s])]
    check("controller busy on %s: every light amber twice, then back" % light,
          1 + sum(1 for a, b in zip(top, top[1:]) if b - a > 200) == 2 and top and Chain.log[-1][1] == before
          and most_flashes() <= 3, str(len(top)))
    time.sleep_ms(2000)
    # the worst real case: a card pulse straight into a failure, twice
    Chain.log = Chain.log[-1:]
    for _ in range(2):
        T.card_read(leds)
        T.failed(leds)
    check("...also card read + didn't work, twice in a row", most_flashes() <= 3 and Chain.log[-1][1] == before,
          str(most_flashes()))

leds, t = new()
leds.clear()
ms = timed(T.power_on, leds)
seen = []
for _, raw in Chain.log:
    if not seen or seen[-1] != lit(raw)[2:5]:
        seen.append(lit(raw)[2:5])
check("power on fills from the bottom in about 1 s", seen == ["000", "001", "011", "111", "000"] and 900 <= ms <= 1100, "%s %d ms" % (seen, ms))
for radio, reader, want in ((False, True, "001"), (True, False, "010"), (False, False, "011")):
    ms = timed(T.warn, leds, radio, reader)
    check("warning, radio %s, reader %s" % (radio, reader), lit(Chain.log[1][1]) == "a:%s b:%s" % (want, want) and ms == 2000)
check("no warning when all is well", timed(T.warn, leds, True, True) == 0)

Chain.log = []
for got in range(0, 8001, 200):
    T.loading(leds, got, 8000)
    time.sleep_ms(20)
seen = []
for _, raw in Chain.log:
    if not seen or seen[-1] != lit(raw)[2:5]:
        seen.append(lit(raw)[2:5])
sums = [sum(raw) for _, raw in Chain.log]
check("loading fills upward and never gets darker", seen == ["001", "011", "111"] and sums == sorted(sums), str(seen))
T.loading(leds, 0, 0)
check("loading with an unknown size is safe", lit() == "a:001 b:001")
check("worked: all green, under 1 s", timed(T.worked, leds) < 1000 and lights()["b"][1] == (0, 18, 0))
check.finish("all traffic light mode checks passed (simulated)")
