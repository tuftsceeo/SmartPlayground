"""Off-device check of the Box's tags.games / tags.write / tags.cancel, the
fleet.set gm pass-through and the over-16-letter slug refusal. Fake link,
reader and card writer; this does NOT touch a Box.

Run from anywhere:  python3 BBoxFirmware/tools/test_box_tags.py
"""
import sys, types, os

BB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BB)
for name in ("M5", "machine", "network", "espnow"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["M5"].Lcd = types.SimpleNamespace()
sys.modules["M5"].Speaker = types.SimpleNamespace()
sys.modules["machine"].unique_id = lambda: b"\x01\x02\x03\x04\x05\x06"
import time as _t
_t.ticks_ms = lambda: int(_t.time() * 1000)
_t.sleep_ms = lambda ms: None
_t.ticks_diff = lambda a, b: a - b
_t.ticks_add = lambda a, b: a + b

import bbox_server as BS

fail = 0
def check(label, got, want=True):
    global fail
    ok = got == want
    fail += not ok
    print("%s %s%s" % ("ok  " if ok else "FAIL", label, "" if ok else " -- got %r" % (got,)))


class FakeCode:
    def __init__(self):
        self.is_on = False
        self.sender = types.SimpleNamespace(last_refused=None)
        self.mgr = None
    def set_game(self, slug): pass
    def radio_on(self):
        assert not srv._nfc_field_on, "radio_on with the field on"
        self.is_on = True
        return True
    def radio_off(self): self.is_on = False
    def poll(self, on_event=None, on_msg=None): pass


class FakeNfc:
    def __init__(self): self.cards = []
    def antenna_on(self):
        assert not srv.code.is_on, "field on with the radio on"
    def antenna_off(self): pass
    def stop_crypto1(self): pass
    def antenna_is_on(self): return True
    def crypto_on(self): return False
    def detect_tag(self, timeout=0):
        return self.cards.pop(0) if self.cards else None


class FakeUI:
    def __init__(self): self.calls = []
    def __getattr__(self, n):
        return lambda *a, **k: self.calls.append((n,) + a)


class FakeLink:
    def __init__(self): self.sent = []
    def send(self, o): self.sent.append(o)


STORE = {}
FAIL = [False]
BS.existing_text = lambda nfc, t: STORE.get(t["uid_hex"])
def _write(nfc, t, text):
    if FAIL[0]:
        return False
    STORE[t["uid_hex"]] = text
    return True
BS.write_text = _write
sys.modules["stats_log"] = types.SimpleNamespace(record_tag=lambda l: None)

srv = BS.BboxServer.__new__(BS.BboxServer)
srv.ui = FakeUI()
srv.link = FakeLink()
srv.code = FakeCode()
srv.nfc = FakeNfc()
srv._buttons = types.SimpleNamespace(clear=lambda: None, b1_down=lambda: False)
srv._nfc_field_on = False
srv._nfc_fail_count = 0
srv._share_retry_at = 0
srv._reader_last_uid = None
srv.linked = True
srv._written = {}
srv._pulls = {}
srv.fleet = None
srv._tags = None
srv._remote = None
srv.handlers = {"tags.games": srv.do_tags, "tags.write": srv.do_tags,
                "tags.cancel": srv.do_tags, "fleet.set": srv.do_fleet_set,
                "fleet.distribute": srv.do_fleet_distribute}
srv._index = {"my_jump": {"name": "My Jump", "tags": ["jump"]}}
srv._active = "my_jump"
srv._groups = []
srv._entries = []
srv._cursor = 0
srv._group_cursor = 0
srv._rebuild_entries()
srv._mode = BS.MODE_WRITE
srv._write_state = BS.W_MENU
srv._serve()


def cmd(name, **kw):
    kw["cmd"] = name
    kw["id"] = 5
    srv.dispatch(kw)
    return [m for m in srv.link.sent if m.get("id") == 5][-1]


def events():
    return [(m["state"], m.get("why")) for m in srv.link.sent if m["type"] == "tag_write"]


def tag(uid):
    return {"uid_hex": uid, "sak": 0, "tag_type": "NTAG"}


r = cmd("tags.games")
check("games: mode write", r["mode"], "write")
import builtin_games
check("games: slugs", [g["slug"] for g in r["games"]],
      ["my_jump"] + [b[0] for b in builtin_games.GAMES] + ["utility"])
check("games: built-in Cooking rows", [t["label"] for t in r["games"][2]["tags"]],
      ["Play", "tomato", "milk", "cheese", "flour", "egg", "butter", "sugar"])
check("games: Code row pinned", r["games"][0]["tags"][0],
      {"label": "Code", "text": "getcode:my_jump@" + BS.HOST_ID})
check("games: utility rows", [t["label"] for t in r["games"][-1]["tags"]],
      ["stop", "battery", "claim"])

code = r["games"][0]["tags"][0]
srv.link.sent = []
r = cmd("tags.write", label="Code", text=code["text"])
check("write: ok", r["type"], "ok")
check("write: field on, radio off", (srv._nfc_field_on, srv.code.is_on), (True, False))
check("write: screen", srv.ui.calls[-1], ("_status", "Tap a tag", "Code", "Tap Tag Now"))
srv.nfc.cards.append(tag("AA"))
srv._scan_step()
check("write: pinned once, not twice", STORE["AA"], code["text"])
check("write: events", events(), [("waiting", None), ("written", None)])
srv._serve()
check("write: radio back after", srv.code.is_on)

srv.link.sent = []
FAIL[0] = True
cmd("tags.write", label="stop", text="stop")
srv.nfc.cards.append(tag("BB"))
srv._scan_step()
check("fail: reported, re-armed", (events()[-1], srv._write_state),
      (("failed", "write_failed"), BS.W_SCAN))
FAIL[0] = False
srv.nfc.cards.append(tag("BB"))
srv._scan_step()
check("fail then retry: written", (events()[-1], STORE["BB"]), (("written", None), "stop"))

srv.link.sent = []
cmd("tags.write", label="claim", text="claim@" + BS.HOST_ID)
r = cmd("tags.cancel")
check("cancel: ok", r["type"], "ok")
check("cancel: menu, field off", (srv._write_state, srv._nfc_field_on), (BS.W_MENU, False))
srv._serve()
check("cancel: radio serves", srv.code.is_on)
check("cancel: no further events", events(), [("waiting", None)])

check("bad text", cmd("tags.write", text="")["code"], "bad_text")

# IDLE (no games): tags.write takes WRITE so the reader is polled; cancel drops back.
srv._index = {}
srv._rebuild_entries()
srv._mode = BS.MODE_IDLE
cmd("tags.write", label="stop", text="stop")
check("idle: write switches to WRITE", srv._mode, BS.MODE_WRITE)
cmd("tags.cancel")
check("idle: cancel back to IDLE", srv._mode, BS.MODE_IDLE)
srv._serve()

# fleet.set gm and the long-slug refusal (fleet.py).
import fleet
sent = []
fleet.Fleet._send_one = lambda fl, mac, msg: sent.append(msg) or True
r = cmd("fleet.set", mac="AA:00:00:00:00:01", gm=["my_jump"])
check("gm passes", (r["type"], sent[-1].get("gm")), ("ok", ["my_jump"]))
check("gm over 8 refused", cmd("fleet.set", mac="AA:00:00:00:00:01", gm=["a"] * 9)["code"], "bad_gm")
check("gm slug over 16 refused", cmd("fleet.set", mac="AA:00:00:00:00:01", gm=["x" * 17])["code"], "bad_gm")
srv._index = {"x" * 17: {"name": "Long"}}
check("distribute long slug refused",
      cmd("fleet.distribute", slug="x" * 17, macs=["AA:00:00:00:00:01"])["code"], "slug_too_long")

print("DONE" if not fail else "%d FAILED" % fail)
sys.exit(1 if fail else 0)
