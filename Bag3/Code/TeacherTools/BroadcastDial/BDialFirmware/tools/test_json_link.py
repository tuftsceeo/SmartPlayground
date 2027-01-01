"""test_json_link.py -- host test for json_link's reading in pieces (CPython).

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_json_link.py
"""

import io
import json
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json_link as J                           # noqa: E402

J.time = types.SimpleNamespace(ticks_ms=lambda: 0, ticks_add=lambda a, b: a + b,
                               ticks_diff=lambda a, b: a - b)


class Pieces(unittest.TestCase):
    def feed(self, *reads):
        """Each read is one pump(). Returns the commands and the replies."""
        got, sent = [], []
        link = J.JsonLink.__new__(J.JsonLink)
        link.on_command, link.debug, link.buf, link.overflow = got.append, False, "", False
        link.send = sent.append
        old = sys.stdin
        try:
            for text in reads:
                sys.stdin = src = io.StringIO(text)
                link.poll = types.SimpleNamespace(poll=lambda ms: src.tell() < len(text))
                J.time.ticks_diff = lambda a, b: 1 if src.tell() < len(text) else 0
                link.pump()
        finally:
            sys.stdin = old
        return got, sent

    def test_every_length_around_a_piece(self):
        for n in list(range(0, 200)) + [1440, 1700, 4000]:
            c = {"cmd": "x", "pad": "y" * n}
            self.assertEqual(self.feed(json.dumps(c) + "\n"), ([c], []), n)

    def test_two_commands_in_one_read_and_one_in_two(self):
        a, b = {"cmd": "a", "pad": "y" * 90}, {"cmd": "b", "pad": "z" * 90}
        text = json.dumps(a) + "\n" + json.dumps(b) + "\n"
        self.assertEqual(self.feed(text)[0], [a, b])
        for cut in (1, 63, 64, 65, 128, 150):
            self.assertEqual(self.feed(text[:cut], text[cut:])[0], [a, b], cut)

    def test_too_long(self):
        got, sent = self.feed("{" + "x" * 5000, "x\n" + '{"cmd": "a"}\n')
        self.assertEqual([m["code"] for m in sent], ["line_too_long"])
        self.assertEqual(got, [{"cmd": "a"}])


if __name__ == "__main__":
    unittest.main()
