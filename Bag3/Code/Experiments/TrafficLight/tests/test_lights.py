"""Light driver, simulated. Run: python3 tests/test_lights.py"""
import time

import tlsim
from tlsim import Chain, lights, lit, most_flashes, wandsim

import lights as L
import tl_config as cfg

check = wandsim.Checker()


def new(power=None):
    tlsim.fresh()
    return L.Lights(power=power)


# order tables
leds = new()
leds.set("a", "top", "RED")
raw = Chain.log[-1][1]
check("A top is chain light 2, RGB: red byte first", raw[6:9] == bytes((24, 0, 0)) and sum(raw) == 24, raw.hex())
cfg.LED_ORDER = "GRB"
leds = new()
leds.set("b", "bottom", "RED")
raw = Chain.log[-1][1]
check("B bottom is chain light 5, GRB: red byte second", raw[15:18] == bytes((0, 24, 0)) and sum(raw) == 24, raw.hex())
cfg.LED_ORDER = "RGB"

# drawing
leds = new()
leds.set_side("both", ["RED", "OFF", "GREEN"])
check("set_side on both sides", lit() == "a:101 b:101", lit())
leds.set_side("a", ["OFF", "YELLOW", "OFF"])
check("one side leaves the other alone", lit() == "a:010 b:101", lit())
for bad in ("NOPE", (1, 2), 7, (1, None, 2)):
    try:
        leds.set_all(bad)
        ok = False
    except ValueError:
        ok = True
    check("a bad color %r is refused and nothing changes" % (bad,), ok and lit() == "a:010 b:101")
leds.set_all((999, -5, 0))
check("numbers outside 0-255 are cut", lights()["a"][0] == (24, 0, 0))
leds.clear()
check("clear", lit() == "a:000 b:000")

# power and current
FULL = (255, 255, 255)
check("start power is the USB level, 24", cfg.POWER == 24)
leds = new()
leds.set_all(FULL)
check("full white at the start power: no value above 24", max(Chain.log[-1][1]) == 24)
leds = new(power=255)
leds.set_all(FULL)
total = sum(Chain.log[-1][1])
check("full white at full power: sum at most 3060 (2.4 A)", 3000 < total <= 3060, "sum %d = %.2f A" % (total, total * 0.2 / 255))
leds.set_all((255, 128, 64))
r, g, b = lights()["a"][0]
leds.set_all((255, 255, 127))
r, g, b = lights()["a"][0]
check("over the limit, all values shrink by the same factor",
      sum(Chain.log[-1][1]) <= 3060 and abs(r - g) <= 1 and abs(b - r * 127 / 255) <= 1, str((r, g, b)))
leds.set_side("both", ["RED", "OFF", "OFF"])
check("under the limit nothing is scaled", lights()["a"][0] == (255, 0, 0))
cfg.MAX_SUM = 99999
leds = new(power=999)
leds.set_all(FULL)
check("raising the config above 2.4 A does nothing", sum(Chain.log[-1][1]) <= 3060)
cfg.MAX_SUM = 3060
check("a power of 0 is dark", sum(L.limit([255] * 18, 0)) == 0)
check("a faint color stays visible at 24", L.limit([3] * 18, 24)[0] == 1)

# fades
leds = new(power=255)
leds.set_all("RED", 200)
leds.wait(100)
mid = lights()["a"][0][0]
leds.wait(100)
check("a fade passes half way and arrives", 100 < mid < 155 and lights()["a"][0][0] == 255, "half way %d" % mid)
n = len(Chain.log)
leds.wait(500)
check("no writes when nothing changes", len(Chain.log) == n)
leds.set_side("both", ["OFF", "GREEN", "OFF"])
before = Chain.log[-1][1]
t0 = time.ticks_ms()
leds.pulse("WHITE", 300)
check("a pulse takes 0.3 s and goes back to what was showing",
      Chain.log[-1][1] == before and time.ticks_ms() - t0 == 300, "%d ms" % (time.ticks_ms() - t0))
leds.level(0.2)
check("dimming scales what is shown", lights()["a"][1][1] == 40, str(lights()["a"][1]))
leds.set_all("RED", 500)
leds.reset()
n = len(Chain.log)
leds.wait(600)
check("reset: dark, and a running fade does not come back", lit() == "a:000 b:000" and len(Chain.log) == n)

# flash limit
for name, power in (("start power", 24), ("full power", 255)):
    leds = new(power)
    for _ in range(40):
        leds.set_all("WHITE")
        time.sleep_ms(25)
        leds.clear()
        time.sleep_ms(25)
    check("a game that strobes at 20 a second, %s: at most 3" % name, most_flashes() == 3, str(most_flashes()))
    leds.set_all("GREEN")
    check("...and the lights end up as asked", lit() == "a:111 b:111")
leds = new()
for _ in range(40):
    leds.set_all("RED")
    time.sleep_ms(50)
    leds.set_all("GREEN")
    time.sleep_ms(50)
check("red to green strobing is limited too", most_flashes() <= 3, str(most_flashes()))
leds = new()
for i in range(60):
    leds.set_side("both", ["RED" if i % 3 == k else "OFF" for k in range(3)])
    time.sleep_ms(40)
check("a fast chase: no light comes on more than 3 times a second", most_flashes() <= 3, str(most_flashes()))
leds = new()
for _ in range(20):
    leds.pulse("WHITE", 100)
check("fast pulses are limited too", most_flashes() <= 3, str(most_flashes()))
leds = new()
t0 = time.ticks_ms()
for _ in range(20):
    leds.clear()
    leds.set_all("BLUE")
    time.sleep_ms(50)
check("clear() then draw in every loop is not a flash and is not slowed", time.ticks_ms() - t0 == 1000,
      "%d ms" % (time.ticks_ms() - t0))
leds = new()
t0 = time.ticks_ms()
for place in ("bottom", "middle", "top"):
    leds.set("both", place, "SKY")
    time.sleep_ms(50)
check("filling up is not a flash and is not slowed", time.ticks_ms() - t0 == 150)

check("only the driver touches the chain", not [k for k in vars(leds) if isinstance(getattr(leds, k), Chain)])
check.finish("all light driver checks passed (simulated)")
