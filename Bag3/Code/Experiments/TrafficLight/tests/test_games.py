"""The two sample games, with the real main loop. Run: python3 tests/test_games.py"""
import os
import random

import tlsim
from tlboot import Station
from tlsim import Chain, lights, lit, most_flashes, wandsim

check = wandsim.Checker()
G = {n[:-3]: open(os.path.join(tlsim.SRC, "games", n)).read()
     for n in os.listdir(os.path.join(tlsim.SRC, "games")) if n.endswith(".py")}
check("game names fit the 16-letter limit", all(len(n) <= 16 for n in G), str(sorted(G)))


def spans(s, start, end):
    """[(pattern, ms it lasted)] from start to end."""
    out, prev = [], None
    for ms, raw in Chain.log:
        p = tlsim.lit(raw)
        if start <= ms <= end and p != prev:
            out.append([p, ms])
            prev = p
    return [(p, (out[i + 1][1] if i + 1 < len(out) else end) - ms) for i, (p, ms) in enumerate(out)]


random.seed(3)
s = Station(games=G)
s.show_card(3000, "redgreen")
s.run(4500)
s.run(60000)
got = spans(s, 3000, 60000)
got = got[[p for p, _ in got].index("a:000 b:000") + 1:]      # from the game's first light
seq = [p[2:5] for p, _ in got]
check("redgreen: red, green, yellow, red ...", seq[:7] == ["100", "001", "010", "100", "001", "010", "100"], str(seq))
greens = [ms for p, ms in got[:-1] if p[2:5] == "001"]
check("redgreen: greens last 3 to 7 s, not all the same", 3000 <= min(greens) and max(greens) <= 7300 and len(set(greens)) > 1, str(greens))
for i, b in enumerate(("green", "red", "yellow")):
    s.press(60500 + i * 900, b)
    s.run(60500 + i * 900 + 300)
    check("redgreen: the %s button jumps to its light" % b, lit()[2:5] == {"red": "100", "yellow": "010", "green": "001"}[b], lit())
s.show_card(65000, "stop")
s.run(67500)
check("redgreen: a stop card ends it", s.main._RUNNING is None and lit() == "a:100 b:100")
s.tell(68000, {"type": "start_game", "name": "freezelights"})
s.run(69500)
a = lights()
check("freezelights: starts dancing, top dark", s.main._RUNNING == "freezelights" and lit() == "a:011 b:011", lit())
s.press(70000, "red")
s.run(70600)
f1 = lights()
check("freezelights: red button freezes, one steady light on top", lit() == "a:100 b:100" and f1["a"][0][2] > f1["a"][0][0], str(f1["a"]))
n = len(Chain.log)
s.run(72800)
check("...and nothing moves", len(Chain.log) == n)
s.press(73000, "green")
s.run(74500)
check("...the green button dances again", lit() == "a:011 b:011", lit())
s.run(180000)
seq = [p[2:5] for p, ms in spans(s, 75000, 180000) if ms > 1500]
check("freezelights: goes on by itself between dance and freeze", seq.count("100") >= 4 and seq.count("011") >= 4, str(seq))
s.tell(180500, {"type": "stop"})
s.run(181000)
check("freezelights: stop ends it", s.main._RUNNING is None and lit() == "a:100 b:100")
gaps = [b[0] - a[0] for a, b in zip(Chain.log, Chain.log[1:]) if 74000 < a[0] < 78000]
long = [g for g in gaps if g > 60]
check("fades keep moving during card checks (a pause only between two fades)", len(long) <= 4, "%d pauses in 4 s, longest %d ms" % (len(long), max(gaps)))
s = Station(games=G, reader=False)
for i, n in enumerate(sorted(G)):
    s.tell(6000 + i * 5000, {"type": "start_game", "name": n})
    s.run(9000 + i * 5000)
    check("%s runs without a card reader" % n, s.main._RUNNING == n)
check("within the flash limit", most_flashes() <= 3, str(most_flashes()))
check.finish("all sample game checks passed (simulated)")
