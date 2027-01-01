"""CPython test: this display's espnow_code.py asks again for lost icon names and icons.

Runs the real receiver against the Dial's code_sender.py, this branch's and the one of 03220ead (the
old files on the Dials), over the in-memory radio of Experiments/EspnowModem/tests/test_code_xfer.py.

Run: python3 Stations/IconDisplay/tests/test_icon_retry.py
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "..", "..", "..")
sys.path.insert(0, os.path.join(CODE, "Experiments", "EspnowModem", "tests"))
import test_code_xfer as T  # noqa: E402

DIAL = "TeacherTools/BroadcastDial/BDialFirmware/code_sender.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TMP = tempfile.mkdtemp()
OLD = os.path.join(TMP, "old_sender.py")
with open(OLD, "wb") as f:
    f.write(subprocess.check_output(["git", "show", "03220ead:Bag3/Code/" + DIAL], cwd=CODE))

ec = load("display_code", os.path.join(HERE, "..", "lib", "espnow_code.py"))
ec.GET_WAIT_MS, ec.OFFER_WAIT_MS, ec.REQ_JITTER_MS, ec.ICON_QUIET_MS = 40, 80, 5, 1500
T.espnow_code = ec
SENDERS = {"new": load("new_sender", os.path.join(CODE, DIAL)), "old": load("old_sender", OLD)}
N = len(T.ICON_NAMES)


class Retry(unittest.TestCase):
    dial = "new"

    def setUp(self):
        T.code_sender = SENDERS[self.dial]
        self.ctx = T.setup()
        self.tmp, self.air, self.wand, self.sender, self.ht = self.ctx[:5]
        self.asked = []             # every code_req of the display
        self.lose = lambda src, d: False
        real = self.air.deliver

        def deliver(src, dst, payload):
            d = None
            if bytes(payload[:1]) == b"{":
                d = json.loads(bytes(payload))
                if src == T.WAND and d["type"] == "code_req":
                    self.asked.append(d)
                if self.lose(src, d):
                    return
            real(src, dst, payload)
        self.air.deliver = deliver

    def tearDown(self):
        self.ht.stop = True
        self.ht.t.join(2)
        shutil.rmtree(self.tmp)

    def pull(self):
        self.dir = os.path.join(self.tmp, "icons_out")
        out = io.StringIO()
        t = time.monotonic()
        with contextlib.redirect_stdout(out):
            ok = ec.receive(self.wand, "goalrace", "icon_display", verbose=True, icon_dir=self.dir)
        self.secs, self.out = time.monotonic() - t, out.getvalue()
        self.assertIs(ok, True)         # the game itself always lands
        return ec.LAST_STATS

    def lists(self):
        return [d for d in self.asked if "list_from" in d]

    def files(self, name):
        return [d for d in self.asked if d.get("file") == name]

    def first(self, n, test):
        """Lose the first n messages that match."""
        left = [n]

        def lose(src, d):
            if left[0] and test(d):
                left[0] -= 1
                return True
            return False
        self.lose = lose

    def whole(self, st, reasks):
        self.assertEqual((st["icons"], st.get("icons_missing"), len(os.listdir(self.dir))), (N, 0, N))
        self.assertEqual(st["icon_reasks"], reasks)
        self.assertNotIn("missing", self.out)

    def test_nothing_lost_asks_nothing_twice(self):
        self.whole(self.pull(), 0)
        self.assertEqual(len([d for d in self.asked if "file" in d]), N)
        pages = [d["list_from"] for d in self.lists()]
        self.assertEqual(len(pages), len(set(pages)))

    def test_list_request_lost(self):
        self.first(1, lambda d: "list_from" in d)
        self.whole(self.pull(), 1)

    def test_list_answer_lost(self):
        self.first(1, lambda d: d["type"] == "code_icons")
        self.whole(self.pull(), 1)

    def test_list_and_first_retry_lost(self):
        self.first(2, lambda d: "list_from" in d)
        self.whole(self.pull(), 2)

    def test_list_lost_for_a_whole_pass(self):
        self.first(ec.LIST_TRIES, lambda d: "list_from" in d)
        self.whole(self.pull(), ec.LIST_TRIES)      # 2 in the pass, then a new pass

    def test_list_always_lost_stops_and_reports(self):
        self.lose = lambda src, d: "list_from" in d
        st = self.pull()
        self.assertEqual(len(self.lists()), ec.LIST_TRIES * ec.ICON_PASSES)
        self.assertGreater(st["icons"], 0)
        self.assertEqual(st["icons_missing"], N - st["icons"])
        self.assertIn("icons missing: %d of %d" % (N - st["icons"], N), self.out)
        self.assertIn("names never came", self.out)

    def test_one_icon_lost_once(self):
        name = T.ICON_NAMES[5] + ".py"
        self.first(ec.REQ_TRIES, lambda d: d.get("file") == name)   # its whole first turn
        self.whole(self.pull(), 1)

    def test_one_icon_broken_once(self):
        name = T.ICON_NAMES[5] + ".py"
        real, hit = ec._fetch, []

        def fetch(enow, snd, rid, offer, dest, *a):
            if offer["name"] == name and not hit:
                hit.append(1)
                self.air.corrupt_once = True
            return real(enow, snd, rid, offer, dest, *a)
        ec._fetch = fetch
        try:
            self.whole(self.pull(), 1)
        finally:
            ec._fetch = real

    def test_one_icon_always_lost_stops_and_names_it(self):
        name = T.ICON_NAMES[5] + ".py"
        self.lose = lambda src, d: d.get("file") == name
        st = self.pull()
        self.assertEqual((st["icons"], st["icons_missing"]), (N - 1, 1))
        self.assertEqual(len(self.files(name)), ec.REQ_TRIES * ec.ICON_PASSES)
        self.assertIn("icons missing: 1 of %d: %s\n" % (N, name), self.out)
        for other in T.ICON_NAMES[:5] + T.ICON_NAMES[6:]:       # nothing else is asked for twice
            self.assertEqual(len(self.files(other + ".py")), 1)

    def test_refused_icon_is_not_asked_again(self):
        name = T.ICON_NAMES[5] + ".py"
        real = self.sender._icon_path
        self.sender._icon_path = lambda s, h, f: None if f == name else real(s, h, f)
        st = self.pull()
        self.assertEqual((st["icons_missing"], len(self.files(name)), st["icon_reasks"]), (1, 1, 0))

    def test_dial_gone_after_the_game(self):
        self.lose = lambda src, d: "list_from" in d or "file" in d
        st = self.pull()
        self.assertEqual(st["icons"], 0)
        self.assertLess(self.secs, 6)
        self.assertIn("icons missing: %d of %d" % (N, N), self.out)

    def test_dial_gone_after_the_list(self):
        # All names are known, so there is a lot to ask for: the quiet limit has to end the first pass.
        gone = []

        def lose(src, d):
            if d.get("file") == T.ICON_NAMES[-1] + ".py" and not gone:
                gone.append(1)
            return bool(gone)
        names = T.ICON_NAMES
        try:
            T.ICON_NAMES = names[:6]            # silent from the 6th icon on
            self.lose = lose
            st = self.pull()
        finally:
            T.ICON_NAMES = names
        self.assertEqual((st["icons"], st["icons_missing"]), (5, N - 5))
        self.assertLess(self.secs, ec.ICON_QUIET_MS / 1000 + 1.5)
        self.assertLess(len([d for d in self.asked if "file" in d]), 5 + ec.REQ_TRIES * (N - 5))
        self.assertIn("icons missing: %d of %d" % (N - 5, N), self.out)

    def test_retries_are_counted(self):
        name = T.ICON_NAMES[5] + ".py"
        self.first(2, lambda d: d.get("file") == name)
        st = self.pull()
        self.whole(st, 0)
        self.assertEqual(st["icon_retries"], 2)

    def test_dial_restarts_in_the_middle(self):
        # Silent for longer than one icon's tries, then back.
        seen = []

        def lose(src, d):
            if "file" in d and len(seen) == 0 and d["file"] == T.ICON_NAMES[6] + ".py":
                seen.append(time.monotonic())
            return bool(seen) and time.monotonic() - seen[0] < 0.8
        self.lose = lose
        st = self.pull()
        self.assertEqual((st["icons"], st["icons_missing"]), (N, 0))
        self.assertGreater(st["icon_reasks"], 0)

    def test_wand_is_not_slowed_down(self):
        # A wand pulls a big file while the display keeps asking for a list that never comes.
        mgr = T.FakeMgr(self.air, "A0:00:00:00:00:77")
        wand = load("wand_code", os.path.join(CODE, "Wand Module", "lib", "espnow_code.py"))
        res = {}

        def go():
            t = time.monotonic()
            res["ok"] = wand.receive(mgr, "bigtest", "wand", verbose=False)
            res["s"] = time.monotonic() - t
        go()
        alone = res["s"]
        self.lose = lambda src, d: "list_from" in d
        t = threading.Thread(target=go)
        t.start()
        self.pull()
        t.join(20)
        self.assertIs(res["ok"], True)
        self.assertLess(res["s"], alone + 1.0)


class RetryOldDial(Retry):
    dial = "old"


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        shutil.rmtree(TMP)
