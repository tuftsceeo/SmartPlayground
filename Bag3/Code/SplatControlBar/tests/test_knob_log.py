"""knob_log.py and knob_reads.py with a made-up knob: python3 tests/test_knob_log.py
CPython only, like the script. It shows that bounce is noticed and counted, not whether the
real switch bounces."""
import subprocess      # these need the real clock, so before fakes
import tempfile
import threading
import fakes
from fakes import Bus, FakeTwist, Random, check, clock, done
import contextlib
import io
import os
import sys
import types

sys.path.insert(0, fakes.HERE + "/../bench")
sys.modules["machine"].SoftI2C = lambda sda, scl, freq: Bus(hw)
sys.modules["machine"].Pin = lambda n: n
import knob_log
import knob_reads
from knob_log import BenchError, Log


class Over(Exception):
    pass


def recorded(plan, stop, gone=False):
    """The board's lines while plan happens: (ms, what to do)."""
    global hw
    hw = FakeTwist()
    hw.gone = gone
    start, todo, step = clock.ticks_ms(), sorted(plan, key=lambda p: p[0]), clock.sleep_ms

    def sleep_ms(ms):
        for _ in range(4):               # so edges fall between and inside reads
            clock.us += 250
            while todo and (clock.us / 1000 - start) >= todo[0][0]:
                todo.pop(0)[1]()
        if clock.ticks_ms() - start > stop:
            raise Over
    asked = types.SimpleNamespace(register=lambda *a: None, poll=lambda ms: [1])
    knob_reads.select = types.SimpleNamespace(poll=lambda: asked, POLLIN=1)
    clock.sleep_ms = sleep_ms
    out, stdin = io.StringIO(), sys.stdin
    sys.stdin = io.StringIO("." * 99999)
    try:
        with contextlib.redirect_stdout(out):
            knob_reads.main()
    except Over:
        pass
    finally:
        clock.sleep_ms, sys.stdin = step, stdin
    return out.getvalue().splitlines()


def presses(n, bounce=(), gap=0.3, hold=90, pause=700, seed=3):
    """n presses. bounce: "press" and/or "release". Edges `gap` ms apart."""
    rnd, plan, t = Random(seed), [], 500
    for _ in range(n):
        t += pause + rnd.below(300) + rnd.below(40) / 4
        for end, edge, other in (("press", "press", "release"), ("release", "release", "press")):
            for i, name in enumerate([edge, other, edge] if end in bounce else [edge]):
                plan.append((t + i * gap, lambda name=name: getattr(hw, name)()))
            t += hold + rnd.below(40)
    return plan, t + 1000


def judge(lines, made=50):
    log = Log()
    for line in lines:
        log.take(line)
    r = log.results(made)
    return r, knob_log.summary(r, "test")


r, text = judge(recorded(*presses(50)))
if "-v" in sys.argv:
    print(text)
check(r["presses"] == 50 and not r["bounces"] and r["clicks"] == 50, "a clean switch: 50 presses, no bounce")
check("PASS: no bounce" in text and r["slowest"] <= 15 and not r["gaps"], f"read every 10 ms, slowest {r['slowest']}")
for where in (("press",), ("release",), ("press", "release")):
    for gap in (0.3, 2, 6):
        r, text = judge(recorded(*presses(50, where, gap)))
        # Between two reads a release that bounces looks clean: the bar can't see it either.
        seen = 45 if "press" in where or gap == 6 else 0
        check(r["presses"] == 50 and len(r["bounces"]) >= seen and "PASS: " in text,
              f"bounce of {gap} ms on {' and '.join(where)}: seen {len(r['bounces'])} times, "
              f"{r['clicks']} clicks, {r['presses']} presses")
plan, stop = presses(50)
del plan[20]                             # a press edge the knob missed
r, text = judge(recorded(plan, stop))
check(0 < len(r["bounces"]) <= 3, f"one missed edge is not taken for bounce on every press: {len(r['bounces'])}")
r, text = judge(recorded(*presses(47)))
check("FAIL: you pressed 50 times, the bar's knob code found 47" in text, "a different count fails and says so")
lines = recorded(*presses(5))
r, text = judge(lines[:4] + lines[6:], 5)
check("NO RESULT" in text, "lost lines give no result")
r, text = judge(recorded([], 3000, gone=True), 0)
check("NO RESULT" in text, "no knob gives no result")


class Live:
    """The USB link while record() runs."""

    def __init__(self, lines, answers):
        self.got, self.answers = lines, answers

    def lines(self):
        got, self.got = self.got[:9], self.got[9:]
        return got

    def nap(self):
        pass

    def ask(self, text):
        return self.answers.pop(0)


lines = recorded(*presses(5))
log, raw = Log(), io.StringIO()
made = knob_log.record(Live(lines + ["cut 3"], ["", "5"]), log, raw)
check(made == 5, "the count you type is used")
try:
    knob_log.record(Live(recorded([], 2000, gone=True), []), Log(), io.StringIO())
    check(False, "no knob: it stops")
except BenchError as e:
    check("does not answer" in str(e), "no knob: it stops and says so")
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out:
    path = os.path.join(d, "raw.txt")
    with open(path, "w") as f:
        f.write("\n".join(recorded(*presses(50, ("press",)))))
    sys.argv = ["knob_log.py", "--again", path]
    code = knob_log.main()
check(code == 0 and "PASS: the switch bounces" in out.getvalue(), "an old log can be judged anew")
done("test_knob_log")
