"""Bag3 experiment: super splat companion bench. Off-device test of ab_test.py: the real ab_tester.py
and real driver copies from git, against several fake Splats."""
import os
import shutil
import tempfile
import threading
import time
import types
import unittest

import numpy as np

import ab_test
import benchlib
import splat_bench as sb
from fake_boards import FakeSplat, Loopback

HEARD = (b"\x00\x40", b"\x01\x40", b"\x00\x20", b"\x01\x10", b"\x02\x00", b"\x04\x00")


class FakeSplats:
    """n Splats on one radio. Each answers readSwitches 130 ms later, always "up"."""

    def __init__(self, n):
        self.sent = []          # (time, unit, bytes)
        self.lights = [(0, (0, 0, 0))]      # of Splat 1
        self.up, self.refuse = set(), 0
        self.drop_after = None
        me = self
        UUID = FakeSplat().modules["ubluetooth"].UUID

        class BLE:
            def active(self, *a):
                return True

            def irq(self, handler):
                me.irq = handler

            def gap_scan(self, ms, *a):
                if ms is None:
                    me.irq(6, ())
                    return

                def found():
                    for i in range(n):
                        me.irq(5, (0, bytes([1, 2, 3, 4, 5, i]), 0, -50, b"\x06\x09Splat"))
                threading.Timer(0.05, found).start()

            def gap_connect(self, addr_type, addr=None, *a):
                if addr_type is not None:
                    me.up.add(addr[5])
                    me.irq(7, (addr[5], addr_type, addr))

            def gap_disconnect(self, c):
                me.up.discard(c)
                me.irq(8, (c, 0, bytes([1, 2, 3, 4, 5, c])))

            def gattc_discover_services(self, c):
                me.irq(9, (c, 10, 20, UUID(0xFFF0)))
                me.irq(10, (c, 0))

            def gattc_discover_characteristics(self, c, a, b):
                me.irq(11, (c, 13, 12, 12, UUID(0xFFF3)))
                me.irq(11, (c, 20, 15, 16, UUID(0xFFF4)))
                me.irq(12, (c, 0))

            def gattc_write(self, c, h, data, mode=0):
                if c not in me.up:
                    raise OSError(128)
                if h == 12:
                    me.take(c, bytes(data))
        self.modules = dict(FakeSplat().modules, ubluetooth=types.SimpleNamespace(BLE=BLE, UUID=UUID))

    def take(self, c, d):
        now = time.perf_counter()
        if self.refuse:
            self.refuse -= 1
            raise OSError(12)
        self.sent.append((now, c, d))
        if self.drop_after and len(self.sent) > self.drop_after:
            self.drop_after = None
            self.up.discard(c)
            self.irq(8, (c, 0, bytes([1, 2, 3, 4, 5, c])))
        elif d == b"\x05\x00":
            t = threading.Timer(0.13, lambda: c in self.up and self.irq(18, (c, 15, b"\x05\x00\x00")))
            t.daemon = True
            t.start()
        elif c == 1 and (d == b"\x03\x00" or d[:2] == b"\x01\x50"):
            self.lights.append((now, tuple(d[4:7]) if len(d) > 2 else (0, 0, 0)))


class FakeSense(benchlib.Sense):
    def __init__(self, splats):
        super().__init__()
        self.splats = splats
        self.board = types.SimpleNamespace(ask=lambda *a: None)

    def stream(self, what):
        pass

    def sync(self):
        pass

    def wait_past(self, kind, t, timeout=3):
        time.sleep(max(0, t - time.perf_counter()))

    def colour(self, t0, t1):
        rng = np.random.default_rng(3)
        return [(t, 0) + tuple(20 + 3 * v + rng.normal(0, 3) for v in
                               [c for when, c in self.splats.lights if when <= t][-1])
                for t in np.arange(t0, t1, 0.007)]


class AB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.dirs = {w: os.path.join(cls.tmp, w) for w in ("old", "new")}
        ab_test.fetch_driver(ab_test.OLD_REF, cls.dirs["old"])
        ab_test.fetch_driver(ab_test.NEW_REF, cls.dirs["new"])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def start(self, splats, which):
        c6 = ab_test.C6("fake")
        d = self.dirs[which]
        link = Loopback(os.path.join(sb.HERE, "ab_tester.py"), splats.modules, c6.board,
                        {n[:-3]: os.path.join(d, n) for n in os.listdir(d)})
        link.thread.join(5)
        c6.board.ser = link
        threading.Thread(target=lambda: link.env["Tester"]().run(), daemon=True).start()
        c6.board.ask("hello", "I ")
        return c6

    def silent(self, splats):
        self.assertFalse([d for _, _, d in splats.sent if d[:2] in HEARD])
        self.assertTrue(splats.sent)

    def test_finds_the_known_losses_silently(self):
        s = FakeSplats(3)
        c6 = self.start(s, "old")
        self.addCleanup(c6.close)
        self.assertEqual(c6.load("old", 3), 3)
        r, _, _ = c6.case("pauses", 3, 60, 300, 12, 1)
        self.assertGreater(ab_test.add_up([r])[1], 5, r)
        self.assertGreater(r["longest_loop_ms"], 200)
        r, _, _ = c6.case("lights", 1, 120, 700, 4, 1)
        self.assertEqual(r["seen"], [4])
        self.assertEqual((r["asked"]["note"], r["notes"]), (4, 4))
        self.silent(s)

    def test_new_driver_and_colours(self):
        s = FakeSplats(2)
        c6 = self.start(s, "new")
        eye = ab_test.Eye(FakeSense(s))
        self.assertEqual(c6.load("new", 2), 2)
        self.assertEqual(eye.find(c6, 2), 1)
        r, tapped, reacted = c6.case("lights", 2, 120, 700, 5, 1, 1)
        got = eye.score(tapped, reacted)
        self.assertEqual((r["seen"], got["taps"], got["reactions"], got["seen"]), ([5, 5], 5, 5, 5))
        self.assertLess(max(got["delay_ms"]), 400)
        self.assertEqual(max(r["seen"]), 5)         # stale "up" answers make no extra presses
        c6.close()
        self.assertEqual(s.up, set())               # every Splat is let go
        self.silent(s)

    def test_refused_command(self):
        s = FakeSplats(1)
        c6 = self.start(s, "old")
        self.addCleanup(c6.close)
        self.assertEqual(c6.load("old", 1), 1)
        threading.Timer(2.6, lambda: setattr(s, "refuse", 2)).start()
        r, _, _ = c6.case("lights", 1, 120, 700, 3, 1)
        self.assertEqual(r["refused"], 2)

    def test_whole_run_with_a_drop(self):
        s = FakeSplats(2)
        s.drop_after = 110
        saved, starts = [], []
        cases, lights, n, missing = ab_test.run(lambda w: starts.append(w) or self.start(s, w), ["old", "new"], 1, 2, 1, 2, None,
                                                lambda *a: saved.append(1))
        self.assertEqual((n, missing, len(saved)), (2, [], 2))
        self.assertEqual(starts, ["old", "old", "new"])      # the drop was noticed and retried
        self.assertEqual(len(cases), 8)             # 4 + 1 from the old driver, 2 + 1 from the new one
        text = ab_test.report(cases, lights, n, {"old": "a", "new": "b"}, missing, None)
        self.assertIn("| 2 | new driver, new Splat Piano |", text)
        self.assertIn("Not measured: no sensor", text)
        self.silent(s)

    def test_verdict(self):
        def cases(*lost):
            return [(v[0], {"mode": v[2], "splats": 4, "sent": 100, "seen": [100 - x] * 4})
                    for v, x in zip(ab_test.VERSIONS, lost)]
        self.assertIn("The new driver fixes it", " ".join(ab_test.verdict(cases(60, 20, 0), 4)))
        self.assertIn("missing a cause", " ".join(ab_test.verdict(cases(60, 20, 5), 4)))
        self.assertIn("queue adds little", " ".join(ab_test.verdict(cases(60, 0, 0), 4)))
        self.assertIn("does not repeat", " ".join(ab_test.verdict(cases(2, 0, 0), 4)))


if __name__ == "__main__":
    unittest.main()
