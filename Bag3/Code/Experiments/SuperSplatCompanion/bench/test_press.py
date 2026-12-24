"""Bag3 experiment: super splat companion bench. Off-device test of press_test.py: the real
ab_tester.py and both real drivers from git, with fake Splats that somebody presses."""
import os
import queue
import tempfile
import threading
import time
import types
import unittest

import press_test
import test_ab
from fake_boards import FakeStick, Loopback
from press_test import analyse, changes, match, settle

X = {"left": 0, "right": 1, "splats": 2, "drops": 0, "log_lost": 0, "end": "quiet", "longest_loop_ms": 1}


class Pressed(test_ab.FakeSplats):
    """Splats that send 03 when pressed and answer readSwitches with the state it had then."""

    def __init__(self, n):
        super().__init__(n)
        self.down, self.lit = {}, threading.Event()

    def take(self, c, d):
        if d == b"\x05\x00":
            self.sent.append((time.perf_counter(), c, d))
            state = b"\x05\x00\x0f" if self.down.get(c) else b"\x05\x00\x00"
            t = threading.Timer(0.02, lambda: c in self.up and self.irq(18, (c, 15, state)))
            t.daemon = True
            t.start()
            return
        super().take(c, d)
        if d[:2] == b"\x01\x50" and tuple(d[4:7]) == (255, 230, 0):
            self.lit.set()

    def press(self, c, seconds, announce=True):
        for down in (1, 0):
            self.down[c] = down
            if announce:
                self.irq(18, (c, 15, b"\x03\x00\x06" if down else b"\x03\x00\x00"))
            if down:
                time.sleep(seconds)


class FakeBeat:
    """Beeps on the laptop's clock, 300 ms apart, and a person who follows them."""

    def __init__(self, splats, person):
        self.s, self.person, self.times = splats, person, []

    def start(self, presses, beat_ms, click):
        def go():
            time.sleep(1.5)
            for i in range(presses):
                self.times.append(time.perf_counter())
                time.sleep(0.05)
                self.person(self.s, i)
                time.sleep(max(0, self.times[-1] + beat_ms / 1000 - time.perf_counter()))
        self.times = []
        threading.Thread(target=go, daemon=True).start()

    def finish(self, presses):
        return None if len(self.times) == presses else "short"


class Real(test_ab.AB):
    # The tests of test_ab itself are not repeated here.
    test_finds_the_known_losses_silently = test_new_driver_and_colours = test_refused_command = None
    test_whole_run_with_a_drop = test_verdict = None

    def setUp(self):
        for k, v in (("QUIET_S", 1), ("HOLD_S", 2)):
            self.addCleanup(setattr, press_test, k, getattr(press_test, k))
            setattr(press_test, k, v)

    def go(self, person, commands, n=2, drop=False):
        s = Pressed(n)
        lines = queue.Queue()
        for c in commands + [None]:
            lines.put(c)
        sets, problems = press_test.session(lambda w: self.start(s, w), n, lines, FakeBeat(s, person), 90, lambda *a: None)
        for _, _, d in s.sent:
            self.assertNotIn(d[:2], (b"\x02\x00", b"\x04\x00"))
        self.assertEqual(s.up, set())       # every Splat is let go
        press_test.report(sets, {"new": "x"}, problems)
        return s, sets, problems

    def test_every_stage(self):
        press_test.QUIET_S = 3

        def person(s, i):
            if i == 3:
                return                              # beat 4: no message at all
            if i == 4:
                s.press(1, 0.2)                     # beat 5: the wrong side
            elif i == 7:
                s.press(1, 0.45, announce=False)    # beat 8: only answers
            else:
                s.press(i % 2, 0.2)
        s, sets, problems = self.go(person, ["a new 10 700"], 3)
        self.assertEqual(problems, [])
        self.assertEqual([r[3] for r in sets[0]["rows"]],
                         ["all seen"] * 3 + ["no raw message", "wrong side pressed"] + ["all seen"] * 2 +
                         ["only a 05 answer"] + ["all seen"] * 2)
        self.assertEqual((sets[0]["extra"], sets[0]["found"]["lost"]), ([], []))
        notes = {(c, d) for _, c, d in s.sent if d[:2] == b"\x00\x40"}
        self.assertEqual({c for c, _ in notes}, {0, 1})
        self.assertEqual(len({d for _, d in notes}), 2)     # a different note on each side
        self.assertIn(b"\x01\x10\x5a", [d for _, _, d in s.sent])

    def test_driver_loss_and_change_of_driver(self):
        def quick(s, i):
            s.press(i % 2, 0.09)
        _, sets, problems = self.go(quick, ["a new 6 180 noclick", "b old 12 180 noclick"])
        self.assertEqual(problems, [])
        self.assertEqual({r[3] for r in sets[0]["rows"]}, {"all seen"})
        self.assertIn("driver", {r[3] for r in sets[1]["rows"]})

    def test_hold(self):
        def start(w):
            c6 = self.start(s, w)
            return c6
        s, lines = Pressed(2), queue.Queue()
        lines.put("hold new")
        lines.put(None)

        def holder():
            while not any(d == b"\x01\x10\x5a" for _, _, d in s.sent):       # the set has begun
                time.sleep(0.05)
            time.sleep(1)
            s.press(0, 1.5)
        threading.Thread(target=holder, daemon=True).start()
        sets, problems = press_test.session(start, 2, lines, None, 90, lambda *a: None)
        self.assertEqual((problems, sets[0]["found"]["raw"], sets[0]["found"]["lost"]), ([], 1, []))
        self.assertIn("Pressed for:** 1.5 s", press_test.report(sets, {}, []))
        offs = [t for t, _, d in s.sent if d[:2] == b"\x01\x40"]
        ons = [t for t, _, d in s.sent if d[:2] == b"\x00\x40"]
        self.assertAlmostEqual(offs[0] - ons[0], 1.5, delta=0.3)

    def test_dropped_link(self):
        def person(s, i):
            s.press(i % 2, 0.1)
            if i == 2:
                s.up.discard(1)
                s.irq(8, (1, 0, bytes([1, 2, 3, 4, 5, 1])))
        _, sets, problems = self.go(person, ["a new 4 400"])
        self.assertIn("link dropped", problems[0])
        self.assertEqual(sets[0]["c6"]["drops"], 1)


class Beeps(unittest.TestCase):
    def test_beeps(self):
        """The real stick_beat.py on a fake Stick: 4 clicks, left and right with clicks to let go, 3 long tones."""
        heard = []
        stick = FakeStick()
        stick.modules["M5"].Speaker = types.SimpleNamespace(
            begin=lambda: None, end=lambda: None, setVolume=lambda v: None,
            tone=lambda f, ms: heard.append((time.perf_counter(), f)))
        out = []
        with open(os.path.join(press_test.sb.HERE, "stick_beat.py")) as f, \
                tempfile.NamedTemporaryFile("w", suffix=".py") as g:
            g.write("BEAT_MS, PRESSES, VOLUME, CLICK = 400, 4, 9, 1\n" + f.read())
            g.flush()
            Loopback(g.name, stick.modules, types.SimpleNamespace(feed=lambda t, x: out.append(x))).thread.join(10)
        self.assertEqual([f for _, f in heard], [1500] * 4 + [1400, 2500, 600, 600, 2500] * 2 + [400] * 3)
        self.assertAlmostEqual(heard[-6][0] - heard[4][0], 1.2, delta=0.03)
        self.assertEqual(out, ["BEAT 0", "BEAT 1", "BEAT 2", "BEAT 3", "BEAT DONE"])


class Sums(unittest.TestCase):
    def test_extra_does_not_hide_a_lost_one(self):
        raw = [(t + d, 0, 3, 1 - (d > 0)) for t in (1000, 5000, 9000) for d in (0, 200)]
        a = analyse(X, raw, [(1010, 0), (4900, 0), (9010, 0)])
        self.assertEqual((a["lost"], a["extra"]), ([(5000, "left", True)], [(4900, "left")]))

    def test_match_takes_the_nearest(self):
        self.assertEqual(match([0, 500], [600]), [(1, 0)])
        self.assertEqual(match([0, 500, 900], [510, 1200]), [(1, 0), (2, 1)])
        self.assertEqual(match([], [5]), [])

    def test_bounce(self):
        raw = [(1000, 0, 3, 1), (1030, 0, 3, 0), (1050, 0, 3, 1), (1300, 0, 3, 0)]
        self.assertEqual(settle(changes(raw, 0)), [(1000, True)])
        a = analyse(X, raw, [(1005, 0)])
        self.assertEqual((a["raw"], a["lost"], [b[2] for b in a["bounces"]]), (1, [], [30, 20]))

    def test_short_press_counts(self):
        raw = [(1000, 0, 3, 1), (1040, 0, 3, 0), (2000, 0, 3, 1), (2200, 0, 3, 0)]
        self.assertEqual([t for t, _ in settle(changes(raw, 0))], [1000, 2000])

    def test_both_message_types_are_one_press(self):
        raw = [(990, 0, 5, 1), (1000, 0, 3, 1), (990, 0, 6, 1), (1200, 0, 3, 0), (1250, 0, 5, 0), (1250, 0, 6, 0)]
        self.assertEqual(settle(changes(raw, 0)), [(990, True)])

    def test_late_answer_is_not_a_press(self):
        raw = [(1000, 0, 3, 1), (1200, 0, 3, 0), (1220, 0, 5, 1), (1600, 0, 5, 0), (5000, 0, 5, 1), (5150, 0, 5, 0)]
        a = analyse(X, raw, [(1010, 0)])
        self.assertEqual((a["raw"], a["lost"], a["extra"], a["one_answer"]), (1, [], [], 1))

    def test_repeat_and_void(self):
        raw = [(t + d, u, 3, 1 - (d > 0)) for t, u in ((0, 0), (900, 1), (1800, 1), (2700, 0)) for d in (0, 200)]
        a = analyse(X, sorted(raw), [(0, 0), (900, 1), (1800, 1), (2700, 0)])
        self.assertEqual((a["repeats"], a["raw"]), ([(1800, "right", 900)], 4))
        self.assertIsNone(press_test.void(X))
        for bad in ({"drops": 1}, {"log_lost": 1}, {"end": "nobody pressed"}):
            self.assertTrue(press_test.void(dict(X, **bad)))


if __name__ == "__main__":
    unittest.main()
