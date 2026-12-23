"""Bag3 experiment: super splat companion bench. Scoring tests on made-up data. Run: python3 test_scoring.py"""
import unittest

import numpy as np

import scoring as sc

RNG = np.random.default_rng(1)
RATE = 16000


def light(rgb, n=30, noise=3):
    return [(i / 200, 0) + tuple(np.array(rgb) + 10 + RNG.normal(0, noise, 3)) for i in range(n)]


REFS = {"red": (900, 90, 80), "green": (100, 700, 200), "blue": (60, 200, 800)}


def tone(hz, seconds=0.24, amp=3000, noise=40):
    t = np.arange(int(seconds * RATE)) / RATE
    wave = sum(amp / k * np.sin(2 * np.pi * hz * k * t + k) for k in (1, 2, 3)) if hz else 0
    return (wave + RNG.normal(0, noise, len(t))).astype(np.int16)


class Colours(unittest.TestCase):
    def setUp(self):
        self.s = sc.ColourScorer({n: light(v) for n, v in REFS.items()}, light((0, 0, 0)))

    def test_names(self):
        for n, v in REFS.items():
            self.assertEqual(self.s.name(light(v)), n)
        self.assertEqual(self.s.name(light((0, 0, 0))), "off")
        self.assertIsNone(self.s.name(light((500, 400, 140))))      # a red-green mix
        self.assertIsNone(self.s.name([]))

    def test_glimpse(self):
        mix = light(REFS["red"], 2) + light(REFS["blue"], 30)
        self.assertTrue(self.s.glimpsed(mix, "red"))
        self.assertFalse(self.s.glimpsed(mix, "green"))

    def test_bad_calibration(self):
        with self.assertRaises(sc.CalibrationError):
            sc.ColourScorer({n: light((5, 5, 5)) for n in REFS}, light((0, 0, 0)))
        with self.assertRaises(sc.CalibrationError):
            sc.ColourScorer({n: light((900, 90, 80)) for n in REFS}, light((0, 0, 0)))
        with self.assertRaises(sc.CalibrationError):
            sc.ColourScorer({n: [] for n in REFS}, light((0, 0, 0)))


class Notes(unittest.TestCase):
    def setUp(self):
        self.s = sc.NoteScorer({"c": [tone(262)] * 2, "g": [tone(392)] * 2}, [tone(0)], RATE)

    def test_names(self):
        self.assertEqual(self.s.heard(tone(262), RATE), {"c"})
        self.assertEqual(self.s.heard(tone(392, amp=1500), RATE), {"g"})
        self.assertEqual(self.s.heard(tone(262) + tone(392), RATE), {"c", "g"})
        self.assertEqual(self.s.heard(tone(0), RATE), set())
        self.assertIsNone(self.s.heard(tone(1130), RATE))           # another sound
        self.assertIsNone(self.s.heard(tone(262)[:100], RATE))      # audio cut short

    def test_bad_calibration(self):
        with self.assertRaises(sc.CalibrationError):
            sc.NoteScorer({"c": [tone(262)], "g": [tone(262)]}, [tone(0)], RATE)
        with self.assertRaises(sc.CalibrationError):
            sc.NoteScorer({"c": [tone(262)], "g": [tone(0)]}, [tone(0)], RATE)


class Outcomes(unittest.TestCase):
    def test_outcome(self):
        o = sc.outcome
        self.assertEqual(o("c", "g", set(), {"g"}, False), sc.OK)
        self.assertEqual(o("c", "g", set(), {"c", "g"}, False), sc.OK)
        self.assertEqual(o("c", "g", set(), {"c"}, False), sc.MISSED)
        self.assertEqual(o("c", "g", set(), set(), False), sc.MISSED_BOTH)
        self.assertEqual(o("c", "g", set(), {"x"}, False), sc.UNCLEAR)
        self.assertEqual(o("c", "g", set(), None, False), sc.UNCLEAR)
        self.assertEqual(o("c", "g", {"c"}, {"g"}, False), sc.DIRTY)
        self.assertEqual(o("c", "g", set(), {"g"}, True), sc.REFUSED)
        self.assertEqual(o("c", "g", set(), {"g"}, False, 4), sc.OFF_GAP)

    def test_upper_bound(self):
        self.assertAlmostEqual(sc.upper_bound(0, 300), 1 - 0.05 ** (1 / 300), places=6)
        self.assertGreater(sc.upper_bound(3, 300), sc.upper_bound(0, 300))
        self.assertEqual(sc.upper_bound(5, 5), 1.0)

    def make(self, bad=(), controls=sc.OK, gaps=(20, 50, 100)):
        planned = {("start", 500, 0): 5, ("end", 500, 0): 5}
        planned.update({("main", g, 0): 10 for g in gaps})
        trials = []
        for (phase, gap, resp), n in planned.items():
            for i in range(n):
                out = controls if phase != "main" else dict(bad).get((gap, i), sc.OK)
                trials.append({"phase": phase, "gap_ms": gap, "resp": resp, "outcome": out,
                               "real_gap_ms": gap + 0.2})
        return trials, planned

    def test_shortest_clean_gap(self):
        s = sc.summarise(*self.make([((20, 3), sc.MISSED)]))
        self.assertEqual(s["void"], [])
        self.assertEqual(s["best"][0], {"shortest_clean": 50, "clean_from": 50})
        self.assertEqual(s["rows"][0]["misses"], 1)
        self.assertIn("**50 ms**", sc.report("colour", s))

    def test_longer_gap_misses(self):
        s = sc.summarise(*self.make([((50, 3), sc.MISSED_BOTH)]))
        self.assertEqual(s["best"][0], {"shortest_clean": 20, "clean_from": 100})
        self.assertIn("Caution", sc.report("colour", s))

    def test_unclear_or_refused_is_not_clean(self):
        for o in (sc.UNCLEAR, sc.REFUSED):
            s = sc.summarise(*self.make([((20, 3), o)]))
            self.assertEqual(s["best"][0]["shortest_clean"], 50)
            self.assertEqual(s["rows"][0]["misses"], 0)

    def test_left_out_pairs(self):
        """Up to 10 % may be left out; more, and the gap cannot be called clean."""
        for o in (sc.DIRTY, sc.OFF_GAP):
            s = sc.summarise(*self.make([((20, 3), o)]))
            self.assertEqual((s["best"][0]["shortest_clean"], s["rows"][0]["scored"]), (20, 9))
            s = sc.summarise(*self.make([((20, 3), o), ((20, 4), o)]))
            self.assertEqual(s["best"][0]["shortest_clean"], 50)

    def test_void(self):
        for o in (sc.MISSED, sc.UNCLEAR, sc.REFUSED, sc.DIRTY, sc.OFF_GAP):
            s = sc.summarise(*self.make(controls=o))
            self.assertEqual(len(s["void"]), 2)
            self.assertIn("VOID", sc.report("colour", s))
            self.assertNotIn("shortest gap", sc.report("colour", s))

    def test_stopped_early_is_void(self):
        trials, planned = self.make()
        s = sc.summarise([t for t in trials if t["phase"] != "end" and t["gap_ms"] != 100], planned)
        self.assertEqual(len(s["void"]), 1)
        self.assertFalse(s["rows"][-1]["clean"])


if __name__ == "__main__":
    unittest.main()
