"""test_game_upload.py -- host tests for file.* and games.rescan (CPython).

Sends a game to a fake Dial over the JSON commands, in a temp directory
standing in for /flash/games. No hardware.

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_game_upload.py
"""

import base64
import hashlib
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_dial_station as T                   # noqa: E402  (fakes and make())
BS = T.BS
import game_upload as GU                        # noqa: E402


class Upload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        games = self.tmp + "/flash/games"
        os.makedirs(games)
        self.saved = (GU.ROOT, BS.GAMES_DIR, BS.INDEX_PATH, BS.ACTIVE_PATH)
        GU.ROOT = games + "/"
        BS.GAMES_DIR = games
        BS.INDEX_PATH = games + "/index.json"
        BS.ACTIVE_PATH = games + "/active.txt"
        self.games = games
        self.srv = T.make(T.MELODY)
        self.srv.code.sender = None
        self.srv.code.set_game = lambda slug: None
        self.n = 0

    def tearDown(self):
        GU.ROOT, BS.GAMES_DIR, BS.INDEX_PATH, BS.ACTIVE_PATH = self.saved
        shutil.rmtree(self.tmp)

    def cmd(self, **c):
        self.n += 1
        c["id"] = self.n
        self.srv.dispatch(c)
        if self.srv._rescan_asked:      # run() does it once the command is over
            self.srv._rescan()
        r = self.srv.link.sent[-1] if c["cmd"] != "games.rescan" else [
            m for m in self.srv.link.sent if m.get("id") == self.n][0]
        self.assertEqual(r["id"], self.n)
        return r

    def send(self, path, data, chunk=GU.CHUNK_RAW, sha=True):
        r = self.cmd(cmd="file.begin", path=path, size=len(data),
                     sha=hashlib.sha256(data).hexdigest() if sha else None)
        self.assertEqual(r["type"], "ok", r)
        for seq, i in enumerate(range(0, len(data), chunk)):
            r = self.cmd(cmd="file.chunk", seq=seq,
                         data=base64.b64encode(data[i:i + chunk]).decode())
            self.assertEqual(r["type"], "ok", r)
        return self.cmd(cmd="file.end")

    def test_identity_says_upload(self):
        self.assertEqual(self.srv._identity_payload()["upload"], 1)

    def test_identify_lists_features(self):
        r = self.cmd(cmd="identify")
        self.assertEqual(r["type"], "identity")
        self.assertEqual(r["features"],
                         ["start_stop", "replace_map", "no_wand_games", "resend_clean"])

    def test_send_and_rescan_makes_it_active(self):
        code = b"def play():\n    pass\n" * 200       # several chunks
        self.assertEqual(self.send(GU.ROOT + "tag.py", code)["type"], "ok")
        self.send(GU.ROOT + "tag.tags.json", b'["red"]')
        with open(self.games + "/tag.py", "rb") as f:
            self.assertEqual(f.read(), code)
        self.assertFalse(os.path.exists(self.games + "/tag.py.part"))
        r = self.cmd(cmd="games.rescan", active="tag")
        self.assertEqual((r["type"], r["active"]), ("ok", "tag"))
        self.assertIn("tag", self.srv._index)
        self.assertEqual(self.srv._index["tag"]["tags"], ["red"])
        self.assertTrue(self.srv.running)              # no reset

    def test_resent_game_becomes_active_and_keeps_pulls(self):
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        self.send(GU.ROOT + "b.py", b"x = 2\n")
        self.cmd(cmd="games.rescan", active="b")
        self.srv._pulls["a"] = 3
        self.send(GU.ROOT + "a.py", b"x = 3\n")
        r = self.cmd(cmd="games.rescan", active="a")
        self.assertEqual(r["active"], "a")
        self.assertEqual(self.srv._pulls["a"], 3)

    def test_icon_subdir_is_made(self):
        self.assertEqual(self.send(GU.ROOT + "t_icons/star.bin", b"\x00\x01")["type"], "ok")
        self.assertTrue(os.path.exists(self.games + "/t_icons/star.bin"))

    def test_bad_path(self):
        for p in ("/flash/main.py", GU.ROOT + "../main.py", GU.ROOT + "a b.py", GU.ROOT):
            r = self.cmd(cmd="file.begin", path=p, size=1)
            self.assertEqual(r["code"], "bad_path", p)

    def test_slug_over_16_refused(self):
        long = "a" * 17
        for p in (long + ".py", long + ".tags.json", long + "_icon.py", long + "_icons/s.bin"):
            r = self.cmd(cmd="file.begin", path=GU.ROOT + p, size=1)
            self.assertEqual(r["code"], "slug_too_long", p)
        ok = "a" * 16
        for p in (ok + ".py", ok + "_icon.py", ok + "_splat.py", ok + "_icons/s.bin"):
            self.assertEqual(self.send(GU.ROOT + p, b"x")["type"], "ok", p)

    def test_bad_sha_keeps_old_file(self):
        self.send(GU.ROOT + "a.py", b"old\n")
        self.cmd(cmd="file.begin", path=GU.ROOT + "a.py", size=4, sha="0" * 64)
        self.cmd(cmd="file.chunk", seq=0, data=base64.b64encode(b"new\n").decode())
        self.assertEqual(self.cmd(cmd="file.end")["code"], "bad_sha")
        with open(self.games + "/a.py", "rb") as f:
            self.assertEqual(f.read(), b"old\n")

    def test_wrong_seq_and_short(self):
        self.cmd(cmd="file.begin", path=GU.ROOT + "a.py", size=10)
        r = self.cmd(cmd="file.chunk", seq=1, data="")
        self.assertEqual((r["code"], r["seq"]), ("bad_seq", 0))
        self.cmd(cmd="file.chunk", seq=0, data=base64.b64encode(b"abc").decode())
        self.assertEqual(self.cmd(cmd="file.end")["code"], "short")
        self.assertFalse(os.path.exists(self.games + "/a.py"))

    def test_chunk_without_begin(self):
        self.assertEqual(self.cmd(cmd="file.chunk", seq=0, data="")["code"], "no_upload")

    def test_resent_game_drops_old_icons(self):
        self.send(GU.ROOT + "t.py", b"x = 1\n")
        self.send(GU.ROOT + "t_icons/old.py", b"O = 1\n")
        self.send(GU.ROOT + "t.py", b"x = 2\n")
        self.assertFalse(os.path.exists(self.games + "/t_icons"))
        self.send(GU.ROOT + "t_icons/new.py", b"N = 1\n")
        self.assertEqual(os.listdir(self.games + "/t_icons"), ["new.py"])

    def test_other_games_icons_kept(self):
        self.send(GU.ROOT + "u_icons/a.py", b"A = 1\n")
        self.send(GU.ROOT + "t.py", b"x = 1\n")
        self.send(GU.ROOT + "t.tags.json", b"[]")
        self.assertTrue(os.path.exists(self.games + "/u_icons/a.py"))

    def _names(self):
        return sorted(n for n in os.listdir(self.games) if n.startswith("t"))

    def _full_game(self):
        for p in ("t.py", "t.tags.json", "t_icon.py", "t_icons/a.py", "t_splat.py"):
            self.send(GU.ROOT + p, b"[]")
        self.cmd(cmd="games.rescan", active="t")

    def test_full_send_keeps_every_part(self):
        self._full_game()
        self.assertEqual(self._names(), ["t.py", "t.tags.json", "t_icon.py", "t_icons", "t_splat.py"])
        self.assertEqual(os.listdir(self.games + "/t_icons"), ["a.py"])

    def test_resend_drops_parts_left_out(self):
        self._full_game()
        self.send(GU.ROOT + "u_icon.py", b"x")          # another game: untouched
        self.cmd(cmd="games.rescan", active="u_icon")
        self.send(GU.ROOT + "t.py", b"x = 2\n")
        self.assertIn("t_splat.py", self._names())      # not before the send is complete
        r = self.cmd(cmd="games.rescan", active="t")
        self.assertEqual(r["active"], "t")
        self.assertEqual(self._names(), ["t.py"])
        self.assertTrue(os.path.exists(self.games + "/u_icon.py"))

    def test_resend_without_wand_part(self):
        self._full_game()
        self.send(GU.ROOT + "t_icon.py", b"x = 2\n")
        self.send(GU.ROOT + "t_icons/b.py", b"B = 1\n")
        r = self.cmd(cmd="games.rescan", active="t_icon")
        self.assertEqual(r["active"], "t")
        self.assertEqual(self._names(), ["t_icon.py", "t_icons"])
        self.assertEqual(os.listdir(self.games + "/t_icons"), ["b.py"])

    def test_rescan_without_a_send_removes_nothing(self):
        self._full_game()
        before = self._names()
        self.cmd(cmd="games.rescan", active="t")
        self.send(GU.ROOT + "u.py", b"x")
        self.cmd(cmd="games.rescan", active="t")
        self.assertEqual(self._names(), before)

    def test_failed_send_then_resend(self):
        # unplugged after the display part: the retry has no display part
        self._full_game()
        self.send(GU.ROOT + "t.py", b"x = 2\n")
        self.send(GU.ROOT + "t_icon.py", b"x = 2\n")
        self.send(GU.ROOT + "t.py", b"x = 3\n")
        self.cmd(cmd="games.rescan", active="t")
        self.assertEqual(self._names(), ["t.py"])

    def _loop_once(self):
        # the check run() makes each pass
        if self.srv._rescan_pending and self.srv.st.serving():
            self.srv._apply_rescan()

    def test_rescan_waits_for_the_main_loop(self):
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        n = len(self.srv.link.sent)
        self.srv.dispatch({"cmd": "games.rescan", "active": "a", "id": 99})
        self.assertEqual(len(self.srv.link.sent), n)        # no answer yet
        self.assertIsNone(self.srv._upload)                 # its leftovers are gone
        self.srv._rescan()
        self.assertEqual([m["active"] for m in self.srv.link.sent if m.get("id") == 99], ["a"])
        self.assertFalse(self.srv._rescan_asked)

    def test_ok_only_once_the_new_game_can_be_sent(self):
        srv, at_ok = self.srv, []
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        real = srv.link.send

        def send(m):
            if m.get("id") == 99:
                at_ok.append((m["type"], "a" in srv._index, srv._active,
                              any(("Play", "a") in rows for _, rows, _ in srv._groups)))
            real(m)
        srv.link.send = send
        srv.dispatch({"cmd": "games.rescan", "active": "a", "id": 99})
        self.assertEqual(at_ok, [])
        srv._rescan()
        self.assertEqual(at_ok, [("ok", True, "a", True)])

    def test_rescan_for_a_missing_game_keeps_the_active_one(self):
        for g in "ab":
            self.send(GU.ROOT + g + ".py", b"x = 1\n")
            self.cmd(cmd="games.rescan", active=g)
        self.assertEqual(self.cmd(cmd="games.rescan", active="gone")["active"], "b")
        self.assertEqual(self.cmd(cmd="games.rescan", active="a_icon")["active"], "a")

    def test_rescan_in_the_middle_of_an_upload_keeps_it(self):
        self.cmd(cmd="file.begin", path=GU.ROOT + "a.py", size=6)
        self.cmd(cmd="games.rescan")
        self.cmd(cmd="file.chunk", seq=0, data=base64.b64encode(b"x = 1\n").decode())
        self.assertEqual(self.cmd(cmd="file.end")["type"], "ok")

    def test_rescan_on_keyboard_keeps_the_old_menu(self):
        self.srv.st.go_text()
        old = list(self.srv.st.groups)
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        self.cmd(cmd="games.rescan", active="a")
        self.assertEqual(self.srv.st.groups, old)

    def test_rescan_on_menu_changes_mode(self):
        self.srv.st.go_games()
        self.srv._mode = BS.MODE_IDLE
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        self.cmd(cmd="games.rescan", active="a")
        self.assertEqual(self.srv._mode, BS.MODE_WRITE)
        self.assertFalse(self.srv._rescan_pending)

    def test_rescan_on_keyboard_waits_for_menu(self):
        st = self.srv.st
        st.go_text()
        self.srv._mode = BS.MODE_IDLE
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        r = self.cmd(cmd="games.rescan", active="a")
        self.assertEqual((r["type"], r["active"]), ("ok", "a"))
        self._loop_once()
        self.assertEqual(st.mode, "text")
        self.assertEqual(self.srv._mode, BS.MODE_IDLE)
        self.assertTrue(self.srv._rescan_pending)
        st.go_home()
        self._loop_once()
        self.assertEqual(self.srv._mode, BS.MODE_WRITE)
        self.assertFalse(self.srv._rescan_pending)

    def test_rescan_on_held_result_not_moved(self):
        st = self.srv.st
        st.go_games()
        st.go_tags()
        st._wait(5000, st.go_tags, st.go_tags)      # a result held on screen
        self.send(GU.ROOT + "a.py", b"x = 1\n")
        self.cmd(cmd="games.rescan", active="a")
        self._loop_once()
        self.assertEqual(st.mode, "tags")
        self.assertIsNotNone(st._wait_until)
        self.assertTrue(self.srv._rescan_pending)


if __name__ == "__main__":
    unittest.main()
