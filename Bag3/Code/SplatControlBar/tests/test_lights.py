"""Lights: python3 tests/test_lights.py"""
from fakes import Pixels, check, clock, done
import bar_config as cfg
from bar_lights import HARD_CAP, Lights


def new(cap=None):
    px = Pixels()
    li = Lights(px, cap)
    li.render()
    return px, li


def draw(li, ms=20):
    clock.sleep_ms(ms)
    return li.render()


def dots(px):
    return [px.led(cfg.RING_MAP[s][0] * 8 + 7) for s in range(12)]


def over(li, px, ms, spot=0):
    """The colors one dot shows during ms, without repeats in a row."""
    out = []
    for _ in range(ms // 20):
        draw(li)
        c = dots(px)[spot]
        if not out or out[-1] != c:
            out.append(c)
    return out


WHITE14 = b"\xff" * 42
px, li = new()
check(px.writes == 1 and max(px.shown) == 0, "first frame is dark and is written")
check(not draw(li) and px.writes == 1, "an unchanged frame is not written again")

for s in range(12):
    li.mirror(s, WHITE14)
    li.picked[s] = True
draw(li)
check(px.peak == 63 and min(px.shown) == 63, "all 96 white is cut to 25%")
amps = sum(px.shown) / (96 * 3 * 255) * 5.8
check(amps < 1.5, f"which is {amps:.2f} A by the 5.8 A estimate")
px, li = new(cap=5)
li.mirror(0, WHITE14)
draw(li)
check(px.peak == int(255 * HARD_CAP), "a too high setting is cut to the hard cap")

px, li = new()
leds = bytearray(42)
leds[0:3] = b"\x10\x00\x00"        # arm 0 inner, dim red
leds[3:6] = b"\x00\xff\x00"        # arm 0 outer, green: brighter
leds[36:39] = b"\x00\x00\xff"      # arm 6 inner, blue
li.mirror(11, leds)
draw(li)
base = cfg.RING_MAP[11][0] * 8
check(px.led(base) == (0, 63, 0) and px.led(base + 6) == (0, 0, 63), "an arm shows its brighter LED")
check(cfg.RING_MAP[11][0] == 6, "spot 12 follows spot 6 on the chain")
li.clear(11)
draw(li)
check(max(px.shown) == 0, "clear() darkens the ring")
check(sorted(r[0] for r in cfg.RING_MAP) == list(range(12)), "the ring map uses every ring once")

old = cfg.RING_MAP
cfg.RING_MAP = ((3, 2, -1),) + old[1:3] + ((0, 0, 1),) + old[4:]
li.mirror(0, leds)
draw(li)
check(px.led(3 * 8 + 2) == (0, 63, 0) and px.led(3 * 8 + 3) == (0, 0, 63), "a ring can start anywhere and run backwards")
cfg.RING_MAP = old

W, Y, OFF = (63, 63, 63), (63, 42, 0), (0, 0, 0)
px, li = new()
check(dots(px)[0] == OFF, "no battery reading: the dot stays off")
li.battery[:4] = ["good", "low", "critical", None]
check(over(li, px, 2000, 0) == [(0, 63, 0)], "good battery: steady green")
check(over(li, px, 2000, 1) == [(63, 42, 0)], "low: steady yellow")
seen = over(li, px, 2000, 2)
check(set(seen) == {(63, 0, 0), OFF} and len(seen) >= 4, "critical: red blinks")
li.pairing[0] = True
check(over(li, px, 1000) == [(0, 0, 63)], "pairing hides battery")
li.error[0] = True
seen = over(li, px, 2400)
check(set(seen) == {Y, OFF} and len(seen) >= 7, "error hides pairing and blinks yellow, unlike a low battery")
li.pointer = 0
check(set(over(li, px, 1200)) == {W, OFF}, "the pointer hides error")
dark = sum(li.dot(0, t) == cfg.OFF for t in range(6000)) / 6000
li.picked[0] = True
dark2 = sum(li.dot(0, t) == cfg.OFF for t in range(6000)) / 6000
check(dark == 0.5 and 0 < dark2 < 0.2, "a pick under the pointer is steady with a short gap")
li.pointer = None
check(over(li, px, 1200) == [W], "a pick is steady white")
li.holder = True
check(set(over(li, px, 1200)) == {W, OFF}, "a holder's Splats blink while one is chosen")



def arms(px):
    return [px.led(i) for i in range(96) if i % 8 != 7]


def frames(li, px, ms):
    """(the arms' colors, the dots' colors) of each frame."""
    out = []
    end = clock.ticks_ms() + ms - 25     # a frame takes 20 to 23 ms
    while clock.ticks_ms() < end:
        draw(li)
        out.append((set(arms(px)), dots(px)))
    return out


def peaks(levels):
    """How often it went up and then down again."""
    ways = [b > a for a, b in zip([0] + levels, levels + [0]) if a != b]
    return sum(a and not b for a, b in zip(ways, ways[1:]))


R = (63, 0, 0)
px, li = new()
li.mirror(2, WHITE14)
li.pointer = 4
li.battery[0] = "critical"
li.fault = True
clock.sleep_ms(1200 - clock.ticks_ms() % 1200)
f = frames(li, px, 1200)
check(all(len(a) == 1 and max(a) in (R, OFF) for a, d in f), "a bar fault blinks all arms red in step")
check(peaks([max(a)[0] for a, d in f]) == 2, "twice per cycle")
check(all(set(d) == {OFF} for a, d in f), "with every dot off")
li.card()
li.failed()
check(all(set(d) == {OFF} for a, d in frames(li, px, 600)), "a card doesn't light the dots in a fault")

px, li = new()
li.mirror(2, WHITE14)
li.battery[0] = "good"
li.failed()
f = frames(li, px, 1200)
reds = [max(a)[0] for a, d in f]
check(all(len(a) == 1 and max(a)[1:] == (0, 0) for a, d in f), "didn't work: all arms red")
check(peaks(reds) == 2 and max(reds) > 55 and len(set(reds)) > 20, "two soft pulses")
check(all(d == [(0, 63, 0)] + [OFF] * 11 for a, d in f), "the dots go on as they were")
f = frames(li, px, 1000)
check(all(a == {W, OFF} for a, d in f), "then the arms show the Splats again, once only")

li.pointer = 4
li.error[5] = True
li.card()
f = frames(li, px, 600)
blue = [d[0][2] for a, d in f]
check(all(len(set(d)) == 1 for a, d in f), "a card: all 12 dots alike, over the pointer and errors")
check(all(d[0][1] == 0 and d[0][0] <= d[0][2] for a, d in f) and max(blue) > 55, "purple")
check(peaks(blue) == 1 and len(set(blue)) > 20, "one soft pulse")
check(all(a == {W, OFF} for a, d in f), "the arms go on showing the Splats")
check(set(over(li, px, 1200, 0)) == {(0, 63, 0)} and W in over(li, px, 1200, 4), "then the dots are back")
li.pointer = None
li.error[5] = False
li.card()
frames(li, px, 200)
li.failed()
f = frames(li, px, 1700)
purple = [i for i, (a, d) in enumerate(f) if d[1][2]]
red = [i for i, (a, d) in enumerate(f) if a != {W, OFF}]
check(purple and red and purple[-1] < red[0], "an unknown card: the purple pulse first, then red")
check(peaks([max(a)[0] for a, d in f][red[0]:red[-1] + 1]) == 2, "two red pulses")

li.error = [True] * 12
apart = False
for _ in range(120):
    draw(li)
    apart = apart or len(set(dots(px))) == 2
check(apart, "12 Splat errors do not blink in step")
period = [li.dot(0, t) != cfg.OFF for t in range(1200)]
check(sum(not a and b for a, b in zip([period[-1]] + period, period)) == 2, "an error blinks twice per cycle")
done("lights")
