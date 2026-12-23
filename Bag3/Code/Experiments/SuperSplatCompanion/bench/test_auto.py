"""Bag3 experiment: super splat companion bench. Off-device test of the unattended run."""
import builtins
import os
import tempfile
import time
import types
import unittest
from unittest import mock

import auto_run as ar
import scoring
import splat_bench as sb
import test_stick
from benchlib import BenchError
from fake_boards import FakeSplat, FakeStick
from test_bench import FakeSense, connect


class Sense(FakeSense):
    """seen=False: the sensor is not lying on the Splat."""

    def __init__(self, splat, seen=True):
        super().__init__(splat)
        self.board = types.SimpleNamespace(dead=None, ask=lambda *a: None)
        self.seen, self.streams = seen, []

    def stream(self, what):
        self.streams.append(what)

    def colour(self, t0, t1):
        rows = super().colour(t0, t1)
        return rows if self.seen else [r[:2] + (20 + i % 3,) * 3 for i, r in enumerate(rows)]

    def close(self):
        pass


class Rig(ar.Rig):
    def __init__(self, deaf_ms=60, seen=True):
        super().__init__("fake", "fake", tempfile.mkdtemp())
        self.splat, self.seen, self.opened = FakeSplat(deaf_ms), seen, 0

    def open(self):
        self.opened += 1
        self.sensor = True
        self.sense = Sense(self.splat, self.seen)
        self.c6 = connect(self.splat)


class Auto(unittest.TestCase):
    def setUp(self):
        scoring.GAP_SLACK_MS = 15       # a busy laptop is not a C6
        self.addCleanup(setattr, builtins, "input", builtins.input)
        self.addCleanup(setattr, sb, "VOLUME", sb.VOLUME)

        def asked(*a):
            raise AssertionError("the unattended run asked a question")
        builtins.input = asked

    def rig(self, *a, **k):
        rig = Rig(*a, **k)
        self.addCleanup(rig.close)
        return rig

    def safe(self, rig):
        self.assertTrue(rig.splat.sent)
        bad = [d for _, d in rig.splat.sent if d[:2] in (b"\x02\x00", b"\x04\x00")]
        self.assertEqual(bad, [])
        with open(os.path.join(rig.out, "summary.md"), encoding="utf-8") as f:
            return f.read()

    def pair(self, name):
        rig = self.rig()
        got = ar.run_all(rig, [(name, lambda r: ar.pair_part(r, name, 12, 2, 3))], 60)
        self.assertEqual([(r[1], r[2]) for r in got], [("ok", 1)], got)
        text = self.safe(rig)
        self.assertIn("1 of 1 parts good", text)
        rows = [x for x in text.splitlines() if x.startswith("| no | ")]
        self.assertEqual(len(rows), 3 if name.endswith("15ms") else 7)
        self.assertIn("100.0 %", rows[0])       # 20 ms, under the fake's 60 ms limit
        return rig

    def test_colours(self):
        self.pair("colours")

    def test_notes(self):
        self.pair("notes")

    def test_fast_interval(self):
        self.assertEqual(self.pair("colours_15ms").splat.interval, (15000, 15000))

    def test_preflight_then_look_and_presses(self):
        rig = self.rig(0)
        todo = ar.CHECKS + [("look", ar.look_part), ("presses", lambda r: ar.presses_part(r, 2))]
        got = ar.run_all(rig, todo, 120)
        self.assertEqual([r[1] for r in got], ["ok"] * 4, got)
        self.assertEqual(rig.opened, 1)
        cats = [d for _, d in rig.splat.sent if d[:2] == b"\x00\x20"]
        self.assertTrue(cats)
        self.assertEqual({d[3] for d in cats}, {0}, "an animal sound was not silent")
        self.safe(rig)

    def test_sensor_not_on_splat(self):
        rig = self.rig(0, seen=False)
        got = ar.run_all(rig, ar.CHECKS, 60)
        self.assertEqual([r[1] for r in got], ["FAILED", "ok"], got)
        self.assertIn("does not see", got[0][3])

    def test_deaf_splat_stops_early(self):
        rig = self.rig(520)
        got = ar.run_all(rig, [("colours", lambda r: ar.pair_part(r, "colours", 12, 3, 3))], 60)
        self.assertEqual((got[0][1], got[0][2]), ("FAILED", 2))
        self.assertIn("controls", got[0][3])

    def test_dropped_link_reconnects(self):
        rig = self.rig(0)
        rig.ready()
        rig.splat.up = False
        rig.splat.irq(8, (0, 0, bytes(6)))
        rig.ready()
        self.assertEqual(rig.opened, 1)     # the boards were fine: no restart
        rig.usable()
        rig.c6.board.dead = "unplugged"
        rig.ready()
        self.assertEqual(rig.opened, 2)

    def test_splat_kept_awake(self):
        rig = self.rig(0)
        rig.ready()
        dev = rig.c6.board.ser.env
        dev["IDLE_MS"], dev["HOST_QUIET_MS"] = 100, 600

        def beats(seconds):
            n = len(rig.splat.sent)
            time.sleep(seconds)
            return [d for _, d in rig.splat.sent[n:]]
        self.assertGreater(len(beats(0.5)), 2)      # idle, laptop connected
        beats(0.5)
        self.assertGreater(len(beats(0.5)), 2)      # laptop silent for too long
        self.assertTrue(rig.splat.up)
        c6 = rig.c6
        c6.write(sb.READ_SWITCHES)                  # the laptop is back
        rig.close()                                 # the program ends
        got = beats(0.6)
        self.assertGreater(len(got), 2)
        self.assertLessEqual(set(got), {b"\x05\x00", b"\x01\x00", b"\x03\x00"})
        rig.splat.up = False                        # the link drops with nobody there
        rig.splat.irq(8, (0, 0, bytes(6)))
        time.sleep(0.6)
        self.assertTrue(rig.splat.up)

    def test_two_splats_without_sensor(self):
        rig = self.rig(0)
        rig.open()
        rig.sensor = False
        rig.c6.scan = lambda: [{"i": 0, "rssi": -40}, {"i": 1, "rssi": -50}]
        with self.assertRaises(BenchError):
            rig.connect()

    def test_grove_power(self):
        for on in (True, False):
            stick = FakeStick()
            sense = test_stick.connect(stick)
            sense.start = lambda: sense.info
            rig = ar.Rig("fake", "fake", tempfile.mkdtemp(), grove_5v=on)
            with mock.patch.object(ar.benchlib, "StickSense", lambda *a: sense), \
                    mock.patch.object(sb, "C6"):
                rig.open()
            self.assertEqual((stick.grove, rig.sensor), (on, on))
            sense.close()
            self.assertFalse(stick.grove)       # put back as it was found

    def test_out_of_time(self):
        got = ar.run_all(self.rig(), [("look", ar.look_part)], 0)
        self.assertEqual(got[0][1], "not run")


if __name__ == "__main__":
    unittest.main()
