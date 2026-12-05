"""test_tag_cmds.py -- host tests for tags.games / tags.write / tags.cancel
and fleet.set gm on the Dial (CPython, fake link, reader, card and Click).
Reuses test_dial_station's fakes.

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_tag_cmds.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_dial_station import (BS, station, make, idle, finish_wait, run, tag,   # noqa: E402
                               MELODY, EXIT, BUILTIN_GAMES)
import builtin_games                                                              # noqa: E402


def cmd(srv, name, **kw):
    kw["cmd"] = name
    kw["id"] = 7
    srv.dispatch(kw)
    return srv.link.sent[-1]


def events(srv):
    return [(m["state"], m.get("why")) for m in srv.link.sent if m["type"] == "tag_write"]


class FakeEmu:
    def __init__(self):
        self.held = None
        self.written = None

    def hold(self, text):
        self.held = text

    def release(self):
        self.held = None

    def ready(self):
        return self.held is not None


class Games(unittest.TestCase):
    def test_games_and_utility(self):
        srv = make(MELODY)
        r = cmd(srv, "tags.games")
        self.assertEqual((r["type"], r["mode"]), ("ok", "write"))
        g = r["games"]
        self.assertEqual([x["slug"] for x in g], ["melody", "utility"])
        self.assertEqual(g[0]["tags"][0], {"label": "Code",
                                           "text": "getcode:melody@" + BS.HOST_ID})
        self.assertEqual([t["label"] for t in g[1]["tags"]], ["stop", "battery", "claim"])
        self.assertEqual(g[1]["tags"][2]["text"], "claim@" + BS.HOST_ID)


    def test_builtin_games(self):
        # Wand built-ins follow the loaded games: Play + their cards, no Code;
        # one that is also loaded (melody) is listed once, as loaded.
        builtin_games.GAMES = BUILTIN_GAMES
        try:
            srv = make(MELODY)
            g = cmd(srv, "tags.games")["games"]
        finally:
            builtin_games.GAMES = ()
        want = ["melody"] + [b[0] for b in BUILTIN_GAMES if b[0] != "melody"] + ["utility"]
        self.assertEqual([x["slug"] for x in g], want)
        self.assertEqual(g[0]["tags"][0]["label"], "Code")
        cook = g[want.index("cooking")]
        self.assertEqual(cook["name"], "Cooking")
        self.assertEqual([t["label"] for t in cook["tags"]],
                         ["Play", "tomato", "milk", "cheese", "flour", "egg", "butter", "sugar"])
        self.assertEqual(cook["tags"][0]["text"], "cooking")


class Write(unittest.TestCase):
    def test_write_verify_home(self):
        srv = make(MELODY)
        idle(srv)
        cmd(srv, "tags.write", label="Play", text="melody")
        self.assertEqual(srv.link.sent[-2]["type"], "ok")
        self.assertEqual(srv.ui.last("show_scan")[1], "Tap a tag: Play")
        self.assertFalse(srv.code.is_on)            # field on, radio down
        srv.nfc.cards.append(tag("AA"))
        idle(srv)
        self.assertEqual(srv.card.store["AA"], "melody")
        self.assertEqual(events(srv), [("waiting", None), ("written", None)])
        finish_wait(srv)
        self.assertEqual(srv.st.mode, station.HOME)
        self.assertTrue(srv.code.is_on)
        self.assertFalse(srv.nfc.overlap or srv.code.overlap)

    def test_already_set_counts_as_written(self):
        srv = make(MELODY)
        srv.card.store["AA"] = "stop"
        cmd(srv, "tags.write", label="stop", text="stop")
        srv.nfc.cards.append(tag("AA"))
        idle(srv)
        self.assertEqual(events(srv)[-1], ("written", None))

    def test_fail_then_retry(self):
        srv = make(MELODY)
        srv.card.fail = True
        cmd(srv, "tags.write", label="Play", text="melody")
        srv.nfc.cards.append(tag("AA"))
        idle(srv)
        self.assertEqual(events(srv)[-1], ("failed", "write_failed"))
        finish_wait(srv)                            # re-armed, still open
        self.assertEqual(srv.st.mode, station.SCAN)
        srv.card.fail = False
        srv.nfc.cards.append(tag("AA"))
        idle(srv)
        self.assertEqual(events(srv)[-1], ("written", None))

    def test_cancel_serves_again(self):
        srv = make(MELODY)
        cmd(srv, "tags.write", label="Play", text="melody")
        self.assertEqual(srv._fleet_ready(1), None)  # not_serving while open
        r = cmd(srv, "tags.cancel")
        self.assertEqual(r["type"], "ok")
        idle(srv)
        self.assertEqual(srv.st.mode, station.HOME)
        self.assertTrue(srv.code.is_on)
        self.assertEqual(events(srv), [("waiting", None)])

    def test_dial_exit_reports_cancelled(self):
        srv = make(MELODY)
        cmd(srv, "tags.write", label="Play", text="melody")
        run(srv, EXIT)
        self.assertEqual(events(srv)[-1], ("failed", "cancelled"))

    def test_bad_text(self):
        srv = make(MELODY)
        self.assertEqual(cmd(srv, "tags.write", label="x", text="")["code"], "bad_text")
        self.assertEqual(cmd(srv, "tags.write", text="x" * 60)["code"], "bad_text")

    def test_emulator_showing(self):
        srv = make(MELODY)
        srv.emu = FakeEmu()
        self.assertEqual(cmd(srv, "tags.games")["mode"], "emulate")
        cmd(srv, "tags.write", label="Play", text="melody")
        self.assertEqual(srv.emu.held, "melody")
        idle(srv)
        self.assertEqual(events(srv), [("waiting", None), ("showing", None)])


class FleetGm(unittest.TestCase):
    def setUp(self):
        self.srv = make(MELODY)
        idle(self.srv)
        self.sent = []
        self.srv.code.mgr = None
        import fleet
        fleet.Fleet._send_one = lambda fl, mac, msg: self.sent.append(msg) or True

    def test_gm_passes(self):
        r = cmd(self.srv, "fleet.set", mac="AA:00:00:00:00:01", gm=["melody", "tilt_tones"])
        self.assertEqual(r["type"], "ok")
        self.assertEqual(self.sent[-1]["gm"], ["melody", "tilt_tones"])

    def test_gm_refused(self):
        for gm in (["a"] * 9, ["x" * 17], "melody", [""]):
            r = cmd(self.srv, "fleet.set", mac="AA:00:00:00:00:01", gm=gm)
            self.assertEqual(r.get("code"), "bad_gm", gm)
        self.assertEqual(self.sent, [])


    def test_distribute_long_slug_refused(self):
        srv = self.srv
        srv._index["a" * 17] = {"name": "Long"}
        r = cmd(srv, "fleet.distribute", slug="a" * 17, macs=["AA:00:00:00:00:01"])
        self.assertEqual(r.get("code"), "slug_too_long")


if __name__ == "__main__":
    unittest.main()
