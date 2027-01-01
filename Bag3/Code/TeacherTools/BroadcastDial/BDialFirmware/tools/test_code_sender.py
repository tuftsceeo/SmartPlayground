"""test_code_sender.py -- host test for code_sender's send window (CPython, no hardware).

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_code_sender.py
"""

import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
time.ticks_ms = lambda: 0

import code_sender as CS                        # noqa: E402

MAC = "AA:00:00:00:00:01"


class FakeMgr:
    def __init__(self, fail_at=None):
        self.fail_at = fail_at
        self.seqs = []

    def send_raw(self, mac, frame):
        self.seqs.append(frame[3] << 8 | frame[4])
        return len(self.seqs) - 1 != self.fail_at


class Window(unittest.TestCase):
    def run_get(self, mgr, gets):
        with tempfile.TemporaryDirectory() as d:
            path = d + "/tag.py"
            with open(path, "wb") as f:
                f.write(b"x" * (8 * CS.CHUNK))
            cs = CS.CodeSender(mgr, games_dir=d, verbose=False)
            s = cs.sessions[MAC] = CS._Session(9, MAC, path, 8 * CS.CHUNK)
            for base, n in gets:
                cs._on_get({"id": 9, "from": base, "n": n}, MAC)
            s.close()
            return s

    def test_all_sent(self):
        mgr = FakeMgr()
        s = self.run_get(mgr, [(0, 4)])
        self.assertEqual((mgr.seqs, s.frames, s.send_fail), ([0, 1, 2, 3], 4, 0))

    def test_stops_at_first_failure_then_serves_the_next_request(self):
        mgr = FakeMgr(fail_at=1)
        s = self.run_get(mgr, [(0, 4), (1, 3)])     # the wand asks again from chunk 1
        self.assertEqual(mgr.seqs, [0, 1, 1, 2, 3])
        self.assertEqual((s.frames, s.send_fail), (4, 1))


if __name__ == "__main__":
    unittest.main()
