"""Bag3 experiment: super splat companion bench. Off-device test of Tool 2, end to end.

The real c6_tester.py and the shipped Splat driver run against a fake Splat that
ignores commands sent too close together. Run: python3 test_bench.py
"""
import os
import random
import threading
import time
import unittest

import numpy as np

import benchlib
import scoring
import splat_bench as sb
from fake_boards import FakeSplat, Loopback

RNG = np.random.default_rng(2)


class FakeSense(benchlib.Sense):
    """Reads the fake Splat's lights and notes, with noise."""

    def __init__(self, splat):
        super().__init__()
        self.splat = splat

    def wait_past(self, kind, t, timeout=3):
        time.sleep(max(0, t - time.perf_counter()))

    def colour(self, t0, t1):
        rows = []
        for t in np.arange(t0, t1, 0.007):
            rgb = [c for when, c in self.splat.lights if when <= t][-1]
            rows.append((t, 0) + tuple(20 + 3 * v + RNG.normal(0, 3) for v in rgb))
        return rows

    def audio(self, t0, t1):
        t = np.arange(t0, t1, 1 / 16000)
        out = RNG.normal(0, 40, len(t))
        for note, on, off in self.splat.notes:
            hz = 262 * 2 ** ((note[0] - 1) / 12)
            live = (t >= on) & (t < (off or 1e12))
            out += live * sum(3000 / k * np.sin(2 * np.pi * hz * k * t) for k in (1, 2, 3))
        return out.astype(np.int16), 16000

    def sync(self):
        pass


def connect(splat):
    c6 = sb.C6("fake")
    names = ("ble_splat", "splat_link", "splat_api")
    link = Loopback(os.path.join(sb.HERE, "c6_tester.py"), splat.modules, c6.board,
                    {n: os.path.join(sb.DRIVER, n + ".py") for n in names})
    link.thread.join(5)     # the program has loaded; it starts below
    c6.board.ser = link
    threading.Thread(target=lambda: link.env["Tester"]().run(), daemon=True).start()
    c6.board.ask("hello", "I ")
    c6.board.sync()
    return c6


class Bench(unittest.TestCase):
    def setUp(self):
        sb.yes = lambda q: True
        scoring.GAP_SLACK_MS = 15       # a busy laptop is not a C6

    def ready(self, deaf_ms):
        splat = FakeSplat(deaf_ms)
        c6 = connect(splat)
        sb.choose_splat(c6)
        self.addCleanup(c6.close)
        return splat, c6

    def pairs(self, kind, deaf_ms, resps=(0,)):
        splat, c6 = self.ready(deaf_ms)
        rng = random.Random(3)
        run = sb.PairRun(kind, c6, FakeSense(splat), rng=rng)
        run.calibrate()
        plan = sb.plan_run([20, 100], list(resps), 3, 2, rng)
        rows = []
        run.run(plan, lambda t: rows.extend(sb.csv_rows(run, t, 0)))
        self.assertEqual(len(rows), 2 * len(plan))
        self.assertTrue(all(len(r) == len(sb.CSV_HEAD) for r in rows))
        for t in run.trials:
            self.assertLess(abs(t["real_gap_ms"] - t["gap_ms"]), 15)
            self.assertEqual(t["acks"][1][0] is not None, bool(t["resp"]))
        s = run.summary(plan)
        self.never_muted(splat)
        self.assertTrue(all(n[2] for n in splat.notes), "a note was left on")
        return s

    def never_muted(self, splat):
        self.assertTrue(splat.sent)
        self.assertFalse([d for _, d in splat.sent if d[:2] in (b"\x02\x00", b"\x04\x00")])

    def check(self, s):
        self.assertEqual(s["void"], [])
        for r in s["rows"]:
            self.assertEqual(r["misses"], 3 if r["gap_ms"] == 20 else 0, r)
        for b in s["best"].values():
            self.assertEqual(b["shortest_clean"], 100)

    def test_colours_skipped_under_60_ms(self):
        self.check(self.pairs("colours", 60))

    def test_colours_with_response(self):
        self.check(self.pairs("colours", 60, (1,)))

    def test_notes_skipped_under_60_ms(self):
        self.check(self.pairs("notes", 60))

    def test_notes_with_response(self):
        self.check(self.pairs("notes", 60, (1,)))

    def test_deaf_splat_voids_run(self):
        s = self.pairs("colours", 520)      # so slow that the 500 ms controls fail
        self.assertEqual(len(s["void"]), 2)

    def test_presses(self):
        splat, c6 = self.ready(0)
        none = c6.fake("none", 60, 300, 8, 60)
        self.assertEqual((none["sent"], none["seen"], none["link_up"]), (8, 8, True))
        piano = c6.fake("piano", 60, 100, 15, 60)
        self.assertLess(piano["seen"], piano["sent"])        # the known driver loss
        self.assertEqual(c6.write(sb.READ_SWITCHES)[1], 0)  # the tester has the link back
        time.sleep(0.05)
        self.assertTrue(c6.replies)
        self.never_muted(splat)

    def test_refusals_and_look(self):
        splat, c6 = self.ready(0)
        for bad in ("0200", "0400", "0220", "0600", "0150ff", "001001"):
            with self.assertRaises(benchlib.BenchError):
                c6.write(bad)
        c6._ask("unlock", "U ", 5)
        for _, data, _ in sb.EXTRAS:
            c6.write(data)
        for bad in ("0200", "0400", "0220"):
            with self.assertRaises(benchlib.BenchError):
                c6.write(bad)
        print("\n".join(c6.look()))
        text = sb.watch(c6, "readSwitches", sb.READ_SWITCHES, 0.1)
        self.assertIn("050000", text)
        self.never_muted(splat)

    def test_extras_need_the_flag(self):
        class A:
            user_confirmed = False
        with self.assertRaises(benchlib.BenchError):
            sb.extras(A)

    def test_plan(self):
        plan = sb.plan_run(sb.GAPS, [0, 1], 300, 10, random.Random(1))
        self.assertEqual(len(plan), 14 * 300 + 40)
        self.assertEqual({p[1] for p in plan[:20] + plan[-20:]}, {500})
        self.assertNotEqual(plan[20:40], sorted(plan[20:40]))


if __name__ == "__main__":
    unittest.main()
