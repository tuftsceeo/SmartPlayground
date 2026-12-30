"""test_upload_steps.py -- TEST ONLY: the upload-step readings (CPython, no hardware).

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_upload_steps.py

Also runs test_game_upload.py on the marked files, so the upload itself is
shown to behave as before.
"""

import base64
import contextlib
import gc
import io
import json
import os
import re
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
WHOLE, TAKEN = 158912 + 25600, 183872 + 7680     # heap plus largest free block, from six.log
HEAP = [WHOLE]
gc.mem_free = lambda: 30000
gc.mem_alloc = lambda: HEAP[0] - 30000
sys.modules["micropython"] = types.ModuleType("micropython")
sys.modules["micropython"].mem_info = lambda *a: print("MAP" if a else "INFO")
sys.modules["esp32"] = types.ModuleType("esp32")     # for the trial build's own t.mem reading
sys.modules["esp32"].HEAP_DATA = 4
sys.modules["esp32"].idf_heap_info = lambda cap: [(240264, 25600, 25600, 25600)]

import test_game_upload as TG                   # noqa: E402
import json_link                                # noqa: E402
GU = TG.GU


def steps(out):
    return re.findall(r"^# UP (\S+ \d+ \d+)", out, re.M)


class Steps(TG.Upload):
    """Only the test_steps_* tests are new; the usual upload tests are inherited."""

    def setUp(self):
        super().setUp()
        HEAP[0] = WHOLE
        GU._total = GU._file = GU._chunk = 0
        self.srv._t_fix = True
        self.srv.link.buf = ""

    def run_quiet(self, fn):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            fn()
        return out.getvalue()

    def test_steps_block_never_taken(self):
        def go():
            self.send(GU.ROOT + "tag.py", b"x" * 1000, chunk=512)
            self.cmd(cmd="games.rescan", active="tag")
        out = self.run_quiet(go)
        self.assertEqual(steps(out), ["loaded 0 0", "file_end 1 2", "pruned 1 2", "dropped 1 2",
                                      "scanned 1 2", "menu 1 2", "collected 1 2"])
        self.assertEqual(re.findall(r"# UPFREE (.*)", out), ["1 1", "1 2"])
        self.assertNotIn("MAP", out)

    def test_steps_taken_in_a_chunk_and_kept(self):
        real = GU.Upload.chunk

        class F:                # the file write is where Python takes the block
            def __init__(self, f):
                self.f = f

            def write(self, data):
                HEAP[0] = TAKEN
                return self.f.write(data)

            def close(self):
                self.f.close()

        def chunk(up, cmd):
            if GU._file == 1 and up.seq == 1:
                up.f = F(up.f)
            return real(up, cmd)

        def go():
            self.send(GU.ROOT + "tag.py", b"x" * 1500, chunk=512)
            self.cmd(cmd="games.rescan", active="tag")
        GU.Upload.chunk = chunk
        try:
            out = self.run_quiet(go)
        finally:
            GU.Upload.chunk = real
        self.assertIn("written 1 2", steps(out))
        self.assertEqual(re.findall(r"# UPFREE (.*)", out), ["1 1", "1 2"])     # stops once taken
        self.assertEqual(out.count("MAP"), 2)           # dropped and collected
        self.assertEqual(len(re.findall(r"^# AT \S+ \d+$", out, re.M)), 28)


class Link(unittest.TestCase):
    """json_link with the readings on still delivers the same commands."""

    def feed(self, text, watch):
        got, seen = [], []
        link = json_link.JsonLink.__new__(json_link.JsonLink)
        link.on_command, link.debug, link.buf, link.overflow = got.append, False, "", False
        link.cut, link.watch = 256, (seen.append if watch else None)
        src = io.StringIO(text)
        link.poll = types.SimpleNamespace(poll=lambda ms: src.tell() < len(text))
        t = json_link.time
        t.ticks_ms, t.ticks_add, t.ticks_diff = lambda: 0, lambda a, b: a + b, lambda a, b: a - b
        old, sys.stdin = sys.stdin, src
        try:
            while link.pump():
                pass
        finally:
            sys.stdin = old
        return got, seen

    def test_same_commands(self):
        c = [{"cmd": "file.chunk", "seq": i, "data": base64.b64encode(bytes(512)).decode()} for i in range(2)]
        text = "".join(json.dumps(x) + "\n" for x in c)
        self.assertEqual(self.feed(text, False)[0], c)
        got, seen = self.feed(text, True)
        self.assertEqual(got, c)
        self.assertEqual(seen, ["idle", "read", "parsed", "parsed"])


if __name__ == "__main__":
    unittest.main()
