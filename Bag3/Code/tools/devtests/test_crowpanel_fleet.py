"""test_crowpanel_fleet.py -- host tests for the CrowPanel's fleet messages (CPython, no hardware).

    python3 Bag3/Code/tools/devtests/test_crowpanel_fleet.py

Lives here and not in CrowPanel5_Display/ because the Flasher uploads every .py in that folder.
"""

import os
import sys
import time
import types
import unittest

CP = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "..", "..", "Experiments", "CrowPanel5_Display")
sys.path.insert(0, CP)


def fake(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name] = m


fake("machine", unique_id=lambda: b"\x01\x02\x03\x04\x00\x4c")
for n in ("beep", "card_writer", "library", "nfc", "roster", "store"):
    fake(n)
fake("ui_kit", cur=None, go=lambda *a, **k: None, home=lambda: None, DOT=" ", toast=lambda s: None)

NOW = [1000]
time.sleep_ms = lambda ms: None
time.ticks_ms = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b

import code_link                                # noqa: E402
import host                                     # noqa: E402
import panel                                    # noqa: E402

A, B, C = "AA:00:00:00:00:01", "AA:00:00:00:00:02", "AA:00:00:00:00:03"
CLS = "004c"


class FakeMgr(code_link.NativeManager):
    """The panel's own manager (real address parsing); only the radio send is faked."""

    def __init__(self, nack=()):
        super().__init__()
        self._active = True
        self.sent = []
        self.nack = nack

    def broadcast(self, msg):
        self.sent.append(("bc", msg))

    def send_to(self, mac, msg):
        self.sent.append((mac, msg))
        return mac not in self.nack


class FakeRoster:
    d = {}

    def touch(self, mac, data=None):
        return {"mac": mac}

    def is_wand(self, e):
        return True

    def macs(self):
        return [A, B]


def make(nack=(), radio=True):
    P = panel.Panel.__new__(panel.Panel)
    out = []
    P.link = types.SimpleNamespace(send=out.append)
    P.code = types.SimpleNamespace(mgr=FakeMgr(nack))
    P.code.mgr._active = radio
    P.radio_up = lambda: radio
    P.need_radio = lambda: radio
    P.nfc_on = False
    P.nfc_leave = lambda: None
    P._added = []
    P._call = None
    P.fleet = None
    P.dist = None
    P.playing = {}
    P.sent = {}
    P.logs = {}
    P.feed = []
    P.happening = ""
    P.roster = FakeRoster()
    P.lib = types.SimpleNamespace(get=lambda slug: None)
    P.target = {"kind": "all", "name": "Everyone", "macs": None}
    P.host = host.Host(P)
    return P, out


class Commands(unittest.TestCase):
    def test_start(self):
        P, out = make(nack=(B,))
        P.on_command({"cmd": "fleet.start", "id": 4, "slug": "tag", "macs": [A, B, C]})
        self.assertEqual(P.mgr.sent, [(m, {"type": "start_game", "name": "tag", "cls": CLS})
                                      for m in (A, B, C)])
        self.assertEqual(out[-1], {"type": "ok", "id": 4, "cmd": "fleet.start", "slug": "tag",
                                   "total": 3, "acked": [A, C]})
        self.assertEqual(P.playing, {A: "tag", C: "tag"})

    def test_stop(self):
        P, out = make(nack=(B,))
        P.playing = {A: "tag", B: "tag"}
        P.on_command({"cmd": "fleet.stop", "id": 5, "macs": [A, B]})
        self.assertEqual(P.mgr.sent, [(m, {"type": "stop", "cls": CLS}) for m in (A, B)])
        self.assertEqual(out[-1], {"type": "ok", "id": 5, "cmd": "fleet.stop",
                                   "total": 2, "acked": [A]})
        self.assertEqual(P.playing, {B: "tag"})

    def test_errors(self):
        for cmd, code in (({"cmd": "fleet.start", "macs": [A]}, "unknown_slug"),
                          ({"cmd": "fleet.start", "slug": "tag"}, "no_macs"),
                          ({"cmd": "fleet.stop", "macs": []}, "no_macs")):
            P, out = make()
            P.on_command(cmd)
            self.assertEqual((out[-1]["type"], out[-1]["code"]), ("error", code))
            self.assertEqual(P.mgr.sent, [])
        for cmd in ({"cmd": "fleet.start", "slug": "tag", "macs": [A]},
                    {"cmd": "fleet.stop", "macs": [A]}):
            P, out = make(radio=False)
            P.on_command(cmd)
            self.assertEqual(out[-1]["code"], "not_serving")

    def test_bad_address_is_not_acked(self):
        P, out = make()
        P.on_command({"cmd": "fleet.start", "slug": "tag", "macs": ["nonsense", None, A]})
        self.assertEqual(out[-1]["acked"], [A])


class Classroom(unittest.TestCase):
    """Every message that acts on a device carries this panel's label."""

    def test_find(self):
        P, out = make()
        P.on_command({"cmd": "fleet.find", "mac": A})
        self.assertTrue(P.mgr.sent)
        for _, msg in P.mgr.sent:
            self.assertEqual(msg, {"type": "find_device", "mac": A, "cls": CLS})

    def test_send_then_start(self):
        P, out = make()
        P.dist = {"slug": "tag", "state": {}}
        fl = P.get_fleet()
        fl.distribute(P.mgr, "tag", [A])
        fl.step()
        fl.on_pull({"mac": A, "ok": True})
        self.assertEqual([m["type"] for _, m in P.mgr.sent], ["code_push", "start_game"])
        for _, msg in P.mgr.sent:
            self.assertEqual(msg["cls"], CLS)

    def test_own_screen_start_and_stop(self):
        for macs in (None, [A]):        # Everyone (broadcast), then one device
            P, out = make()
            P.target["macs"] = macs
            P.start_game("tag")
            P.stop()
            self.assertEqual({m["type"] for _, m in P.mgr.sent}, {"start_game", "stop"})
            for _, msg in P.mgr.sent:
                self.assertEqual(msg["cls"], CLS)

    def test_scan_stays_unlabelled(self):
        P, out = make()
        P.get_fleet().scan(P.mgr)
        self.assertEqual(P.mgr.sent[0], ("bc", {"type": "status_poll"}))

    def test_status_report_fields(self):
        P, out = make()
        P.get_fleet().scan(P.mgr)
        new = {"cls": "7a3f", "nk": "BLUE1", "sh": "STAR", "co": "BLUE", "r": "tag", "v": "3.1"}
        P.on_msg(dict(new, type="status_report", kind="wand", battery=80, rssi=-50, junk=1), A)
        for f in new:
            self.assertEqual(out[-1][f], new[f])
        self.assertNotIn("junk", out[-1])
        P.on_msg({"type": "status_report", "kind": "wand"}, B)      # old firmware
        self.assertNotIn("cls", out[-1])


if __name__ == "__main__":
    unittest.main()
