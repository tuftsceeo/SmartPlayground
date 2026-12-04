#!/usr/bin/env python3
"""Requirement tests for check_game_tags.py: OK when copies match, exit 1 and
named tags when they drift, and the copy file is never modified."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_game_tags as cgt

SRC = 'GAME_TAGS = {"a", "b"}\nCONTROL_TAGS = {"start", "stop"}\nHIDDEN_TAGS = {"h"}\nEXAMPLE_TAGS = {"e"}\n'


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.write("src.py", SRC)

    def write(self, name, text):
        with open(os.path.join(self.d, name), "w") as f:
            f.write(text)

    def run_check(self, copies):
        return cgt.check(self.d, "src.py", copies)

    def test_matching_copies_ok(self):
        self.write("full.py", SRC)
        self.write("merged.py", 'GAME_TAGS = {"a", "b", "e"}\nCONTROL_TAGS = {"start", "stop"}\n')
        self.write("c.json", json.dumps([{"id": i} for i in ("a", "b", "e", "stop", "poll")]))
        self.assertEqual(self.run_check([("full.py", "full"), ("merged.py", "merged"),
                                         ("c.json", "json")]), {})

    def test_drift_detected_and_copy_untouched(self):
        bad = SRC.replace('"b"', '"x"').replace('{"h"}', '{"TMP"}').replace('{"e"}', '{"h"}').replace('{"TMP"}', '{"e"}')
        self.write("full.py", bad)
        self.write("c.json", json.dumps([{"id": "a"}]))
        r = self.run_check([("full.py", "full"), ("c.json", "json")])
        text = "\n".join(r["full.py"])
        self.assertIn("missing: b", text)
        self.assertIn("extra: x", text)
        self.assertIn("different: e", text)
        self.assertIn("missing: b", "\n".join(r["c.json"]))
        with open(os.path.join(self.d, "full.py")) as f:
            self.assertEqual(f.read(), bad)

    def test_exit_code(self):
        self.write("full.py", "GAME_TAGS = {\"a\"}\n")
        old = cgt.SOURCE, cgt.COPIES
        cgt.SOURCE, cgt.COPIES = "src.py", [("full.py", "full")]
        try:
            self.assertEqual(cgt.main(["--repo", self.d]), 1)
            self.write("full.py", SRC)
            self.assertEqual(cgt.main(["--repo", self.d]), 0)
        finally:
            cgt.SOURCE, cgt.COPIES = old


if __name__ == "__main__":
    unittest.main()
