"""The bench scripts themselves, with a pretend person at a pretend station:
each test must be able to say PASS and FAIL. Run: python3 tests/test_bench.py"""
import builtins
import json
import os
import shutil
import sys

import tlboot
import tlsim
from tlboot import ME, Station
from tlsim import Chain, lights, wandsim

check = wandsim.Checker()
shutil.copy(os.path.join(tlsim.SRC, "bench", "bench.py"), tlboot.FLASH)
ROOT = os.path.join(tlboot.TMP, "root")
os.makedirs(ROOT, exist_ok=True)
F = {k: os.path.join(ROOT, v) for k, v in (("LOG", "bench.json"), ("MAIN", "main.py"), ("KEPT", "main_kept.py"))}
builtins.print, real_print = (lambda *a, **k: out.append(" ".join(map(str, a)))), builtins.print
out = []


def go(n, answers=(), person=None, reader=True, radio=True, keep=False, battery=False, setup=None, until=10 ** 7):
    """Runs bench test n. answers: a list, or a function of the question."""
    if not keep:
        for p in F.values():
            if os.path.exists(p):
                os.remove(p)
        with open(F["MAIN"], "w") as f:
            f.write("the real one")
    s = Station(reader=reader, radio=radio, boot=False)
    out.clear()
    left = list(answers) if not callable(answers) else None
    builtins.input = lambda q="": answers(q) if left is None else left.pop(0)
    res = {}

    def main():
        import bench
        for k, v in F.items():
            setattr(bench, k, v)
        if setup:
            setup(bench)
        res["r"] = bench.on_battery(n) if battery else bench.run(n)
        res["end"] = s.sim.now
    t = s.sim.spawn("bench", main)
    if person:
        person(s)
    try:
        s.sim.run_until(lambda: "end" in res, until, 20)
    except Exception:
        builtins.print = real_print
        raise
    return res.get("r", "never ended"), "\n".join(out), s


def verdict(label, got, want):
    r, text, s = got
    builtins.print = real_print
    check(label, r is want, repr(r) + " " + text[-160:].replace("\n", " | "))
    builtins.print = lambda *a, **k: out.append(" ".join(map(str, a)))
    return text, s


def eye(swap=False):
    """Answers test 1 from the simulated light."""
    def answer(q):
        rgb = lights()["a"][2]
        i = max(range(3), key=lambda k: rgb[k])
        return ("grb" if swap else "rgb")[i]
    return answer


verdict("1 passes", go(1, eye()), True)
text, s = verdict("1 fails when red and green are swapped", go(1, eye(True)), False)
check_later = ['LED_ORDER = "GRB"' in text, max(max(raw) for _ms, raw in Chain.log) <= 24]
text, _ = verdict("1 fails when nothing lights", go(1, ["n", "n", "n"]), False)
check_later.append("DI" in text and "LED_TIMING" in text)
verdict("2 passes", go(2, ["ab", "am", "at", "bt", "bm", "bb"]), True)
text, _ = verdict("2 fails with side B upside down", go(2, ["ab", "am", "at", "bb", "bm", "bt"]), False)
check_later.append('"b": (5, 4, 3)' in text)


def nine(skip=None, twice=None):
    def person(s):
        at = 500
        for i in range(9):
            b = ("red", "yellow", "green")[i // 3]
            if i != skip:
                s.press(at, b)
                if i == twice:
                    s.press(at + 200, b)
                at += 1000
            else:
                at += 15800
    return person


verdict("3 passes", go(3, person=nine()), True)
verdict("3 fails when one end is dead", go(3, person=nine(skip=4)), False)
verdict("3 fails when a press counts twice", go(3, person=nine(twice=7)), False)
verdict("4 passes", go(4, person=lambda s: s.show_card(2000, "stop")), True)
verdict("4 fails without a reader", go(4, reader=False), False)
verdict("4 fails without a card", go(4), False)


def taps(n):
    def person(s):
        for i in range(n):
            s.show_card(500 + i * 2500, "stop", ms=1200)
    return person


verdict("5 passes", go(5, ["12"], taps(10)), True)
verdict("5 fails when 8 of 10 read", go(5, ["12"], taps(8)), False)


def quick(n):
    def person(s):
        s.show_card(100, "stop", ms=0)
        for i in range(n):
            s.press(3500 + i * 230, ("red", "yellow", "green")[i % 3], 90)
    return person


text, _ = verdict("6 passes, 60 quick presses", go(6, ["60"], quick(60)), True)
verdict("6 fails when the counts differ", go(6, ["61"], quick(60)), False)
verdict("6 fails if nothing was pressed", go(6, ["0"], quick(0)), False)


def sender(*msgs):
    def person(s):
        for i, m in enumerate(msgs):
            s.tell(4000 + i * 3000, m)
    return person


STOP, START = {"type": "stop"}, {"type": "start_game", "name": "any"}
verdict("7 passes", go(7, person=sender(STOP, START)), True)
verdict("7 fails when start_game never comes", go(7, person=sender(STOP)), False)
verdict("7 fails without a radio", go(7, radio=False), False)
verdict("10 passes", go(10, ["yellow 255 90 0", "what", "yellow 1 2", ""] + ["y", "y"]), True)
verdict("10 fails in sunlight", go(10, ["", "y", "n"]), False)

# ---- on battery ----
brightest = {}
for n, ready, during, after in (
        (8, ["y"], lambda s: [s.press(1000 + i * 2000, "green") for i in range(7)], ["n", "2.1"]),
        (9, ["y"], None, ["n", "n"]),
        (11, ["40", "y"], None, ["n", "38", "55"])):
    r, text, s = go(n, ready)
    temp = open(F["MAIN"]).read()
    compile(temp, "main.py", "exec")
    armed = "bench.on_battery(%d)" % n in temp and temp.index("espnow") < temp.index("import bench")
    r2, _, s2 = go(n, person=during, keep=True, battery=True)
    brightest[n] = max(sum(raw) for _ms, raw in Chain.log)
    back = open(F["MAIN"]).read() == "the real one" and not any(Chain.log[-1][1])
    text, _ = verdict("%d on battery: set up, runs, passes" % n, go(n, after, keep=True), True)
    check_later.append(r is None and armed and back)
    bad = {8: ["n", "2.6"], 9: ["n", "y"], 11: ["n", "45", "60"]}[n]
    go(n, ready)
    go(n, person=during, keep=True, battery=True)
    verdict("%d fails on a bad reading" % n, go(n, bad, keep=True), False)
    go(n, ready)
    go(n, person=lambda s: s.press(20500 if n > 8 else 900, "red"), keep=True, battery=True)
    ended = not any(Chain.log[-1][1])
    verdict("%d fails when the red bar stops it" % n, go(n, after, keep=True), False)
    check_later.append(ended)
verdict("13 passes", go(13, ["10", "y", "n"]), True)
verdict("14 passes", go(14, ["6.5"]), True)
builtins.print = real_print
check("advice, power levels, main.py put back, lights off at the end", all(check_later), str(check_later))
check("current limit holds in the battery tests", brightest[8] <= 3060 and brightest[9] <= 3060 and brightest[8] > 2900, str(brightest))
check("heat test stays at the config's power", brightest[11] <= 24 * 18, str(brightest))
check.finish("all bench script checks passed (simulated)")
