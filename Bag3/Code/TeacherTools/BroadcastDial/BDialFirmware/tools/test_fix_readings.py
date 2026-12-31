"""test_fix_readings.py -- TEST ONLY: the readings and the two switches (CPython, no hardware).

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_fix_readings.py

Runs the usual upload and command-reading tests with each half of the fix on
and off, and checks the replies the bench scripts wait for. On this branch
test_game_upload.py runs only from here: the readings need the fakes below.
"""

import contextlib
import gc
import io
import os
import re
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
WHOLE, TAKEN = 184512, 191552       # Python's heap plus the largest free block, from six.log
HEAP = [WHOLE]
gc.mem_free = lambda: 30000
gc.mem_alloc = lambda: HEAP[0] - 30000
sys.modules["micropython"] = types.ModuleType("micropython")
sys.modules["micropython"].mem_info = lambda *a: print("MAP" if a else "GC: total: 1")
sys.modules["esp32"] = types.ModuleType("esp32")
sys.modules["esp32"].HEAP_DATA = 4
AREAS = [(8192, 128, 128, 0), (21308, 64, 64, 0), (32768, 32, 32, 0), (240264, 25600, 25600, 25600)]
sys.modules["esp32"].idf_heap_info = lambda cap: AREAS

import test_game_upload as TG                   # noqa: E402
import test_json_link as TJ                     # noqa: E402
GU = TG.GU
LATE_ONLY = ("test_rescan_waits_for_the_main_loop", "test_ok_only_once_the_new_game_can_be_sent")


class LateOn(TG.Upload):
    LATE = True

    def setUp(self):
        super().setUp()
        HEAP[0] = WHOLE
        self.srv.link.buf = ""
        r = self.cmd(cmd="t.fix", on=self.LATE, cut=256)
        self.assertEqual((r["type"], r["on"], r["cut"], r["early"], r["loaded"]),
                         ("ok", self.LATE, 256, False, False))      # dial_worst.py, dial_fixed.py

    def rescan(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.send(GU.ROOT + "a.py", b"x = 1\n")
            r = self.cmd(cmd="games.rescan", active="a")
        self.assertEqual((r["type"], r["active"]), ("ok", "a"))
        return out.getvalue()

    def test_t_reading_after(self):
        self.assertNotIn("MAP", self.rescan())

    def test_t_map_only_when_taken(self):
        HEAP[0] = TAKEN
        out = self.rescan()
        self.assertIn("# TAKEN after\nMAP\n", out)
        self.assertEqual(len(re.findall(r"^# AT \w+ \d+$", out, re.M)) % 8, 0)

    def test_t_menu_and_early(self):
        self.rescan()
        m = self.cmd(cmd="t.menu")
        self.assertTrue(m["active"] == "a" and m["same"])
        self.assertEqual(self.cmd(cmd="t.early", on=False)["type"], "ok")

    def test_t_read_and_send_lines(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.srv._t_read({}, 1)
            self.srv._t_mem("send")
        s = out.getvalue()
        want = [list(a) for a in AREAS]
        # as dial_up.read() and dial_chunks.tmem() take them apart
        line = [x for x in s.splitlines() if "# AREAS" in x][0]
        self.assertEqual([[int(x) for x in q.split(",")]
                          for q in re.findall(r"\((\d+, \d+, \d+, \d+)\)", line)], want)
        line = [x for x in s.splitlines() if "# TMEM send " in x][-1]
        self.assertEqual([[int(x) for x in q.split("/")]
                          for q in line.split("big=")[1].split()[1:]], want)


class LateOff(LateOn):
    LATE = False


for name in LATE_ONLY:
    setattr(LateOff, name, None)


class PiecesOn(TJ.Pieces):
    def setUp(self):
        TJ.J.JsonLink.t_pieces = True


class PiecesOff(TJ.Pieces):
    def setUp(self):
        TJ.J.JsonLink.t_pieces = False

    def tearDown(self):
        TJ.J.JsonLink.t_pieces = True


class Switches(unittest.TestCase):
    def test_both_on_at_startup_and_separate(self):
        srv = TG.T.BS.BdialServer.__new__(TG.T.BS.BdialServer)
        srv._upload = None
        srv.link = TJ.J.JsonLink.__new__(TJ.J.JsonLink)
        srv.link.send = lambda m: None
        self.assertTrue(srv.link.t_pieces)
        self.assertTrue(TG.T.make()._t_late)
        for on, cut in ((True, 0), (False, 256), (False, 0), (True, 256)):
            srv._t_fix({"on": on, "cut": cut}, 1)
            self.assertEqual((srv._t_late, srv.link.t_pieces), (on, bool(cut)))


if __name__ == "__main__":
    unittest.main()
