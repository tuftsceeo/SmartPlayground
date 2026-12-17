"""test_fleet.py -- host tests for fleet.Fleet (CPython, no hardware).

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_fleet.py
    FLEET_DIR=Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware python3 <same>   # the Box copy
"""

import os
import sys
import time
import types
import unittest

BD = os.environ.get("FLEET_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BD)

for name in ("machine", "network", "espnow"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["machine"].unique_id = lambda: b"\x01\x02\x03\x04\x00\x4c"

NOW = [0]
time.sleep_ms = lambda ms: None
time.ticks_ms = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b

import fleet                                    # noqa: E402

A, B, C, D = "AA:00:00:00:00:01", "AA:00:00:00:00:02", "AA:00:00:00:00:03", "AA:00:00:00:00:04"


class FakeMgr:
    def __init__(self, nack=()):
        self._peers = {}
        self.sent = []
        self.nack = nack

    def broadcast(self, msg):
        self.sent.append(("bc", msg))
        return True

    def add_peer(self, mac):
        bytes([int(p, 16) for p in mac.split(":")])   # as code_link: ValueError on a bad address
        self._peers[mac] = mac

    def remove_peer(self, mac):
        bytes([int(p, 16) for p in mac.split(":")])   # a bad address would raise here too
        self._peers.pop(mac, None)

    def send_to(self, mac, msg):
        self.sent.append((mac, msg))
        return mac not in self.nack


class FakeLink:
    def __init__(self):
        self.out = []

    def send(self, obj):
        self.out.append(obj)

    def of(self, t):
        return [o for o in self.out if o.get("type") == t]


class FakeUI:
    def __init__(self):
        self.progress = []

    def show_progress(self, done, total):
        self.progress.append((done, total))


def make(nack=()):
    NOW[0] = 1000
    link, ui, mgr = FakeLink(), FakeUI(), FakeMgr(nack)
    return fleet.Fleet(link, ui), link, ui, mgr


class Scan(unittest.TestCase):
    def test_reports_then_done(self):
        fl, link, ui, mgr = make()
        fl.scan(mgr)
        self.assertEqual(sum(1 for s in mgr.sent if s[1] == {"type": "status_poll"}),
                         fleet.POLL_REPEAT)
        fl.on_msg({"type": "status_report", "kind": "wand", "battery": 80, "rssi": -50}, A)
        fl.on_msg({"type": "other"}, B)
        self.assertEqual(link.of("status_report")[0]["kind"], "wand")
        self.assertEqual(len(link.of("status_report")), 1)
        NOW[0] += fleet.SCAN_MS
        fl.step()
        self.assertEqual(link.of("status_done"), [{"type": "status_done", "n": 1}])
        fl.on_msg({"type": "status_report"}, C)      # after the window
        self.assertEqual(len(link.of("status_report")), 1)


class Joint(unittest.TestCase):
    """Joint plan 2026-12: cls on sends, new status keys, fleet.set, fleet.start."""

    def test_find_carries_cls(self):
        fl, link, ui, mgr = make()
        fl.find(mgr, A)
        finds = [s[1] for s in mgr.sent if s[0] == "bc"]
        self.assertEqual(len(finds), fleet.POLL_REPEAT)
        self.assertEqual(finds[0], {"type": "find_device", "mac": A, "cls": fleet.HOST_ID})
        self.assertEqual(fleet.HOST_ID, "004c")

    def test_code_push_carries_cls(self):
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A])
        fl.step()
        self.assertEqual([s for s in mgr.sent if s[0] == A][0][1]["cls"], fleet.HOST_ID)

    def test_unlabelled_code_push_has_no_cls(self):
        # Another controller's device: sent without cls so it keeps the push.
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A, B], None, ["aa0000000002"])
        fl.step()
        NOW[0] += fleet.STAGGER_MS
        fl.step()
        pushes = dict((s[0], s[1]) for s in mgr.sent if s[0] in (A, B))
        self.assertEqual(pushes[A]["cls"], fleet.HOST_ID)
        self.assertNotIn("cls", pushes[B])

    def test_forwards_new_status_keys(self):
        fl, link, ui, mgr = make()
        fl.scan(mgr)
        fl.on_msg({"type": "status_report", "kind": "wand", "battery": 80, "rssi": -50,
                   "g": ["a"], "cls": "7a3f", "nk": "BLUE1", "sh": "STAR", "co": "BLUE",
                   "r": "tag", "v": "3.1", "junk": 1}, A)
        out = link.of("status_report")[0]
        for k, v in (("cls", "7a3f"), ("nk", "BLUE1"), ("sh", "STAR"), ("co", "BLUE"),
                     ("r", "tag"), ("v", "3.1"), ("g", ["a"])):
            self.assertEqual(out[k], v)
        self.assertNotIn("junk", out)
        fl.on_msg({"type": "status_report", "kind": "wand"}, B)   # old firmware
        self.assertNotIn("cls", link.of("status_report")[1])

    def test_set_sends_set_config_and_forwards_one_reply(self):
        fl, link, ui, mgr = make()
        self.assertTrue(fl.set(mgr, A, {"nk": "BLUE1", "co": ""}))
        self.assertEqual(mgr.sent, [(A, {"type": "set_config", "mac": A, "cls": fleet.HOST_ID,
                                         "nk": "BLUE1", "co": ""})])
        self.assertEqual(mgr._peers, {})
        fl.on_msg({"type": "status_report", "kind": "wand"}, B)   # not asked: dropped
        fl.on_msg({"type": "status_report", "kind": "wand", "nk": "BLUE1"}, A.lower())
        fl.on_msg({"type": "status_report", "kind": "wand"}, A)   # only one forwarded
        self.assertEqual([o["mac"] for o in link.of("status_report")], [A.lower()])

    def test_set_nack_and_bad_mac(self):
        fl, link, ui, mgr = make(nack=(A,))
        self.assertFalse(fl.set(mgr, A, {"nk": "X"}))
        self.assertFalse(fl.set(mgr, "nonsense", {"nk": "X"}))
        self.assertEqual(mgr._peers, {})

    def test_start_unicasts_each_with_cls(self):
        fl, link, ui, mgr = make(nack=(B,))
        self.assertEqual(fl.start(mgr, "tag", [A, B, C]), [A, C])
        self.assertEqual([s[0] for s in mgr.sent], [A, B, C])
        self.assertEqual(mgr.sent[0][1], {"type": "start_game", "name": "tag",
                                          "cls": fleet.HOST_ID})
        self.assertEqual(mgr._peers, {})

    def test_stop_unicasts_each_with_cls(self):
        fl, link, ui, mgr = make(nack=(B,))
        self.assertEqual(fl.stop(mgr, [A, B, C]), [A, C])
        self.assertEqual([s[0] for s in mgr.sent], [A, B, C])
        self.assertEqual(mgr.sent[0][1], {"type": "stop", "cls": fleet.HOST_ID})


class Distribute(unittest.TestCase):
    @unittest.skipIf(os.environ.get("FLEET_DIR"), "per-device replace is Dial-only")
    def test_replace_per_device(self):
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A, B, C], {A: "x", "aa0000000002": "y"})
        for _ in range(3):
            fl.step()
            NOW[0] += fleet.STAGGER_MS
        msgs = {s[0]: s[1] for s in mgr.sent if s[0] != "bc"}
        self.assertEqual(msgs[A]["replace"], "x")
        self.assertEqual(msgs[B]["replace"], "y")        # matched case/colon-free
        self.assertNotIn("replace", msgs[C])

    def test_replace_string_for_all(self):
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A], "x")
        fl.step()
        self.assertEqual([s for s in mgr.sent if s[0] != "bc"][0][1]["replace"], "x")

    def test_staggered_and_capped(self):
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A, B, C, D])
        pushes = lambda: [s for s in mgr.sent if s[0] != "bc"]
        fl.step()
        self.assertEqual(len(pushes()), 1)
        fl.step()                                    # inside STAGGER_MS
        self.assertEqual(len(pushes()), 1)
        for _ in range(3):
            NOW[0] += fleet.STAGGER_MS
            fl.step()
        self.assertEqual(len(pushes()), fleet.MAX_INFLIGHT)   # D waits on the cap
        fl.on_pull({"mac": A, "ok": True, "why": ""})
        NOW[0] += fleet.STAGGER_MS
        fl.step()
        self.assertEqual(len(pushes()), 4)
        self.assertEqual(pushes()[0][1]["type"], "code_push")
        self.assertEqual(pushes()[0][1]["host"], fleet.HOST_ID)
        self.assertEqual(mgr._peers, {})             # temp peers removed

    def test_progress_timeout_nack_and_done(self):
        fl, link, ui, mgr = make(nack=(C,))
        fl.distribute(mgr, "g", [A, B, C])
        for _ in range(3):
            fl.step()
            NOW[0] += fleet.STAGGER_MS
        fl.on_pull({"mac": A.lower(), "ok": True, "why": ""})   # case-insensitive
        fl.on_pull({"mac": "FF:00:00:00:00:00", "ok": True})     # not ours
        NOW[0] += fleet.PUSH_TIMEOUT_MS
        fl.step()                                                # B times out
        final = [p for p in link.of("dist_progress") if p["ok"] is not None]
        self.assertEqual([(p["mac"], p["ok"], p["why"]) for p in final],
                         [(C, False, "no_ack"), (A, True, None), (B, False, "timeout")])
        self.assertEqual(link.of("dist_done"), [{"type": "dist_done", "done": 3,
                                                  "total": 3, "ok": 1}])
        self.assertFalse(fl.busy)
        self.assertEqual(ui.progress[-1], (3, 3))
        NOW[0] += fleet.PROGRESS_HOLD_MS
        fl.step()
        self.assertEqual(ui.progress[-1], (0, 0))

    def test_refused_no_file_fails_at_once(self):
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A, B])
        for _ in range(2):
            fl.step()
            NOW[0] += fleet.STAGGER_MS
        fl.on_refused(B, "other")                 # another game: ignored
        fl.on_refused("FF:00:00:00:00:00", "g")   # not ours
        fl.on_refused(A.lower(), "g")
        final = [p for p in link.of("dist_progress") if p["ok"] is not None]
        self.assertEqual([(p["mac"], p["ok"], p["why"]) for p in final],
                         [(A, False, "no_file")])
        self.assertTrue(fl.busy)                  # B still in flight

    def test_cancel(self):
        fl, link, ui, mgr = make()
        fl.distribute(mgr, "g", [A, B])
        fl.step()
        fl.cancel("radio_off")
        whys = [p["why"] for p in link.of("dist_progress") if p["ok"] is not None]
        self.assertEqual(whys, ["radio_off", "radio_off"])
        self.assertEqual(len(link.of("dist_done")), 1)


def _server_method(name):
    """One method of bdial_server.py, compiled alone (the module needs the
    Dial's hardware to import)."""
    import ast
    path = os.path.join(BD, "bdial_server.py")
    tree = ast.parse(open(path).read())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            ns = {}
            exec(compile(ast.Module([node], []), path, "exec"), ns)
            return ns[name]
    raise AssertionError(name + " missing from bdial_server.py")


@unittest.skipUnless(os.path.exists(os.path.join(BD, "bdial_server.py")), "Dial only")
class CardExitTest(unittest.TestCase):
    """card.exit (known issue 2026-12-02): leave a card screen for home
    with the reader field off and the radio back, and say so."""

    def _srv(self, mode, waiting=False):
        log = []

        class St:
            pass
        st = St()
        st.mode = mode
        st._field = mode != "home"
        st._wait_until = 5 if waiting else None

        def go_home():
            log.append("home")
            st.mode = "home"
            st._field = False
        st.go_home = go_home

        class Code:
            is_on = False
        srv = types.SimpleNamespace(st=st, code=Code(), link=FakeLink())

        def serve():
            # The power rule _serve() keeps: no radio while the field is on.
            if not st._field:
                srv.code.is_on = True
            log.append("serve")
        srv._serve = serve
        return srv, log

    def test_registered(self):
        src = open(os.path.join(BD, "bdial_server.py")).read()
        self.assertIn('"card.exit": self.do_card_exit,', src)

    def test_from_read_card_goes_home_radio_on(self):
        srv, log = self._srv("read")
        _server_method("do_card_exit")(srv, {}, 3)
        self.assertEqual(log, ["home", "serve"])      # field off before radio
        self.assertEqual(srv.st.mode, "home")
        self.assertFalse(srv.st._field)
        r = srv.link.out[-1]
        self.assertEqual((r["type"], r["id"], r["cmd"], r["radio"]),
                         ("ok", 3, "card.exit", True))

    def test_held_result_cleared(self):
        srv, log = self._srv("scan", waiting=True)
        _server_method("do_card_exit")(srv, {}, 4)
        self.assertIsNone(srv.st._wait_until)
        self.assertEqual(srv.st.mode, "home")

    def test_at_home_is_a_noop_ok(self):
        srv, log = self._srv("home")
        _server_method("do_card_exit")(srv, {}, 5)
        self.assertEqual(log, ["serve"])
        self.assertEqual(srv.link.out[-1]["type"], "ok")

    def test_not_serving_reply_unchanged(self):
        src = open(os.path.join(BD, "bdial_server.py")).read()
        self.assertIn('"code": "not_serving"', src)


if __name__ == "__main__":
    unittest.main()
