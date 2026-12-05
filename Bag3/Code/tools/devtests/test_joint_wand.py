"""Joint plan phase 1, Wand Module side, booted under the stubs.

Plan: docs_and_design/2026-12-01-joint-plan.md sections 1-6 and the
splat_join send (8); messages: docs_and_design/2026-12-joint/message-format.md.
The real main.py idle loop runs with a scripted NFC reader (wandboot.py) on
wandsim's fake radio; a second fake radio plays the controller.

Covers: claim tag; set_config only with a matching cls; the cls receive rule
(claimed, unassigned, other controller, unlabelled, splat_join exempt);
status_report fields and size; Find Me relaunching the interrupted game and
ignoring repeat copies; CLASS_ONLY labelling; start card for a game not
installed; splat_join from idle and from inside a game; device_cfg imported
only after the radio; the pre-joint-plan espnow_manager.py (staging branch)
still classifying the new controller messages as before.

Run: python3 test_joint_wand.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wandboot  # noqa: E402
import wandsim  # noqa: E402
from wandboot import MY_MAC, boot  # noqa: E402

check = wandsim.Checker()
CTL = "DC:DA:0C:00:7A:3F"
NONE = [None]


def device_file():
    if not os.path.exists(wandboot.DEVICE):
        return None
    with open(wandboot.DEVICE) as f:
        return json.load(f)


def mine(b, typ):
    """Frames this wand sent, of message type typ."""
    return [x for x in b.bus.sent(src=MY_MAC, typ=typ) if x[2] == "*" or x[4] != "dropped"]


def calls():
    return list(wandsim.CALLS)


LOOP = '''
import time, wandsim
def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    wandsim.CALLS.append("loop:start")
    end = time.ticks_add(time.ticks_ms(), 8000)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        mt, d, m = enow.poll()
        if mt in ("stop", "start_game"):
            wandsim.CALLS.append("loop:exit:" + mt)
            return
        time.sleep_ms(20)
    wandsim.CALLS.append("loop:end")
'''


def controller(b, script):
    """A controller radio running script(w) once the idle loop is up."""
    w = wandsim.Wand(b.sim, b.bus, CTL)
    w.enow.add_peer(MY_MAC)

    def run():
        while not wandboot.FakeReader.timeouts:
            time.sleep_ms(50)
        script(w)
    b.sim.spawn("ctl", run, w)


def wait_for(name):
    while name not in wandsim.CALLS:
        time.sleep_ms(10)


def three(w, msg):
    for i in range(3):
        if i:
            time.sleep_ms(60)
        w.enow.broadcast(msg)


# ── Claim tag (section 1) ──
b = boot(cards=NONE * 2 + ["claim@7a3f"] + NONE * 2, strict=True, fast=True)
check("claim tag: /device.json holds cls", device_file() == {"cls": "7a3f"}, str(device_file()))
check("...the radio filter uses it at once", b.wand.enow.cls == "7a3f")
check("...success sound", "play:success" in b.wand.buz.names(), str(b.wand.buz.names()))
check("...device_cfg imported only after the radio (enow.init)",
      "import:device_cfg" in b.order and b.order.index("enow.init") < b.order.index("import:device_cfg"),
      str(b.order[:4]))
b = boot(cards=NONE * 2 + ["claim@aaaa"] + NONE * 2, strict=True, fast=True,
         device={"cls": "7a3f", "nk": "BLUE1", "co": "BLUE"})
check("a new claim replaces cls only", device_file() == {"cls": "aaaa", "nk": "BLUE1", "co": "BLUE"},
      str(device_file()))

# ── set_config (section 2) ──
SET = {"type": "set_config", "mac": MY_MAC, "cls": "7a3f", "nk": "BLUE1", "sh": "STAR", "co": "BLUE"}


def send_set(msg):
    return lambda w: (w.enow.send_to(MY_MAC, msg), time.sleep_ms(300))


b = boot(ticks=12, fast=True, device={"cls": "7a3f"}, setup=lambda b: controller(b, send_set(SET)))
check("set_config with our cls: applied",
      device_file() == {"cls": "7a3f", "nk": "BLUE1", "sh": "STAR", "co": "BLUE"}, str(device_file()))
rep = mine(b, "status_report")
check("...then one status_report carrying the new fields",
      len(rep) == 1 and rep[0][3].get("nk") == "BLUE1" and rep[0][3].get("cls") == "7a3f", str(rep))
b = boot(ticks=12, fast=True, device={"cls": "7a3f", "nk": "BLUE1"},
         setup=lambda b: controller(b, send_set({"type": "set_config", "mac": MY_MAC, "cls": "7a3f", "nk": ""})))
check("...an empty string clears a field", device_file() == {"cls": "7a3f"}, str(device_file()))
for label, dev, msg in (
        ("from another controller", {"cls": "7a3f"}, dict(SET, cls="bbbb")),
        ("without cls", {"cls": "7a3f"}, {k: v for k, v in SET.items() if k != "cls"}),
        ("on an unassigned device", None, SET),
        ("with a bad nickname", {"cls": "7a3f"}, dict(SET, nk="blue one")),
        ("with an unknown colour", {"cls": "7a3f"}, dict(SET, co="BEIGE")),
        ("for another device", {"cls": "7a3f"}, dict(SET, mac="AA:00:00:00:00:99"))):
    b = boot(ticks=12, fast=True, device=dev, setup=lambda b, m=msg: controller(b, send_set(m)))
    check("set_config %s: refused, file unchanged, no reply" % label,
          device_file() == dev and not mine(b, "status_report"), "%s %s" % (device_file(), mine(b, "status_report")))

# Any shape leds.py has (user decision 2026-12-02); one it lacks is skipped alone.
b = boot(ticks=12, fast=True, device={"cls": "7a3f"},
         setup=lambda b: controller(b, send_set(dict(SET, sh="BATTERY_EMPTY"))))
check("set_config: any leds.py shape accepted (BATTERY_EMPTY)",
      device_file().get("sh") == "BATTERY_EMPTY" and mine(b, "status_report"), str(device_file()))
b = boot(ticks=12, fast=True, device={"cls": "7a3f"}, setup=lambda b: controller(b, send_set(dict(SET, sh="NOPE"))))
check("set_config with an unknown shape: sh skipped, the rest applied, one reply",
      device_file() == {"cls": "7a3f", "nk": "BLUE1", "co": "BLUE"} and len(mine(b, "status_report")) == 1,
      str(device_file()))

# ── cls receive rule (section 4), on the manager itself ──
sim, bus = wandsim.new_sim()
dev = wandsim.Wand(sim, bus, MY_MAC)
ctl = wandsim.Wand(sim, bus, CTL)


def deliver(msg, cls):
    dev.enow.cls = cls
    ctl.enow.broadcast(msg)
    sim.run(sim.now + 10)
    return dev.enow.poll()[0]


START = {"type": "start_game", "name": "jump"}
for label, cls, msg, want in (
        ("claimed, same cls: delivered", "7a3f", dict(START, cls="7a3f"), "start_game"),
        ("claimed, other cls: dropped", "7a3f", dict(START, cls="bbbb"), None),
        ("claimed, unlabelled: delivered", "7a3f", START, "start_game"),
        ("unassigned, labelled: delivered", None, dict(START, cls="bbbb"), "start_game"),
        ("unassigned, unlabelled: delivered", None, START, "start_game"),
        ("claimed, find_device from another class: dropped", "7a3f",
         {"type": "find_device", "mac": MY_MAC, "cls": "bbbb"}, None),
        ("claimed, code_push from another class: dropped", "7a3f",
         {"type": "code_push", "mac": MY_MAC, "slug": "x", "host": "bbbb", "cls": "bbbb"}, None),
        ("claimed, splat_join from another class: exempt", "7a3f",
         {"type": "splat_join", "s": "AB:42:00:00:7E:B6", "name": None, "cls": "bbbb"}, "raw")):
    got = deliver(msg, cls)
    check("cls rule: " + label, got == want, str(got))

# CLASS_ONLY labelling in broadcast()
dev.enow.cls, dev.enow.class_only = "7a3f", True
dev.enow.broadcast({"type": "g", "n": 1})
dev.enow.broadcast(["turnred"])
dev.enow.class_only = False
dev.enow.broadcast({"type": "g", "n": 2})
out = [x[3] for x in bus.sent(src=MY_MAC) if x[2] == "*"]
check("class_only: dict broadcasts carry cls, lists unchanged, off again after",
      out == [{"type": "g", "n": 1, "cls": "7a3f"}, ["turnred"], {"type": "g", "n": 2}], str(out))

# ── Status fields (section 3) ──
b = boot(cards=NONE * 2 + ["loopgame"] + NONE * 40, fast=True, games={"loopgame": LOOP},
         device={"cls": "7a3f", "nk": "BLUE1"},
         setup=lambda b: controller(b, lambda w: (wait_for("loop:start"), w.enow.broadcast_status_poll(),
                                                   time.sleep_ms(4000), wait_for("loop:end"),
                                                   time.sleep_ms(500), w.enow.broadcast_status_poll(),
                                                   time.sleep_ms(4000))))
reps = [x[3] for x in mine(b, "status_report")]
check("status_report in a game: cls, nk, v and r = running slug",
      reps and reps[0].get("cls") == "7a3f" and reps[0].get("nk") == "BLUE1"
      and reps[0].get("v") == b.m.WAND_VERSION and reps[0].get("r") == "loopgame", str(reps[:1]))
check("...the game was not interrupted by the poll", "loop:end" in calls(), str(calls()))
check("...after the game, no r", len(reps) >= 2 and "r" not in reps[-1], str(reps[-1:]))
# Size rule (S1.15): the longest values this firmware can report, answered
# through the real poll -> reply path; the frame on the air is measured.
import leds as _leds  # noqa: E402
import device_cfg as _dc  # noqa: E402
check("every ID colour exists in leds.py", all(hasattr(_leds, c) for c in _dc.ID_COLORS))
_LONGEST_SH = max((n[6:] for n in dir(_leds) if n.startswith("SHAPE_")), key=len)
WORST = {"g": [["a" * 16, "o"]] * 3, "cls": "ffff", "nk": "W" * _dc.NK_MAX,
         "sh": _LONGEST_SH, "co": max(_dc.ID_COLORS, key=len),
         "r": "a" * 16, "v": b.m.WAND_VERSION}
print("INFO worst case as first specified (spaced JSON, role player): %d bytes"
      % len(json.dumps(dict(WORST, type="status_report", battery=100, rssi=-100, kind="wand", role="player"))))
kept = {}
for role in ("player", "splat_host"):
    sim, bus = wandsim.new_sim()
    w = wandsim.Wand(sim, bus, MY_MAC)
    poller = wandsim.Wand(sim, bus, CTL)
    sizes = []
    real_send = w.radio.send
    w.radio.send = lambda mac, msg, sync=True: (sizes.append(len(msg)), real_send(mac, msg, sync))[1]
    w.enow.set_status_provider(lambda: 100, "wand")
    w.enow.status_extra = lambda role=role: dict(WORST, role=role)
    poller.enow.broadcast_status_poll()
    for _ in range(500):
        sim.run(sim.now + 10)
        w.enow.poll()
    reps = [x[3] for x in bus.sent(src=MY_MAC, typ="status_report")]
    rep = reps[0] if reps else {}
    check("worst case, role %s: a reply is sent, every frame <= 240 bytes" % role,
          len(reps) == 2 and sizes and max(sizes) <= 240, "%d replies, sizes %s" % (len(reps), sizes))
    check("...cls, v, kind, battery and g are kept",
          all(rep.get(k) == v for k, v in (("cls", "ffff"), ("v", b.m.WAND_VERSION), ("kind", "wand"),
                                            ("battery", 100), ("g", WORST["g"]))), str(rep))
    kept[role] = sorted(k for k in rep if k in ("r", "sh", "co", "nk", "role"))
    print("INFO role %s: kept %s" % (role, kept[role]))
_ORDER = ("r", "sh", "co", "nk", "role")
check("...role player is omitted; r is dropped first, then the rest only in order and only as needed",
      kept["player"] == ["co", "nk", "sh"] and "role" in kept["splat_host"]
      and any(sorted(_ORDER[i:]) == kept["splat_host"] for i in range(1, 5)), str(kept))
sim, bus = wandsim.new_sim()
w = wandsim.Wand(sim, bus, MY_MAC)
w.enow.set_status_provider(lambda: 80, "wand")
w.enow.status_extra = lambda: {"role": "player", "g": [], "cls": "7a3f", "v": "0.2.0"}
w.enow.broadcast_status_report(80, None)
rep = bus.sent(src=MY_MAC, typ="status_report")[0][3]
check("a small report keeps everything but role player",
      rep == {"type": "status_report", "battery": 80, "rssi": None, "kind": "wand", "g": [], "cls": "7a3f",
              "v": "0.2.0"}, str(rep))

# ── Find Me (section 5) ──
FIND = {"type": "find_device", "mac": MY_MAC}
b = boot(cards=NONE * 2 + ["loopgame"] + NONE * 2, fast=True, games={"loopgame": LOOP},
         setup=lambda b: controller(b, lambda w: (wait_for("loop:start"), time.sleep_ms(1000),
                                                   three(w, FIND))))
c = [x for x in calls() if x.startswith("loop:")]
check("Find Me mid-game: game keeps running and finishes (no exit, no restart)",
      c == ["loop:start", "loop:end"], str(c))
check("...one 'findme: kept loopgame' line for 3 copies", b.out.count("findme: kept loopgame") == 1,
      str(b.out.count("findme: kept")))
check("...finddevice not started", "=== FIND DEVICE" not in b.out)
check("...it beeped", ("beep", 1500, 60) in b.wand.buz.calls, str(b.wand.buz.calls[-3:]))
b = boot(ticks=40, fast=True, setup=lambda b: controller(b, lambda w: three(w, FIND)))
check("Find Me in idle: runs once, nothing relaunched",
      b.out.count("=== FIND DEVICE") == 1 and not [x for x in calls() if x.startswith("loop:")],
      str(b.out.count("=== FIND DEVICE")))
b = boot(ticks=40, fast=True, device={"cls": "7a3f"},
         setup=lambda b: controller(b, lambda w: three(w, dict(FIND, cls="bbbb"))))
check("Find Me from another controller: ignored", "=== FIND DEVICE" not in b.out)
b = boot(ticks=40, fast=True, device={"cls": "7a3f"},
         setup=lambda b: controller(b, lambda w: three(w, dict(FIND, cls="7a3f"))))
check("Find Me from our controller: runs", b.out.count("=== FIND DEVICE") == 1)
b = boot(cards=NONE * 2 + ["loopgame"] + NONE * 2, fast=True,
         games={"loopgame": LOOP, "other": LOOP.replace("loop:", "other:")},
         setup=lambda b: controller(b, lambda w: (wait_for("loop:start"), time.sleep_ms(500), three(w, FIND),
                                                   time.sleep_ms(1500),
                                                   w.enow.broadcast({"type": "start_game", "name": "other"}))))
c = [x for x in calls() if x.startswith("loop:")]
check("a start_game after an in-game Find Me still switches games",
      c == ["loop:start", "loop:exit:start_game"] and "other:end" in calls()
      and b.out.count("findme: kept loopgame") == 1, str(calls()))

# Find Me display: ID glyphs in the ID colour
import finddevice  # noqa: E402
_dc.PATH = wandboot.DEVICE
for dev_cfg, want_chars, want_co in (
        (None, "F06C", None), ({"cls": "7a3f", "nk": "AB", "sh": "STAR", "co": "BLUE"}, "AB", "BLUE")):
    if dev_cfg is None:
        os.path.exists(wandboot.DEVICE) and os.remove(wandboot.DEVICE)
    else:
        with open(wandboot.DEVICE, "w") as f:
            json.dump(dev_cfg, f)
    _dc._cfg = None
    names, co = _dc.id_parts("A0:F2:62:85:F0:6C")
    if dev_cfg is None:
        b_ = [0xA0, 0xF2, 0x62, 0x85, 0xF0, 0x6C]
        check("Find Me default ID: last 6 digits, colour from 3 bytes",
              names == ["SHAPE_" + ch for ch in "85F06C"]
              and co == _dc.ID_COLORS[(b_[-3] + b_[-2] + (b_[-1] >> 2)) % 12], "%s %s" % (names, co))
    else:
        check("Find Me with settings: nickname letters, then shape, in its colour",
              names == ["SHAPE_A", "SHAPE_B", "SHAPE_STAR"] and co == "BLUE", "%s %s" % (names, co))
    check("...every glyph and the colour exist in leds.py",
          all(hasattr(_leds, x) for x in names) and hasattr(_leds, co))
cols = {_dc.ID_COLORS[(a + c + (d >> 2)) % 12] for a in range(256) for c in (0, 0x40) for d in range(0, 256, 4)}
check("default colour index reaches all 12 colours with last bytes that are multiples of 4", len(cols) == 12)

# ── Game start card for a game not installed (section 6) ──
b = boot(cards=NONE * 2 + ["nosuchgame"] + NONE * 2, strict=True, fast=True)
check("start card, game not installed: load-failure display",
      '"where": "game_load", "slug": "nosuchgame"' in b.out and "play:reject" not in b.wand.buz.names(),
      b.out[-300:])
b = boot(cards=NONE * 2 + ["hello there"] + NONE * 2, strict=True, fast=True)
check("unknown text that is not a slug: no load-failure display", '"where": "game_load"' not in b.out)

# ── splat_join (section 8) ──
CARD = "splat-ab4200007eb6"
b = boot(cards=NONE * 2 + [CARD] + NONE * 2, fast=True, device={"cls": "7a3f"})
sj = [x[3] for x in mine(b, "splat_join")]
check("Splat sticker in idle: 3 splat_join, name null, wand's cls",
      sj == [{"type": "splat_join", "s": "AB:42:00:00:7E:B6", "name": None, "cls": "7a3f"}] * 3, str(sj))
check("...no pairing (no reset, no pw_who)", not b.reset and not b.bus.sent(typ="pw_who"))
b = boot(cards=NONE * 2 + [CARD] + NONE * 2, fast=True)
sj = [x[3] for x in mine(b, "splat_join")]
check("...an unassigned wand sends no cls", sj and all("cls" not in x for x in sj), str(sj[:1]))
SPLATGAME = '''
import nfc_reader
from nfc_reader import NfcReader
class _N:
    def read_passive_target(self, timeout=0):
        return {"sak": 0, "uid_hex": "01"}
def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    r = NfcReader(_N(), set())
    r._read_ntag = lambda p=None: bytearray()
    real = nfc_reader._decode_ndef_text
    nfc_reader._decode_ndef_text = lambda d: "splat-ab4200007eb6"
    try:
        cmd, uid = r.read_command()
    finally:
        nfc_reader._decode_ndef_text = real
    assert cmd == "splat-ab4200007eb6"
'''
b = boot(cards=NONE * 2 + ["splatgame"] + NONE * 2, fast=True, games={"splatgame": SPLATGAME},
         device={"cls": "7a3f"})
sj = [x[3] for x in mine(b, "splat_join")]
check("Splat sticker read inside a game: 3 splat_join naming the running game",
      sj == [{"type": "splat_join", "s": "AB:42:00:00:7E:B6", "name": "splatgame", "cls": "7a3f"}] * 3, str(sj))
check("...the hook is cleared after the game", b.m.nfc_reader.on_splat is None)

CLASSGAME = '''
CLASS_ONLY = True
def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    enow.broadcast({"type": "gmsg"})
'''
b = boot(cards=NONE * 2 + ["classgame"] + NONE * 2, fast=True, games={"classgame": CLASSGAME},
         device={"cls": "7a3f"})
g = [x[3] for x in mine(b, "gmsg")]
check("CLASS_ONLY game: its broadcasts carry the wand's cls; off after",
      g == [{"type": "gmsg", "cls": "7a3f"}] and b.wand.enow.class_only is False, str(g))

# ── S1.12: a pulled game declaring a lobby/Splat-host constant is refused ──
for key, val in (("SPLAT_HOST", "True"), ("SPLATS_MIN", "1"), ("PLAYERS_MIN", "2"), ("SPLATS_LOCAL", "1")):
    del wandsim.CALLS[:]
    src = "%s = %s\n" % (key, val) + LOOP
    b = boot(cards=NONE * 2 + ["lobbygame"] + NONE * 4, fast=True, games={"lobbygame": src})
    check("pulled game declaring %s: load-failure display, play() not called, back to idle" % key,
          '"where": "game_load", "slug": "lobbygame"' in b.out and key in b.out
          and "loop:start" not in calls() and "game_start" not in b.out
          and "lobbygame" not in b.m.sys.modules and b.m._RUNNING is None, b.out[-300:])
b = boot(cards=NONE * 2 + ["lobbygame"] + NONE * 4, fast=True, games={"lobbygame": LOOP})
check("...the same game without them still runs", "loop:start" in calls())

# Built-in game tag with its file missing (last: removes goalrace.py from the temp flash)
os.remove(os.path.join(wandboot.FLASH, "goalrace.py"))
b = boot(cards=NONE * 2 + ["goalrace"] + NONE * 2, strict=True, fast=True)
check("built-in game card, file missing: load-failure display",
      '"where": "game_load", "slug": "goalrace"' in b.out)

# ── Old firmware: the staging-branch espnow_manager.py on the new messages ──
old_src = subprocess.run(["git", "show", "origin/Chat_to_Tap_Doggle:Bag3/Code/Wand Module/lib/espnow_manager.py"],
                         cwd=wandsim.BB, capture_output=True, text=True)
if old_src.returncode:
    check("old espnow_manager.py read from git", False, old_src.stderr.strip())
else:
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "old_espnow_manager.py"), "w") as f:
        f.write(old_src.stdout)
    sys.path.insert(0, d)
    import old_espnow_manager  # noqa: E402
    sim, bus = wandsim.new_sim()
    old = wandsim.Wand(sim, bus, MY_MAC)
    om = old_espnow_manager.ESPNowManager()
    om.enow, om._active, om._own_mac_str = old.radio, True, MY_MAC
    ctl = wandsim.Wand(sim, bus, CTL)
    for label, msg, want in (
            ("start_game + cls", {"type": "start_game", "name": "jump", "cls": "7a3f"}, "start_game"),
            ("find_device + cls", {"type": "find_device", "mac": MY_MAC, "cls": "7a3f"}, "start_game"),
            ("code_push + cls", {"type": "code_push", "mac": MY_MAC, "slug": "x", "host": "7a3f", "cls": "7a3f"},
             "code_push"),
            ("set_config (unknown type)", {"type": "set_config", "mac": MY_MAC, "cls": "7a3f", "nk": "A"}, "raw"),
            ("splat_join (unknown type)", {"type": "splat_join", "s": "AB:42:00:00:7E:B6", "name": None}, "raw")):
        ctl.enow.broadcast(msg)
        sim.run(sim.now + 10)
        got = om.poll()[0]
        check("old firmware: %s -> %s, as before" % (label, want), got == want, str(got))
    om.set_status_provider(lambda: 50, "wand")
    ctl.enow.broadcast({"type": "status_poll"})
    sim.run(sim.now + 10)
    om.poll()
    sim.run(sim.now + 4000)
    om.poll()
    sim.run(sim.now + 500)
    om.poll()
    check("old firmware: still answers status_poll",
          len([x for x in bus.sent(src=MY_MAC, typ="status_report")]) == 2)

check.finish("joint plan wand: OK")
