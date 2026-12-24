"""Bag3 experiment: super splat companion bench. Off-device test of press_test.py: the real
ab_tester.py and both real drivers from git, with fake Splats that somebody presses."""
import os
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


class Real(test_ab.AB):
    # The tests of test_ab itself are not repeated here.
    test_finds_the_known_losses_silently = test_new_driver_and_colours = test_refused_command = None
    test_whole_run_with_a_drop = test_verdict = None

    def setUp(self):
        self.addCleanup(setattr, press_test, "QUIET_S", press_test.QUIET_S)
        press_test.QUIET_S = 1

    def one(self, which, person, n=2):
        s = Pressed(n)
        c6 = self.start(s, which)
        self.addCleanup(c6.close)

        def go():
            s.lit.wait(20)
            time.sleep(0.3)
            person(s)
        threading.Thread(target=go, daemon=True).start()
        x, raw, game = press_test.one_set(c6, which, n)
        self.silent(s)
        return x, analyse(x, raw, game)

    @staticmethod
    def walk(s):
        for i in range(8):
            s.press(i % 2, 0.2)
            time.sleep(0.25)

    def test_new_driver_sees_every_press(self):
        x, a = self.one("new", self.walk, 3)
        self.assertEqual((a["left"], a["right"], a["other"]), (4, 4, 0))
        self.assertEqual((a["lost"], a["extra"], a["repeats"], a["only_05"]), ([], [], [], 0))
        self.assertEqual((a["first"], a["last"], x["end"]), ("left", "right", "quiet"))
        self.assertEqual((x["notes"], x["drops"], x["log_lost"]), (8, 0, 0))

    def test_old_driver_misses_quick_presses(self):
        def quick(s):
            for i in range(12):
                s.press(i % 2, 0.09)
                time.sleep(0.09)
        _, a = self.one("old", quick)
        self.assertEqual(a["raw"], 12)
        self.assertGreater(len(a["lost"]), 1)

    def test_press_only_in_an_answer(self):
        def quiet_press(s):
            s.press(0, 0.3)
            time.sleep(0.3)
            s.press(1, 0.6, announce=False)
        _, a = self.one("old", quiet_press)
        self.assertEqual((a["raw"], a["only_05"]), (2, 1))
        self.assertEqual([l[1:] for l in a["lost"]], [("right", False)])    # the old driver ignores answers

    def test_dropped_link_is_done_again(self):
        people = []

        def start(which):
            s = Pressed(2)
            first = not people
            people.append(s)
            c6 = self.start(s, which)

            def go():
                s.lit.wait(20)
                s.press(0, 0.2)
                if first:
                    s.up.discard(1)
                    s.irq(8, (1, 0, bytes([1, 2, 3, 4, 5, 1])))
            threading.Thread(target=go, daemon=True).start()
            return c6
        sets, missing, everything = press_test.run(start, 2, order=("new",))
        self.assertEqual((len(people), len(sets), missing, len(everything)), (2, 1, [], 2))
        self.assertIn("| 1 | new driver", press_test.report(sets, {"new": "x"}, missing))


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
            g.write("BEAT_MS, PRESSES, VOLUME = 60, 4, 9\n" + f.read())
            g.flush()
            Loopback(g.name, stick.modules, types.SimpleNamespace(feed=lambda t, x: out.append(x))).thread.join(10)
        self.assertEqual([f for _, f in heard], [1500] * 4 + [1400, 2500, 700, 2500] * 2 + [400] * 3)
        self.assertAlmostEqual(heard[-5][0] - heard[4][0], 0.18, delta=0.03)
        self.assertEqual(out, ["BEAT DONE"])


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
