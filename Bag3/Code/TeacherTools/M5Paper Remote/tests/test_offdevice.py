"""Off-device check for the M5Paper remote (CPython, fake radio and fake M5).

Run from anywhere:  python3 "Bag3/Code/TeacherTools/M5Paper Remote/tests/test_offdevice.py"
Not copied to the device.
"""

import json
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

# --- MicroPython time shims ---------------------------------------------
_clock = [0]
time.ticks_ms = lambda: _clock[0]
time.ticks_add = lambda a, b: a + b
time.ticks_diff = lambda a, b: a - b
time.sleep_ms = lambda ms: _clock.__setitem__(0, _clock[0] + ms)

OWN_MAC = b"\x24\x0a\xc4\x11\x22\x34"
OWN_MAC_STR = "24:0A:C4:11:22:34"
POLLER = b"\xaa\xbb\xcc\xdd\xee\x01"


# --- fake radio ---------------------------------------------------------
class FakeWLAN:
    def __init__(self, *a):
        self._a = False

    def active(self, v=None):
        if v is None:
            return self._a
        self._a = v

    def disconnect(self):
        pass

    def config(self, *a, **k):
        if a and a[0] == "mac":
            return OWN_MAC


class FakeESPNow:
    inbox = []
    sent = []

    def __init__(self):
        self.peers_table = {POLLER: [-60, 0]}

    def active(self, v=None):
        return True

    def add_peer(self, m):
        pass

    def send(self, mac, msg, sync=True):
        FakeESPNow.sent.append((mac, msg))

    def irecv(self, t=0):
        if FakeESPNow.inbox:
            return FakeESPNow.inbox.pop(0)
        return None, None


network = types.ModuleType("network")
network.WLAN = FakeWLAN
network.STA_IF = 0
espnow = types.ModuleType("espnow")
espnow.ESPNow = FakeESPNow
machine = types.ModuleType("machine")


class Pin:
    OUT = IN = 0

    def __init__(self, *a, **k):
        pass

    def value(self, *a):
        return 1


machine.Pin = Pin


# --- fake M5: every attribute/call is a no-op ---------------------------
class _Any:
    def __getattr__(self, n):
        return _Any()

    def __call__(self, *a, **k):
        return None


M5 = types.ModuleType("M5")
M5.Lcd = _Any()
M5.Power = _Any()
M5.Touch = _Any()
M5.begin = lambda: None
M5.__all__ = []
for name, mod in (("network", network), ("espnow", espnow), ("machine", machine), ("M5", M5)):
    sys.modules[name] = mod

import espnow_manager as em  # noqa: E402
import remote_games  # noqa: E402
from ui import RemoteUI  # noqa: E402
from config import build_commands, DEFAULT_ENABLED_IDS  # noqa: E402

tmp = tempfile.mkdtemp()
remote_games.PATH = os.path.join(tmp, "remote_games.json")
remote_games.TMP = remote_games.PATH + ".tmp"

failures = []


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        failures.append(what)


import main  # noqa: E402

drain = main._drain_status_reports


def reports():
    out = []
    for mac, msg in FakeESPNow.sent:
        d = json.loads(msg)
        if d.get("type") == "status_report":
            out.append((mac, msg, d))
    return out


enow = em.ESPNowManager()
enow.init()
ui = RemoteUI(OWN_MAC_STR, build_commands(DEFAULT_ENABLED_IDS))
ui.pushed = remote_games.load()
check(ui.pushed == [], "no file -> no pushed games")
enow.status_extra = remote_games.status_extra
enow.set_status_provider(lambda: 87, kind=remote_games.KIND)

# 1. status_poll from a controller, with a cls that is not ours -> still answered.
FakeESPNow.inbox.append((POLLER, json.dumps({"type": "status_poll", "cls": "OTHER"}).encode()))
for _ in range(40):
    drain(enow, ui)
    time.sleep_ms(100)
r = reports()
check(len(r) == 2, "status_poll answered twice (%d)" % len(r))
mac, msg, d = r[0]
check(mac == em.BROADCAST_MAC, "reply is broadcast")
check(d.get("kind") == "paper_remote", "kind paper_remote")
check(d.get("v") == remote_games.REMOTE_VERSION, "v present")
check(d.get("battery") == 87 and d.get("rssi") == -60, "battery + rssi")
check("cls" not in d, "no cls in reply")
check(len(msg) < 240, "reply under 240 bytes (%d)" % len(msg))
FakeESPNow.sent.clear()

# 2. set_config for another MAC -> ignored.
FakeESPNow.inbox.append((POLLER, json.dumps({"type": "set_config", "mac": "11:11:11:11:11:11", "cls": "X", "gm": ["a"]}).encode()))
drain(enow, ui)
check(ui.pushed == [] and not reports(), "set_config for other MAC ignored")

# 3. set_config gm for us (any cls, lowercase mac, no colons) -> stored, buttons, one reply.
gm = ["goalrace", "bad slug!", "x" * 17, 5, "goalrace", "a1", "b2", "c3", "d4", "e5", "f6", "g7", "h8"]
FakeESPNow.inbox.append((POLLER, json.dumps({"type": "set_config", "mac": OWN_MAC_STR.replace(":", "").lower(), "cls": "ROOM9", "gm": gm, "nk": "ZZ"}).encode()))
drain(enow, ui)
want = ["goalrace", "a1", "b2", "c3", "d4", "e5", "f6", "g7"]
check(ui.pushed == want, "gm cleaned: max 8, <=16 chars, no dupes/junk %r" % ui.pushed)
check(json.load(open(remote_games.PATH)) == want, "stored in remote_games.json")
check(not os.path.exists(remote_games.TMP), "temp file renamed away")
check(len(reports()) == 1, "one status_report after set_config")
game_btns = [b for b in ui.buttons if b.kind == "game"]
ids = [b.button_id for b in game_btns]
check(ids[-8:] == want, "pushed buttons after existing game buttons")
check(len(game_btns) == len(DEFAULT_ENABLED_IDS) + 8, "one button per pushed name")
check(all(b.y + b.h <= ui._battery_y for b in game_btns), "buttons fit above Status button")
FakeESPNow.sent.clear()

# 4. A press broadcasts start_game with no cls.
btn = [b for b in game_btns if b.button_id == "goalrace"][0]
check(ui.on_touch(btn.x + 2, btn.y + 2) is btn, "touch hits pushed button")
main._dispatch(enow, btn)
check(len(FakeESPNow.sent) == 2 and all(
    m == em.BROADCAST_MAC and json.loads(x) == {"type": "start_game", "name": "goalrace"}
    for m, x in FakeESPNow.sent), "press -> start_game broadcast (x2), no cls")
FakeESPNow.sent.clear()

# 5. set_config without gm (e.g. nk only) -> list unchanged; gm [] clears.
FakeESPNow.inbox.append((POLLER, json.dumps({"type": "set_config", "mac": OWN_MAC_STR, "nk": "A"}).encode()))
drain(enow, ui)
check(ui.pushed == want, "set_config without gm leaves list")
check(remote_games.load() == want, "reload after boot gives same list")
FakeESPNow.inbox.append((POLLER, json.dumps({"type": "set_config", "mac": OWN_MAC_STR, "gm": []}).encode()))
drain(enow, ui)
check(ui.pushed == [] and remote_games.load() == [], "gm [] clears")

# 6. Settings pages: every game reachable once, in-screen, toggles survive paging.
import config  # noqa: E402
import ui as ui_mod  # noqa: E402


def settings_pages(u):
    u.open_settings()
    seen = []
    for p in range(u._settings_pages):
        u._settings_page = p
        u.paint_settings()
        seen.append([r["id"] for r in u._settings_rows])
    u._settings_page = 0
    u.paint_settings()
    return seen


def in_screen(x, y, w, h):
    return x >= 0 and y >= 0 and x + w <= config.SCREEN_W and y + h <= config.SCREEN_H


real_games = list(config.ALL_GAMES)
for n in (len(real_games), 40):
    games = (real_games + [{"id": "g%d" % i, "label": "G%d" % i} for i in range(n)])[:n]
    config.ALL_GAMES[:] = games
    ui_mod.ALL_GAMES[:] = games
    su = RemoteUI(OWN_MAC_STR, build_commands(DEFAULT_ENABLED_IDS))
    pages = settings_pages(su)
    flat = [g for p in pages for g in p]
    check(sorted(flat) == sorted(g["id"] for g in games) and len(flat) == len(set(flat)),
          "%d games: each on exactly one page (%d pages)" % (n, len(pages)))
    ok = True
    for p in range(len(pages)):
        su.page_settings(p - su._settings_page)
        for r in su._settings_rows:
            ok = ok and in_screen(r["x"], r["y"], r["w"], r["h"]) and r["h"] >= 48
            ok = ok and r["y"] + r["h"] <= su._save_y
        if su._settings_pages > 1:
            for rect in (su._settings_prev_rect, su._settings_next_rect):
                ok = ok and in_screen(*rect)
                ok = ok and all(not (r["y"] < rect[1] + rect[3] and rect[1] < r["y"] + r["h"])
                                for r in su._settings_rows)
    check(ok, "%d games: rows and arrows on screen, no overlap" % n)
    if n == 40:
        check(len(pages) > 1, "40 games -> multiple pages")
        su.page_settings(0 - su._settings_page)
        px, py, pw, ph = su._settings_next_rect
        su.on_touch(px + 1, py + 1)
        check(su._settings_page == 1, "> arrow goes to page 2")
        row = su._settings_rows[0]
        was = row["id"] in su._settings_enabled
        su._toggle_settings_row(row["id"])
        su.page_settings(-1)
        su.page_settings(1)
        check((row["id"] in su._settings_enabled) != was, "page-2 toggle survives paging")
        saved = {}
        orig = ui_mod.save_enabled_ids
        ui_mod.save_enabled_ids = lambda ids: saved.setdefault("ids", set(ids))
        su._save_settings()
        ui_mod.save_enabled_ids = orig
        check(saved.get("ids") == set(c["id"] for c in su.commands) and row["id"] in saved["ids"],
              "Save writes the full enabled set")
config.ALL_GAMES[:] = real_games
ui_mod.ALL_GAMES[:] = real_games
check(any(g == "splat_piano" for p in settings_pages(RemoteUI(OWN_MAC_STR, build_commands(DEFAULT_ENABLED_IDS))) for g in p),
      "Splat Piano reachable in settings")

print("\n%d failure(s)" % len(failures))
sys.exit(1 if failures else 0)
