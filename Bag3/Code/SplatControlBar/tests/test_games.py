"""The template and the example game on a fake bar: python3 tests/test_games.py"""
import fakes
import random
import sys
from fakes import check, clock, done
from fake_bar import FakeBar, Stop

sys.path.insert(0, fakes.HERE + "/../games")
import popup_bar
import template_bar

random.seed(7)


def run(play, spots, seconds, on_tick):
    """Play for a time; on_tick(bar, ms since the start) acts as the children."""
    start = clock.ticks_ms()

    def step(bar):
        t = clock.ticks_ms() - start
        on_tick(bar, t)
        bar.stopping = t >= seconds * 1000

    bar = FakeBar(step)
    bar.connect(*spots)
    bar.begin()
    try:
        play(bar)
    except Stop:
        return bar
    raise AssertionError("the game returned by itself")


def yellow(bar):
    return [s for s in bar.splats() if bar.shown.get(s) == "turnyellow"]


def quacks(bar):
    return sum(1 for _, _, w in bar.sent if w == "duck")


def busiest(bar):
    """Most commands one Splat got within any second (it takes about 20)."""
    most = 0
    for spot in range(12):
        ts = [t for t, s, _ in bar.sent if s == spot]
        for i, t in enumerate(ts):
            most = max(most, sum(1 for u in ts[i:] if u < t + 1000))
    return most


# ─── Pop-up ───

seen = []


def watch(bar, t):
    if t > 200:
        seen.append(len(yellow(bar)))


run(popup_bar.play, range(12), 5, watch)
check(set(seen) == {4}, "12 Splats, nobody plays: 4 yellow")

seen = []
run(popup_bar.play, (3,), 3, watch)
check(set(seen) == {1}, "1 Splat: it is yellow")


def player(bar, t):
    """Presses a yellow Splat every 300 ms, for 100 ms."""
    if t % 300 == 0 and yellow(bar):
        bar.press(yellow(bar)[0])
    elif t % 300 == 100:
        for s in range(12):
            bar.release(s)


bar = run(popup_bar.play, range(12), 60, player)
wins = sum(1 for _, s, w in bar.sent if w == "horse" and s == 0)
check(quacks(bar) > 100 and wins == quacks(bar) // 20, f"a minute of play: {quacks(bar)} pops, {wins} wins")

bar = run(popup_bar.play, (5,), 20, player)
check(quacks(bar) > 20, "1 Splat keeps playing")


def wrong(bar, t):
    if t > 200:
        for s in bar.splats():
            if s not in yellow(bar):
                bar.press(s)
                bar.release(s)


check(quacks(run(popup_bar.play, range(12), 5, wrong)) == 0, "pressing blue ones does nothing")


def stamp(bar, t):
    """All 12 pressed and let go in the same instant, 10 times a second."""
    if t % 100 == 0:
        for s in range(12):
            bar.press(s)
            bar.release(s)


bar = run(popup_bar.play, range(12), 30, stamp)
check(quacks(bar) > 40, f"fast presses on all 12: {quacks(bar)} pops")
check(busiest(bar) <= 20, f"no Splat gets over 20 commands a second (most: {busiest(bar)})")


def late(bar, t):
    if t == 1000:
        bar.connect(8)
    if t == 2000:
        seen.append(yellow(bar))


seen = []
run(popup_bar.play, (), 3, late)
check(seen == [[8]], "starts with no Splats, plays when one connects")

gaps = [0]
last = [0, 0]                   # quacks so far, and when that last changed


def flaky(bar, t):
    """Splats leave and come back all the time while somebody plays."""
    player(bar, t)
    if t % 700 == 0:
        s = random.choice(range(12))
        if s in bar._up:
            bar.drop(s)
        else:
            bar.connect(s)
    if t % 100 == 0:
        if quacks(bar) != last[0] or not bar.splats():
            last[:] = [quacks(bar), t]
        gaps.append(t - last[1])


bar = run(popup_bar.play, range(12), 120, flaky)
check(max(gaps) < 3500, f"2 minutes of dropouts: {quacks(bar)} pops, longest pause {max(gaps)} ms (a win is 2500)")

# ─── Template ───


green = []


def class_of_wands(bar, t):
    if t == 100:
        for w in range(25):
            bar.wand(f"wand{w}")
    if t == 400:
        bar.wand("wand3", {"hit": 1})
        bar.connect(11)
        bar.press(2)
    if t == 500:
        green.append(bar.shown[2])
        bar.release(2)


bar = run(template_bar.play, range(4), 2, class_of_wands)
roles = [bar.role(w) for w in bar.wands()]
check(green == ["turngreen"] and bar.shown[2] == "turnblue", "template: press and release")
check(bar.shown[11] == "turnblue", "template: a late Splat gets its color")
check((roles.count("red"), roles.count("blue")) == (13, 12), "template: 25 wands arrive at once: 13 red, 12 blue")

done("test_games")
