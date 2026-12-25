"""Bag3 experiment: super splat companion bench. Off-device test of Tool 1. Run: python3 test_stick.py"""
import contextlib
import io
import os
import tempfile
import time
import unittest

import benchlib
import stick_check
from fake_boards import PERIOD, FakeStick, Loopback


def connect(fake):
    s = benchlib.StickSense("fake")
    s.board.ser = Loopback(os.path.join(benchlib.HERE, "stick_sense.py"), fake.modules, s.board)
    s.info = benchlib.json.loads(s.board.ask("hello", "I ")[2:])
    s.board.clock.period = s.info["period"]
    s.board.sync()
    return s


class StickTest(unittest.TestCase):
    def test_clock_survives_wrap(self):
        c = benchlib.Clock(PERIOD)
        c.update([(10.0, 10.002, PERIOD - 1000), (11.0, 11.5, 5)])
        self.assertAlmostEqual(c.host(4000, 10.01), 10.006, places=6)

    def test_full_check(self):
        for sda in (9, 10):
            fake = FakeStick(sda=sda)
            s = connect(fake)
            s.grove(1)
            f = s.find()
            self.assertTrue(f["found"])
            self.assertEqual(f["sda"], sda)
            self.assertEqual(fake.pca, 1)                       # LED off on old boards
            self.assertEqual(fake.regs[0x00] & 0x10, 0)         # LED off on new boards
            out = tempfile.mkdtemp()
            report = {}
            stick_check.yes = lambda q: True
            alone = stick_check.check_colour(s, out, report)
            self.assertGreater(alone[0], 100)
            self.assertTrue(stick_check.check_mic(s, out, report), report)
            stick_check.check_both(s, alone, report)
            self.assertTrue(report["both"]["ok"], report)
            s.close()
            self.assertFalse(fake.grove)                        # put back as found

    def test_slow_sensor_fails_both(self):
        fake = FakeStick(slow_ms=60)
        s = connect(fake)
        s.grove(1)
        s.find()
        report = {}
        stick_check.check_both(s, (138, 9), report)
        self.assertFalse(report["both"]["ok"])
        s.close()

    def test_no_sensor_and_no_mic(self):
        s = connect(FakeStick(sda=99, mic=False))
        s.grove(1)
        self.assertFalse(s.find()["found"])
        report = {}
        self.assertFalse(stick_check.check_mic(s, tempfile.mkdtemp(), report))
        s.close()

    def test_park_and_restore(self):
        d = tempfile.mkdtemp()

        def run(code):
            out = io.StringIO()
            here = os.getcwd()
            try:
                with contextlib.redirect_stdout(out):
                    exec(code.replace("/flash", d), {})
            finally:
                os.chdir(here)
            return out.getvalue().strip()

        def main():
            with open(os.path.join(d, "main.py")) as f:
                return f.read()
        self.assertIn("nothing to park", run(stick_check.PARK))
        with open(os.path.join(d, "main.py"), "w") as f:
            f.write("box")
        self.assertEqual(run(stick_check.PARK), "PARK parked")
        self.assertEqual(main().count("\n"), 1)
        self.assertTrue(main().startswith("#"))
        self.assertEqual(run(stick_check.PARK), "PARK already parked")
        self.assertEqual(run(stick_check.RESTORE), "PARK restored")
        self.assertEqual((main(), os.listdir(d)), ("box", ["main.py"]))
        self.assertIn("nothing changed", run(stick_check.RESTORE))
        self.assertEqual(main(), "box")

    def test_verdicts(self):
        flat = stick_check.audio_stats([0] * 16000, 16000, 1)
        self.assertFalse(stick_check.mic_verdict(flat)[0])
        self.assertEqual(stick_check.rate_stats([], 0, 1), (0.0, 1000))


if __name__ == "__main__":
    unittest.main()
