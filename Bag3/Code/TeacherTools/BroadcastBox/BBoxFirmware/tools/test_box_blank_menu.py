"""Requirement: a Box with no game loaded still offers the menu.

With no payload the teacher can reach the Utilities group and a built-in
wand game's cards, and start writing one, using only the two buttons.
Hardware is stubbed; this does NOT touch a device. Exits non-zero on failure.

Run from anywhere:  python3 BBoxFirmware/tools/test_box_blank_menu.py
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
import builtin_games


class FakeUI:
    def __init__(self): self.screen = None
    def __getattr__(self, n):
        def f(*a, **k):
            if n.startswith("paint_"):
                self.screen = (n, a)
        return f


class FakeButtons:
    def __init__(self): self.a = False; self.b = False
    def b1_down(self): return self.a
    def b2_pressed(self):
        b, self.b = self.b, False
        return b
    def clear(self): pass


srv = BS.BboxServer.__new__(BS.BboxServer)
srv.ui = FakeUI()
srv._buttons = FakeButtons()
srv._b1_was_down = False
srv._written = {}
srv._mode = BS.MODE_IDLE
srv._write_state = BS.W_MENU
srv._cursor = srv._group_cursor = 0
srv._groups, srv._entries = [], []
srv._reader_last_uid = None
srv.nfc = None
srv._remote = None
srv._nfc_field_on = False
srv._pulls = {}
srv._active = None
srv._index = {}                 # blank Box: no game loaded
srv._rebuild_entries()
for k in ("_nfc_field", "_clear_reader", "_scan_step", "_tag_event"):
    setattr(srv, k, lambda *a, **kw: None)

fail = 0
def check(ok, msg):
    global fail
    print(("ok   " if ok else "FAIL ") + msg)
    fail += not ok

def press_a():
    srv._buttons.a = True; srv._poll_write()
    srv._buttons.a = False; srv._poll_write()

def press_b():
    srv._buttons.b = True; srv._poll_write()

def open_group(title):
    for _ in range(len(srv._entries)):
        if srv._entries[srv._cursor] == title:
            press_a()
            return True
        press_b()
    return False

check(not srv._payload_ready(), "no payload loaded")
srv._repaint()
check(srv.ui.screen[0] == "paint_tag_list", "blank Box paints the menu, not an idle screen")

check(open_group(BS.UTILITY_GROUP), "Utilities reachable by buttons")
rows = srv._group_rows()
for t in list(BS.UTILITY_TAGS) + [BS.READ_ENTRY, BS.SPLAT_ENTRY]:
    check(t in rows, "Utilities offers %s" % t)
check(srv.ui.screen[0] == "paint_tag_group", "Utilities group is painted")
srv._group_cursor = rows.index(BS.BACK_ENTRY)
press_a()
check(srv._write_state == BS.W_MENU, "back returns to the menu")

slug, name, tags = builtin_games.GAMES[0]
check(open_group(name), "built-in game %s reachable" % name)
rows = srv._group_rows()
check(all(t in rows for t in tags), "%s offers all its cards" % name)
srv._group_cursor = rows.index(tags[0]) if tags else 0
press_a()
check(srv._write_state == BS.W_SCAN, "picking a card starts a write")
check(srv._mode == BS.MODE_IDLE, "reported mode unchanged (still IDLE)")

print("DONE" if not fail else "%d FAILED" % fail)
sys.exit(1 if fail else 0)
