"""Splat companion off-device test: the real main.py on a fake radio and a
fake Splat (compboot.py over tools/devtests/wandsim.py).

Run: python3 Bag3/Code/SplatCompanions/tests/test_companion.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compboot  # noqa: E402
from compboot import SPLAT_A, SPLAT_B  # noqa: E402
import wandsim  # noqa: E402

check = wandsim.Checker()
BOOTS = []             # every boot, for the check on the bytes sent at the end


def boot(*a, **k):
    b = compboot.boot(*a, **k)
    BOOTS.append(b)
    return b


LOBBY = "SPLATS_MIN = 2\n\ndef play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):\n    pass\n"


# ── Boot order: radio prewarm before anything else ──
b = boot()
order = b.order
radio = [n for n in ("network", "espnow", "machine", "ubluetooth") if n in order]
first_flash = min(i for i, n in enumerate(order) if n not in ("network", "espnow", "machine", "ubluetooth"))
check("boot: prewarm modules imported first", order[:len(radio)] == radio, str(order[:6]))
check("boot: ubluetooth before any tree module", order.index("ubluetooth") < first_flash, str(order[:8]))
check("boot: mini_splat imported after enow.init",
      order.index("<enow.init>") < order.index("mini_splat"), str(order))

# ── Splat link ──
check("splat: fake Splat connected", b.m.splat.connected)
check("identity line emitted", len(b.emitted("identity")) == 1)

# ── Status reply ──
b.bcast({"type": "status_poll"})
b.run(4000)
reps = b.reports()
check("status: replies to status_poll", len(reps) >= 1, str(reps))
check("status: battery reported", reps and reps[0].get("battery") == 80, str(reps[:1]))

# ── Start a built-in game, Splat in hand ──
b.send({"type": "start_game", "name": "jumpin"})
b.run(500)
check("start_game: jumpin started", [e["slug"] for e in b.emitted("game_start")] == ["jumpin"],
      str(b.emitted("game_start")))
b.bcast({"type": "stop"})
b.run(500)
check("stop: jumpin ended", len(b.emitted("game_end")) == 1)

# ── A lobby game is refused, not run ──
b = boot(games={"lobbyg": LOBBY})
b.send({"type": "start_game", "name": "lobbyg"})
b.run(1500)
errs = b.emitted("error")
check("lobby game refused cleanly", errs and errs[0]["slug"] == "lobbyg" and not b.emitted("game_start"),
      str(errs))
check("companion thread still alive", not b.thread.done)

# ── Features (joint plan §2-§5, §8) ──
JUMPIN = open(os.path.join(compboot.COMP_DIR, "jumpin.py")).read()
MY = compboot.COMP_MAC
OWN = "7a3f"
OTHER = "b001"


def starts(b):
    return [e["slug"] for e in b.emitted("game_start")]


def last_report(b):
    r = b.reports()
    return r[-1] if r else {}


# kind, status fields, unassigned
b = boot()
b.bcast({"type": "status_poll"})
b.run(4000)
r = last_report(b)
check("status: kind is splat_companion", r.get("kind") == "splat_companion", str(r))
check("status: v reported, no cls/r when unassigned and idle",
      r.get("v") == b.m.MINI_VERSION and "cls" not in r and "r" not in r, str(r))
check("no pin: the Splat found is not saved", compboot.read_pin() is None, str(compboot.read_pin()))
b = boot(pin=SPLAT_B, splats=(SPLAT_A,))
check("no pin: a stale /splat_mac.txt (another Splat) is deleted and ignored",
      compboot.read_pin() is None and b.m.splat.connected and b.m.splat.address() == SPLAT_A
      and "removed old pairing" in b.out(), str(b.m.splat.address()))

# cls rule: unassigned accepts another controller's message
b.send({"type": "start_game", "name": "jumpin", "cls": OTHER})
b.run(500)
check("cls: unassigned device accepts a labelled start_game", starts(b) == ["jumpin"], str(starts(b)))
b.run(4000)
b.bcast({"type": "status_poll"})
b.run(4000)
check("status: r is the running slug", last_report(b).get("r") == "jumpin", str(last_report(b)))
b.bcast({"type": "stop"})
b.run(300)

# cls rule on a claimed device
b = boot(cfg={"cls": OWN, "nk": "BLUE1"})
b.send({"type": "start_game", "name": "jumpin", "cls": OTHER})
b.run(500)
check("cls: claimed device drops another class's start_game", starts(b) == [], str(starts(b)))
b.send({"type": "start_game", "name": "jumpin"})
b.run(500)
check("cls: claimed device accepts an unlabelled start_game", starts(b) == ["jumpin"], str(starts(b)))
b.bcast({"type": "stop"})
b.run(300)
b.send({"type": "start_game", "name": "jumpin", "cls": OWN})
b.run(500)
check("cls: claimed device accepts its own class", starts(b) == ["jumpin", "jumpin"], str(starts(b)))
b.bcast({"type": "status_poll"})
b.run(4000)
r = last_report(b)
check("status: cls and nk reported", r.get("cls") == OWN and r.get("nk") == "BLUE1", str(r))
b.bcast({"type": "stop"})
b.run(300)

# set_config
n0 = len(b.reports())
b.send({"type": "set_config", "mac": MY, "cls": OTHER, "nk": "RED9"})
b.run(500)
check("set_config: refused when cls differs", compboot.read_cfg().get("nk") == "BLUE1"
      and len(b.reports()) == n0, str(compboot.read_cfg()))
b.send({"type": "set_config", "mac": MY, "cls": OWN, "nk": "RED9", "co": "PURPLE", "sh": "STAR"})
b.run(500)
c = compboot.read_cfg()
check("set_config: applied when cls matches", c == {"cls": OWN, "nk": "RED9", "co": "PURPLE",
                                                     "sh": "STAR"} or (c.get("nk") == "RED9"
                                                     and c.get("co") == "PURPLE"), str(c))
check("set_config: one status_report reply", len(b.reports()) == n0 + 1
      and b.reports()[-1].get("nk") == "RED9", str(b.reports()[n0:]))
b.send({"type": "set_config", "mac": MY, "cls": OWN, "nk": ""})
b.run(500)
check("set_config: empty string clears", "nk" not in compboot.read_cfg(), str(compboot.read_cfg()))
b.send({"type": "set_config", "mac": MY, "cls": OWN, "nk": "bad name!"})
b.run(500)
check("set_config: invalid nickname skipped", "nk" not in compboot.read_cfg(), str(compboot.read_cfg()))

b.send({"type": "set_config", "mac": MY, "cls": OWN, "co": "GESTURE_COLOR_BRIGHT", "sh": "NOPE"})
b.run(500)
check("set_config: unknown colour and shape names skipped", "co" in compboot.read_cfg()
      and compboot.read_cfg()["co"] == "PURPLE" and compboot.read_cfg()["sh"] == "STAR",
      str(compboot.read_cfg()))
b.send({"type": "set_config", "mac": MY, "cls": OWN, "co": "OFF"})
b.run(500)
check("set_config: OFF is not an ID colour", compboot.read_cfg()["co"] == "PURPLE")
b.send({"type": "set_config", "mac": MY, "cls": OWN, "co": "SKY", "sh": "BATTERY_EMPTY"})
b.run(500)
check("set_config: SKY (not an ID colour) skipped, BATTERY_EMPTY (a leds shape) applied",
      compboot.read_cfg()["co"] == "PURPLE" and compboot.read_cfg()["sh"] == "BATTERY_EMPTY",
      str(compboot.read_cfg()))
b.send({"type": "set_config", "mac": MY, "cls": OWN, "nk": "OK2", "co": "WHITE", "sh": "star"})
b.run(500)
c = compboot.read_cfg()
check("set_config: bad shape (lower case) skipped, other fields applied",
      c["co"] == "WHITE" and c["nk"] == "OK2" and c["sh"] == "BATTERY_EMPTY", str(c))
b.send({"type": "set_config", "mac": MY, "cls": OWN, "sh": "HAPPY_FACE"})
b.run(500)
check("set_config: HAPPY_FACE accepted", compboot.read_cfg()["sh"] == "HAPPY_FACE",
      str(compboot.read_cfg()))

# CLASS_ONLY (S1's broadcast labelling, copied): a CLASS_ONLY game's dict
# broadcasts carry cls; a plain game's do not.
CO_GAME = JUMPIN.replace("\nSPLATS_LOCAL = 1\n", "\nSPLATS_LOCAL = 1\nCLASS_ONLY = True\n", 1)


def jumpin_cls(b):
    b.comp.ble.button(SPLAT_A, True)
    b.run(300)
    f = [o for _, s, d, o, _ in b.bus.sent(src=compboot.COMP_MAC, typ="jumpin")]
    return f[-1].get("cls", "-") if f else None


b = boot(cfg={"cls": OWN}, games={"cogame": CO_GAME})
b.send({"type": "start_game", "name": "cogame"})
b.run(500)
check("CLASS_ONLY: game broadcasts carry cls", jumpin_cls(b) == OWN, str(jumpin_cls(b)))
check("CLASS_ONLY: cleared when the game ends", (b.send({"type": "stop"}), b.run(500),
      b.comp.enow.class_only)[2] is False)
b = boot(cfg={"cls": OWN})
b.send({"type": "start_game", "name": "jumpin"})
b.run(500)
check("CLASS_ONLY: a plain game's broadcasts are unlabelled", jumpin_cls(b) == "-", str(jumpin_cls(b)))

b = boot()
b.send({"type": "set_config", "mac": MY, "cls": OWN, "nk": "X1"})
b.run(500)
check("set_config: refused when unassigned", compboot.read_cfg() is None, str(compboot.read_cfg()))

# Find Me, idle: ID colour + Splat sound; 3 copies -> one Find Me
b = boot()
for _ in range(3):
    b.bcast({"type": "find_device", "mac": MY})
b.run(7000)
check("find me idle: shown once for 3 copies", b.out().count("Find Me") == 1, str(b.out().count("Find Me")))
sounds = [d for n, d in b.splat().cmds() if n == "playSound"]
check("find me idle: Splat sound played", len(sounds) == 1, str(b.splat().cmds()[-5:]))
import leds as _ledmod  # noqa: E402
CODE = tuple(b.m.ID_RGB[n] for n in ("WHITE", "GREEN", "BLUE"))   # COMP_MAC ..:12:34:58
check("find me idle: ID code from the address", b.m.splat.code == CODE, str(b.m.splat.code))
segs = [(d[2] | d[3] << 8, tuple(d[4:7])) for n, d in b.splat().cmds() if n == "setLEDs"][-3:]
check("find me idle: the Splat shows the ID code",
      [c for m, c in segs] == list(b.m.splat.splat_code), str(segs))
b.bcast({"type": "find_device", "mac": "AA:00:00:00:00:99"})
b.run(500)
check("find me: other device's find ignored", b.out().count("Find Me") == 1)

# Find Me in game: relaunch the interrupted game; other classroom's find dropped
b = boot(cfg={"cls": OWN})
b.send({"type": "start_game", "name": "jumpin"})
b.run(1000)
b.bcast({"type": "find_device", "mac": MY, "cls": OTHER})
b.run(1000)
check("find me: another class's find dropped", b.out().count("Find Me") == 0 and starts(b) == ["jumpin"])
for _ in range(3):
    b.bcast({"type": "find_device", "mac": MY, "cls": OWN})
b.run(7000)
check("find me in game: one 'findme: kept jumpin' line, no Find Me takeover",
      b.out().count("findme: kept jumpin") == 1 and b.out().count("Find Me") == 0, b.out()[-300:])
check("find me in game: game not exited or restarted", starts(b) == ["jumpin"]
      and len(b.emitted("game_end")) == 0, str(starts(b)))
b.bcast({"type": "status_poll"})
b.run(4000)
check("find me in game: status shows the game running again", last_report(b).get("r") == "jumpin")

# splat_join
b = boot(cfg={"cls": OTHER})
claims = [0]
_claimed0 = b.m._claimed
def _count_claim(now_ms):
    claims[0] += 1
    _claimed0(now_ms)
b.m._claimed = _count_claim
b.bcast({"type": "splat_join", "s": SPLAT_B, "name": "jumpin", "cls": OWN})
b.run(500)
check("splat_join: another Splat's join ignored", starts(b) == [] and compboot.read_cfg()["cls"] == OTHER)
for _ in range(3):
    b.bcast({"type": "splat_join", "s": SPLAT_A.lower(), "name": "jumpin", "cls": OWN})
b.run(1000)
check("splat_join: my Splat -> takes the wand's cls (exempt from the cls rule)",
      compboot.read_cfg()["cls"] == OWN and b.comp.enow.cls == OWN, str(compboot.read_cfg()))
check("splat_join: game started once for 3 copies", starts(b) == ["jumpin"], str(starts(b)))
check("splat_join: new cls -> claim signal once", claims == [1], str(claims))
check("splat_join: lights back to status after the claim signal",
      b.m._claim_until is None and b.m._last_status not in (None, "claim"), repr(b.m._last_status))
b.bcast({"type": "splat_join", "s": SPLAT_A, "name": "jumpin", "cls": OWN})
b.run(3000)
check("splat_join: same game running is not restarted", starts(b) == ["jumpin"], str(starts(b)))
check("splat_join: same cls again -> no claim signal", claims == [1], str(claims))
b.bcast({"type": "stop"})
b.run(3000)
b.bcast({"type": "splat_join", "s": SPLAT_A, "name": "notthere", "cls": OWN})
b.run(1500)
errs = [e for e in b.emitted("error") if e.get("where") == "splat_join"]
check("splat_join: game not installed -> error flash, no start", len(errs) == 1 and starts(b) == ["jumpin"],
      str(errs))

b = boot(pin=SPLAT_B, splats=(SPLAT_B,))
b.bcast({"type": "splat_join", "s": SPLAT_B, "name": None})
b.run(500)
check("splat_join: (stale pin file), no name, no cls -> nothing started, stays unassigned",
      starts(b) == [] and compboot.read_cfg() is None, str(compboot.read_cfg()))
b.bcast({"type": "splat_join", "s": SPLAT_B, "name": None, "cls": OWN})
b.run(2500)
check("splat_join: no name -> cls only", starts(b) == [] and compboot.read_cfg() == {"cls": OWN})

# status_report size rule (message-format note): compact separators, no
# role "player", then drop r, sh, co, nk until the frame fits 240 bytes;
# cls, v, kind, battery and g always stay.
import json  # noqa: E402
import leds as _leds  # noqa: E402  (the flash copy)


def report(slugs, cfg, batt=100):
    b = boot(cfg=cfg, games={sl: JUMPIN for sl in slugs}, batt=batt)
    b.send({"type": "start_game", "name": slugs[0]})
    b.run(1000)
    b.bcast({"type": "status_poll"})
    b.run(4000)
    return last_report(b)


def frame(r):
    return len(json.dumps(dict(r, rssi=-100), separators=(",", ":")))


longest_sh = max((n[6:] for n in dir(_leds) if n.startswith("SHAPE_")), key=len)
_dc = sys.modules["device_cfg"]   # the flash copy main.py imported
longest_co = max(_dc.ID_COLORS, key=len)
worst = {"cls": OWN, "nk": "ABCDEFGH", "sh": longest_sh, "co": longest_co}
r = report(["abcdefghijklmno%d" % i for i in range(3)], worst)
n = frame(r)
check("status worst case (3 x 16-char slugs, sh %s, co %s) sent, %d <= 240 bytes"
      % (longest_sh, longest_co, n),
      0 < n <= 240 and all(k in r for k in ("cls", "v", "kind", "battery"))
      and len(r.get("g", [])) == 3 and "role" not in r,
      "dropped: %s" % [k for k in ("r", "sh", "co", "nk") if k not in r])
r = report(["abc0"], {"cls": OWN, "nk": "ABCDEFGH", "sh": "STAR", "co": "MAGENTA"})
check("status: one short slug keeps every field, role player omitted",
      all(k in r for k in ("r", "co", "sh", "nk")) and "role" not in r, json.dumps(r))

# Reply timing (S1's fix, copied): polls 1 s apart keep the pending reply.
b = boot()
for _ in range(3):
    b.bcast({"type": "status_poll"})
    b.run(300)
b.run(6000)
check("status: 3 polls -> one reply pair, not restarted", len(b.reports()) == 2, str(len(b.reports())))

# Code pull from the Dial's real code_sender.py (hub "splat_companion" is
# served <slug>_splat.py), driven by code_push from the controller.
import importlib.util  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402

DIAL = os.path.join(os.path.dirname(compboot.COMP_DIR), "TeacherTools", "BroadcastDial",
                    "BDialFirmware", "code_sender.py")
spec = importlib.util.spec_from_file_location("dial_code_sender", DIAL)
code_sender = importlib.util.module_from_spec(spec)
spec.loader.exec_module(code_sender)
check("pull: Dial serves hub splat_companion as _splat",
      code_sender.ROLE_FILES.get("splat_companion") == ("_splat", False))

serve_dir = tempfile.mkdtemp(prefix="dialgames-")
with open(os.path.join(serve_dir, "splatpull_splat.py"), "w") as f:
    f.write(JUMPIN.replace("SPLATS_LOCAL = 1", "SPLATS_LOCAL = 1\nPULLED = True", 1))
with open(os.path.join(serve_dir, "splatpull.py"), "w") as f:
    f.write("WAND_FILE = True\n" + JUMPIN)

b = boot(cfg={"cls": OWN})
sender = code_sender.CodeSender(b.ctl.enow, games_dir=serve_dir, verbose=False)


def serve():
    while True:
        mt, data, mac = b.ctl.enow.poll()
        sender.handle(mt, data, mac)
        time.sleep_ms(1)


b.sim.spawn("dial", serve, b.ctl)
b.send({"type": "code_push", "mac": MY, "slug": "splatpull", "host": OWN, "cls": OWN})
b.run(15000)
pulls = b.emitted("pull")
check("pull: companion pulled over ESP-NOW", pulls and pulls[0]["result"] == "True", str(pulls))
got = open(os.path.join(compboot.GAMES_DIR, "splatpull.py")).read() if os.path.exists(
    os.path.join(compboot.GAMES_DIR, "splatpull.py")) else ""
check("pull: received the _splat file, not the wand file", "PULLED = True" in got
      and "WAND_FILE" not in got, got[:60])
check("pull: game launched after the pull", "splatpull" in starts(b), str(starts(b)))

# Hardware-run step 8: the real tests/games/splatping files, served the same way.
GAMES = os.path.join(compboot.COMP_DIR, "tests", "games")
b = boot(cfg={"cls": OWN})
sender = code_sender.CodeSender(b.ctl.enow, games_dir=GAMES, verbose=False)
b.sim.spawn("dial", serve, b.ctl)
b.send({"type": "code_push", "mac": MY, "slug": "splatping", "host": OWN, "cls": OWN})
b.run(15000)
got = open(os.path.join(compboot.GAMES_DIR, "splatping.py")).read() if os.path.exists(
    os.path.join(compboot.GAMES_DIR, "splatping.py")) else ""
check("splatping: companion pulled the _splat file", "SPLATS_LOCAL = 1" in got, got[:60])
check("splatping: launched after the pull", "splatping" in starts(b), str(starts(b)))
n_snd = len([d for n, d in b.splat().cmds() if n == "playSound"])
b.comp.ble.button(SPLAT_A, True)
b.run(200)
b.comp.ble.button(SPLAT_A, False)
b.run(500)
check("splatping: Splat press plays a sound",
      len([d for n, d in b.splat().cmds() if n == "playSound"]) == n_snd + 1,
      str(b.splat().cmds()[-4:]))
b.bcast({"type": "status_poll"})
b.run(4000)
check("splatping: status lists it installed and running",
      any(e[0] == "splatping" for e in last_report(b).get("g", []))
      and last_report(b).get("r") == "splatping", json.dumps(last_report(b)))

# Hardware-run phase 6: splatsoak load test. The wand file runs on the fake
# controller and sends seq every 2 s; the companion file runs on the companion.

def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SOAK = open(os.path.join(GAMES, "splatsoak_splat.py")).read()
soak_wand = _load(os.path.join(GAMES, "splatsoak.py"), "splatsoak_wand")


def soak_lines(b, tag):
    return [ln.strip() for ln in b.out().splitlines() if ln.strip().startswith(tag)]


def soak_stat(line, key):
    for part in line.split():
        if part.startswith(key + "="):
            return part[len(key) + 1:]
    return None


b = boot(cfg={"cls": OWN}, games={"splatsoak": SOAK})
b.sim.spawn("wand", lambda: soak_wand.play(None, b.ctl.leds, b.ctl.buz, None, None,
                                           b.ctl.enow), b.ctl)
b.send({"type": "start_game", "name": "splatsoak"})
b.run(5000)
check("splatsoak: started", starts(b) == ["splatsoak"], str(starts(b)))
n_col = len([n for n, d in b.splat().cmds() if n == "setLEDs"])
b.run(10000)
d_col = len([n for n, d in b.splat().cmds() if n == "setLEDs"]) - n_col
check("splatsoak: Splat colour changes about once a second", 9 <= d_col <= 11, str(d_col))
cols = b.splat().colors()[-6:]
check("splatsoak: cycles 6 different colours", len(set(cols)) == 6, str(cols))
n_note = len([n for n, d in b.splat().cmds() if n == "noteOn"])
b.comp.ble.button(SPLAT_A, True)
b.run(100)
b.comp.ble.button(SPLAT_A, False)
b.run(40)
press = soak_lines(b, "soak press")
check("splatsoak: press logged with arrival and reply times",
      len(press) == 1 and " at " in press[0] and " replied " in press[0]
      and press[0].endswith("ok"), str(press))
check("splatsoak: press answered without a note (notes droned on hardware)",
      len([n for n, d in b.splat().cmds() if n == "noteOn"]) == n_note,
      str(b.splat().cmds()[-4:]))
check("splatsoak: press answered with a white flash",
      b.splat().colors()[-1] == (232, 255, 197),
      str(b.splat().colors()[-2:]))
# Mash: 8 quick presses (about 4 a second; under 80 ms is one debounced press).
for _ in range(8):
    b.comp.ble.button(SPLAT_A, True)
    b.run(120)
    b.comp.ble.button(SPLAT_A, False)
    b.run(120)
press = soak_lines(b, "soak press")
check("splatsoak: fast presses all answered", len(press) == 9
      and all(p.endswith("ok") for p in press), str(press[-3:]))
b.comp.ble.drop(SPLAT_A)
b.run(48000)   # to about 66 s into the game
stats = soak_lines(b, "soak stats")
check("splatsoak: one stats line a minute", len(stats) == 1, str(stats))
st = stats[0] if stats else ""
snd = [n for n, d in b.splat().cmds() if n == "playSound"]
check("splatsoak: sound every 20 s", soak_stat(st, "sounds") == "3" and len(snd) == 3,
      st + " " + str(len(snd)))
check("splatsoak: stats count the presses", soak_stat(st, "presses") == "9", st)
check("splatsoak: Splat relink counted, game kept running",
      soak_stat(st, "relinks") == "1" and starts(b) == ["splatsoak"]
      and "splatsoak: exit" not in b.out(), st)
check("splatsoak: colour commands counted; failures only while the link was down",
      int(soak_stat(st, "color_sent") or 0) >= 60
      and int(soak_stat(st, "color_failed") or 99) <= 5, st)
check("splatsoak: every wand message received, none missed",
      int(soak_stat(st, "wand_rx") or 0) >= 29 and soak_stat(st, "wand_missed") == "0", st)
check("splatsoak: loop gap and memory reported",
      (soak_stat(st, "gap_max") or "").count("/") == 1 and soak_stat(st, "mem") is not None, st)
b.run(60000)
stats = soak_lines(b, "soak stats")
check("splatsoak: no failed colour commands in a clean minute",
      len(stats) == 2 and soak_stat(stats[1], "relinks") == "1"
      and soak_stat(stats[1], "color_failed") == soak_stat(stats[0], "color_failed"),
      str(stats))
b.send({"type": "stop"})
b.run(2000)
check("splatsoak: stops on stop", "splatsoak: exit on stop" in b.out(), b.out()[-200:])

# Missed wand messages, counted from sequence gaps; a lower seq is a restart.
b = boot(cfg={"cls": OWN}, games={"splatsoak": SOAK})
b.send({"type": "start_game", "name": "splatsoak"})
b.run(3000)
for seq in (0, 1, 2, 5, 6, 0, 1):
    b.bcast({"type": "splatsoak", "seq": seq})
    b.run(200)
b.run(60000)
st = (soak_lines(b, "soak stats") or [""])[0]
check("splatsoak: missed wand messages counted by sequence gap",
      soak_stat(st, "wand_rx") == "7" and soak_stat(st, "wand_missed") == "2", st)


# The wand file: sends seq 0, 1, 2 ... every 2 s, blinks, exits on stop.
class SoakEnow:
    def __init__(self):
        self.sent = []

    def poll(self):
        if len(self.sent) >= 3:
            return "stop", None, None
        return None, None, None

    def broadcast(self, d):
        self.sent.append((time.ticks_ms(), d))
        return True


se = SoakEnow()
wl = wandsim.FakeLeds()
b = boot()
b.sim.spawn("wand2", lambda: soak_wand.play(None, wl, None, None, None, se), b.ctl)
b.run(6000)
check("splatsoak wand: seq 0,1,2 every 2 s, then exits on stop",
      [d["seq"] for _, d in se.sent] == [0, 1, 2]
      and all(d["type"] == "splatsoak" for _, d in se.sent)
      and se.sent[1][0] - se.sent[0][0] == 2000 and wl.names()[-1] == "off",
      str(se.sent) + str(wl.names()[-3:]))

# S2.18: the 3 lights always show the ID code (message-format.md, "Splat companion ID
# code"): steady at 0.60 unpaired, breathing 0.45-0.60 paired, under FIXED_BRIGHTNESS
# brightness.MULTIPLIER; a triple red blink every 10 s at <= 10 % battery; games get a
# NullLeds and the code keeps running during them.
import brightness  # noqa: E402

b = boot(batt=80)
names = b.m._id_code_names
check("id code: formula, ..:00:00:00 -> RED, YELLOW (c2 stepped), RED",
      names([0, 0, 0, 0, 0, 0]) == ("RED", "YELLOW", "RED"), str(names([0, 0, 0, 0, 0, 0])))
check("id code: formula, ..:00:01:00 -> RED, YELLOW, GREEN (c2 and c3 stepped)",
      names([0, 0, 0, 0, 1, 0]) == ("RED", "YELLOW", "GREEN"), str(names([0, 0, 0, 0, 1, 0])))
check("id code: formula, ..:FF:FF:FF -> PINK, RED, PINK",
      names([0, 0, 0, 255, 255, 255]) == ("PINK", "RED", "PINK"), str(names([0, 0, 0, 255, 255, 255])))
check("id code: this batch (B4:3A:45:80:..) differs in light 1",
      [names([0xB4, 0x3A, 0x45, 0x80, x, y])[0] for x, y in ((0xC0, 0x20), (0xAA, 0x10), (0xCC, 0x1C))]
      == ["RED", "BLUE", "PINK"])
check("id code: this companion's code on boot", b.m.splat.code == CODE, str(b.m.splat.code))
b.run(sys.modules["mini_splat"].PAIR_SETTLE_MS)
segs = [(d[2] | d[3] << 8, tuple(d[4:7])) for n, d in b.splat().cmds() if n == "setLEDs"]
check("id code: Splat shows it steady, PAIR_SETTLE_MS after connect",
      [c for m, c in segs[:3]] == list(b.m.splat.splat_code), str(segs[:4]))
check("brightness: MULTIPLIER is FIXED_BRIGHTNESS after boot", brightness.MULTIPLIER == b.m.FIXED_BRIGHTNESS,
      str(brightness.MULTIPLIER))
n_seg = len(segs)
samples = []
for _ in range(450):            # 9 s at 20 ms
    b.run(20)
    samples.append((b.sim.now, [b.m.leds.np[i] for i in range(3)]))
check("id code: Splat not rewritten while idle (no breathing over BLE)",
      len([n for n, d in b.splat().cmds() if n == "setLEDs"]) == n_seg)


def _in_band(px, c):
    k = b.m.FIXED_BRIGHTNESS
    return all(int(int(b.m.BREATH_LO * f) * k) - 1 <= v <= 0.60 * f * k for v, f in zip(px, c))


bad = [(t, px) for t, pxs in samples for px, c in zip(pxs, CODE) if not _in_band(px, c)]
check("breathe (paired): lights 1-3 = c1-c3 within 45-60%, x FIXED_BRIGHTNESS", not bad, str(bad[:3]))
blue = [(t, pxs[0][1]) for t, pxs in samples]      # light 1 = GREEN, green 240
lo, hi = min(v for _, v in blue), max(v for _, v in blue)
print("  effective light 1 green: %d..%d of 255" % (lo, hi))
K = b.m.FIXED_BRIGHTNESS
G1 = b.m.ID_RGB["WHITE"][1]   # light 1 green, the full-scale value
check("breathe: swings across the band", lo <= int((b.m.BREATH_LO + 0.02) * K * G1) and hi >= int(0.58 * K * G1),
      "%d..%d" % (lo, hi))
mid = (lo + hi) / 2
ups = [t for (t0, v0), (t, v) in zip(blue, blue[1:]) if v0 < mid <= v]
per = [b2 - a for a, b2 in zip(ups, ups[1:])]
check("breathe: cycle about 3 s", len(per) >= 2 and all(2900 <= d <= 3100 for d in per), str(per))
changes = [t for (t0, p0), (t, p) in zip(samples, samples[1:]) if p != p0]
gaps = [b2 - a for a, b2 in zip(changes, changes[1:])]
check("breathe: redrawn no more than every 40 ms", gaps and min(gaps) >= 40, str(gaps[:5]))

b = boot(splats=(), batt=80)
seen = set()
for _ in range(300):
    b.run(20)
    seen.add(tuple(b.m.leds.np[i] for i in range(3)))
_60 = lambda c: tuple(int(int(v * 0.6) * b.m.FIXED_BRIGHTNESS) for v in c)  # noqa: E731
check("unpaired: the code steady at 0.60 x FIXED_BRIGHTNESS, no radio or battery lights",
      seen == {tuple(_60(c) for c in CODE)}, str(seen))
import inspect  # noqa: E402
check("no _DIM colour constant anywhere in main.py",
      "_DIM" not in open(os.path.join(compboot.COMP_DIR, "main.py")).read(), "")
check("status path has no radio indication",
      "is_active" not in inspect.getsource(b.m._status_tick)
      + inspect.getsource(b.m._status_pixels), "")

# Battery <= 10 %: a triple red blink on all 3 every 10 s, over the code, idle and in game.
RED2 = tuple(int(v * K) for v in _ledmod.RED)


def red_blinks(b, ms):
    n, prev = 0, False
    for _ in range(ms // 10):
        b.run(10)
        red = all(b.m.leds.np[i] == RED2 for i in range(3))
        if red and not prev:
            n += 1
        prev = red
    return n


b = boot(batt=8)
n = red_blinks(b, 10000)
check("battery 8 %: 3 red blinks in 10 s idle", n == 3, str(n))
code_seen = False
for _ in range(100):
    b.run(20)
    code_seen = code_seen or all(_in_band(b.m.leds.np[i], CODE[i]) for i in range(3))
check("battery 8 %: the code shows between the blinks", code_seen,
      str([b.m.leds.np[i] for i in range(3)]))
b.send({"type": "start_game", "name": "jumpin"})
b.run(500)
n = red_blinks(b, 10000)
check("battery 8 %: 3 red blinks in 10 s during a game", starts(b) == ["jumpin"] and n == 3, str(n))
b = boot(batt=11)
check("battery 11 %: no red blinks", red_blinks(b, 10000) == 0)

# A game gets a NullLeds; its fills never reach the 3 lights, which keep breathing.
NULLG = """
SPLATS_LOCAL = 1
import time
import brightness
def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    print("LEDS=%s SCALAR=%r" % (type(leds).__name__, brightness.MULTIPLIER))
    while enow.poll()[0] not in ("stop", "start_game"):
        leds.fill((200, 100, 50))
        leds.np[0] = (255, 0, 0)
        leds.np.write()
        leds.off()
        time.sleep_ms(1)
"""
b = boot(games={"nullg": NULLG})
b.run(1500)
b.send({"type": "start_game", "name": "nullg"})
b.run(500)
seen = []
for _ in range(100):
    b.run(20)
    seen.append(tuple(b.m.leds.np[i] for i in range(3)))
check("games: get a NullLeds, at the FIXED_BRIGHTNESS scalar",
      "LEDS=NullLeds SCALAR=%r" % b.m.FIXED_BRIGHTNESS in b.out(), b.out()[-300:])
bad = [px for pxs in seen for px, c in zip(pxs, CODE) if not _in_band(px, c)]
check("games: the 3 lights keep the breathing code during a game",
      not bad and len(set(seen)) > 1, str(bad[:3]) + " distinct=%d" % len(set(seen)))

# ── Capsule companion (hubtype.txt = splat_capsule): one LED shows c1 -> c2 -> c3 ->
# dark in turn, CYCLE_MS each; breathing when paired, steady unpaired; no fuel gauge (batt
# None); low-battery blinks only if a level were known. Everything else as above.
b = boot(hubtype="splat_capsule", batt=80)
order = b.order
first_flash = min(i for i, n in enumerate(order) if n not in ("network", "espnow", "machine", "ubluetooth"))
check("capsule: prewarm modules first, ubluetooth before any tree module",
      order[:len(radio)] == radio and order.index("ubluetooth") < first_flash, str(order[:8]))
check("capsule: hub type, one LED on G21, internal I2C 8/10, no battery",
      b.m.HUB_TYPE == "splat_capsule" and b.m.leds.num == 1 and b.m.HUB_CONFIG["led_pin"] == 21
      and (b.m.HUB_CONFIG["i2c_sda"], b.m.HUB_CONFIG["i2c_scl"]) == (8, 10)
      and b.m.HUB_CONFIG["has_battery"] is False, str(b.m.HUB_CONFIG))
check("capsule: no fuel gauge read, batt is None",
      b.m._batt is None and "Battery: none on splat_capsule" in b.out(), b.out()[-400:])
check("capsule: identity says hub splat_capsule",
      b.emitted("identity")[0].get("hub") == "splat_capsule", str(b.emitted("identity")))
b.bcast({"type": "status_poll"})
b.run(4000)
reps = b.reports()
check("capsule: status kind splat_companion, battery None",
      reps and reps[0].get("kind") == "splat_companion" and reps[0].get("battery") is None, str(reps[:1]))
check("capsule: splat connected, same ID code", b.m.splat.connected and b.m.splat.code == CODE)


def one_px(b, ms, step=20):
    out = []
    for _ in range(ms // step):
        b.run(step)
        out.append((b.sim.now, b.m.leds.np[0]))
    return out


def runs(samples, match):
    """Consecutive (index of matching code colour, ms held) from the samples."""
    seq = []
    for t, px in samples:
        i = match(px)
        if seq and seq[-1][0] == i:
            seq[-1][2] = t
        else:
            seq.append([i, t, t])
    return [(i, t1 - t0) for i, t0, t1 in seq]


def code_index(px):
    """'off', '1', '2' or '3' (CODE c1..c3), else None."""
    if px == (0, 0, 0):
        return "off"
    for name, c in (("1", CODE[0]), ("2", CODE[1]), ("3", CODE[2])):
        if _in_band(px, c):
            return name
    return None


s = one_px(b, 9000)
r = [x for x in runs(s, code_index)][1:-1]      # drop the partial first and last runs
seq = [i for i, _ in r]
check("capsule paired: the LED is a code colour in the breathing band, or dark",
      all(code_index(px) is not None for _, px in s), str([px for _, px in s if code_index(px) is None][:3]))
# CODE here is WHITE, GREEN, BLUE: the order reads 1 2 3, dark.
k0 = seq.index("off")
check("capsule paired: c1 -> c2 -> c3 -> dark in turn, about 0.7 s each",
      len(seq) >= 8 and seq[k0 + 1:k0 + 9] == ["1", "2", "3", "off"] * 2
      and all(abs(d - b.m.CYCLE_MS) <= 60 for i, d in r), str(r))
g = [px[1] for t, px in s]
check("capsule paired: breathes across the band",
      min(g) <= int((b.m.BREATH_LO + 0.02) * K * G1) and max(g) >= int(0.58 * K * G1), "%d..%d" % (min(g), max(g)))
check("capsule: pure phase rule, c1 c2 c3 dark c1 at 0 / 700 / 1400 / 2100 / 2800 ms",
      [b.m._status_pixels(CODE, False, 100, t) for t in (0, 700, 1400, 2100, 2800)]
      == [(b.m._scale(CODE[i], b.m.BREATH_HI),) for i in (0, 1, 2)] + [((0, 0, 0),)]
      + [(b.m._scale(CODE[0], b.m.BREATH_HI),)], "")
DIST = tuple(b.m.ID_RGB[n] for n in ("RED", "YELLOW", "GREEN"))
ROT = DIST[1:] + DIST[:1]
at = lambda code: [b.m._status_pixels(code, False, 100, t)[0] for t in (100, 800, 1500, 2200)]  # noqa: E731
check("capsule: rotated codes (R Y G vs Y G R) show differently, dark after c3",
      at(DIST) == [b.m._scale(c, b.m.BREATH_HI) for c in DIST] + [(0, 0, 0)] and at(DIST) != at(ROT),
      str(at(DIST)) + str(at(ROT)))

b = boot(hubtype="splat_capsule", splats=())
s = one_px(b, 6000)
r = runs(s, lambda px: {_60(CODE[0]): "1", _60(CODE[1]): "2", _60(CODE[2]): "3", (0, 0, 0): "off"}.get(px))[1:-1]
seq = [i for i, _ in r]
k0 = seq.index("off")
check("capsule unpaired: steady 0.60, c1 c2 c3 dark, 0.7 s each",
      {px for _, px in s} == {_60(c) for c in CODE} | {(0, 0, 0)}
      and seq[k0 + 1:k0 + 5] == ["1", "2", "3", "off"]
      and all(abs(d - b.m.CYCLE_MS) <= 40 for i, d in r), str(r))

# No battery level on the Capsule, so no blinks; the rule itself is the XIAO's.
def red_blinks1(b, ms):
    n, prev = 0, False
    for _ in range(ms // 10):
        b.run(10)
        red = b.m.leds.np[0] == RED2
        if red and not prev:
            n += 1
        prev = red
    return n


b = boot(hubtype="splat_capsule", batt=8)
check("capsule: a gauge reading 8 % is never read: batt None, no red blinks",
      b.m._batt is None and red_blinks1(b, 10000) == 0)
b.m._soc = 8     # as if a level were known
check("capsule: at 8 % (level forced) 3 red blinks per 10 s on the one LED",
      red_blinks1(b, 10000) == 3)

b = boot(hubtype="splat_capsule")
b.run(1000)
b.bcast({"type": "find_device", "mac": MY})
s = one_px(b, 5000)
full = [tuple(int(v * K) for v in c) for c in CODE]
start = min(i for i, (_, px) in enumerate(s) if px in full)   # after the status code
flashes = [px for px, _ in runs(s[start:], lambda px: px) if px != (0, 0, 0)]
check("capsule find me: flashes c1, c2, c3 in turn at full colour (250 ms on/off)",
      b.out().count("Find Me") == 1 and flashes[:6] == full * 2 and set(flashes[:-1]) <= set(full),
      str(flashes[:7]))

b = boot(hubtype="splat_capsule", games={"nullg": NULLG})
b.run(1500)
b.send({"type": "start_game", "name": "nullg"})
b.run(500)
s = one_px(b, 2000)
check("capsule games: NullLeds; the LED keeps the code during a game",
      "LEDS=NullLeds" in b.out() and all(code_index(px) is not None for _, px in s)
      and {"1", "2", "3"} <= {code_index(px) for _, px in s}, str(s[:3]))
check("capsule_boot.py drives the power hold G46 high, nothing else",
      "Pin(46, Pin.OUT, value=1)" in open(os.path.join(compboot.COMP_DIR, "capsule_boot.py")).read())

# ── Splat notes: a short note on every call (user rule: a note off within 1 s) ──
NOTEG = """
SPLATS_LOCAL = 1
import time

def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    while True:
        mt, d, mac = enow.poll()
        if mt in ("stop", "start_game"):
            return
        ev = splats.poll()
        if ev and ev[0] == "press":
            pad.note("note_c")
        time.sleep_ms(1)
"""
b = boot(games={"noteg": NOTEG})
b.run(1500)
b.send({"type": "start_game", "name": "noteg"})
b.run(500)
p0 = len(b.splat().writes)


def press_at(ms_hold=100):
    b.comp.ble.button(SPLAT_A, True)
    b.run(ms_hold)
    b.comp.ble.button(SPLAT_A, False)


for _ in range(3):              # 3 presses 2 s apart; the game never stops a note
    press_at()
    b.run(1900)
w = [(t, n) for t, n, d in b.splat().writes[p0:] if n in ("noteOn", "noteOff")]
ons = [t for t, n in w if n == "noteOn"]
offs = [t for t, n in w if n == "noteOff"]
check("notes: every press sends noteOn (3 presses, 3 notes)", len(ons) == 3, str(w))
check("notes: each noteOn is followed by noteOff within 1 s",
      len(offs) == 3 and all(0 < off - on <= 1000 for on, off in zip(ons, offs))
      and [n for t, n in w] == ["noteOn", "noteOff"] * 3, str(w))
print("  note lengths (ms): %s" % [off - on for on, off in zip(ons, offs)])
p1 = len(b.splat().writes)
press_at()                      # two presses 250 ms apart: the second stops the first
b.run(150)
press_at()
b.run(1500)
w = [(t, n, tuple(d[2:4])) for t, n, d in b.splat().writes[p1:] if n in ("noteOn", "noteOff")]
check("notes: a second press of the same note sends noteOff, then noteOn again",
      [n for t, n, _ in w] == ["noteOn", "noteOff", "noteOn", "noteOff"]
      and w[0][2] == w[2][2] and w[3][0] - w[2][0] <= 1000, str(w))
u = b.m.splat.group.unit(0)
check("notes: nothing held after the automatic stop", u._active_note is None)
b.bcast({"type": "stop"})
b.run(500)
check("notes: game ended", starts(b) == ["noteg"] and len(b.emitted("game_end")) == 1)

# sound() stops a playing note first; note_off() with nothing playing writes nothing.
p2 = len(b.splat().writes)
u.note("note_e")
u.sound("cat")
b.run(2000)
check("notes: note_off() with no note playing is True", u.note_off() is True)
w = [n for t, n, d in b.splat().writes[p2:] if n not in ("readSwitches", "keepAlive")]
check("notes: sound() after a note stops it first; note_off() then writes nothing",
      w == ["noteOn", "noteOff", "playSound"], str(w))
import splat_api  # noqa: E402  (the flash copy)
check("notes: NOTE_MS at most 1000", 0 < splat_api.NOTE_MS <= 1000, str(splat_api.NOTE_MS))
check("driver: no off(), soundOff() or allTasksOff()",
      not [n for o in (u, b.m.splat.group, u.link) for n in ("off", "soundOff", "allTasksOff") if hasattr(o, n)])

# ── A stop is never lost: refused noteOff, link loss, new note while a stop is pending ──
OFFB = b"\x01\x40"      # noteOff
ONB = b"\x00\x40"       # noteOn


def refuse(b, code, times):
    """Make the BLE stack refuse the next `times` writes starting with code.
    Returns the list of refusal times."""
    ble = b.comp.ble
    real = ble.gattc_write
    left = [times]
    at = []

    def write(conn, handle, data, mode=0):
        if bytes(data[:2]) == code and left[0] > 0:
            left[0] -= 1
            at.append(b.sim.now)
            raise OSError(12)
        return real(conn, handle, data, mode)
    ble.gattc_write = write
    return at


def notes_since(b, q):
    return [(t, n, tuple(d[2:4])) for t, n, d in b.splat().writes[q:] if n in ("noteOn", "noteOff")]


def names_since(b, q):
    return [n for t, n, a in notes_since(b, q)]


def drive(b, fn):
    """Call fn (which writes to the Splat) with its prints captured."""
    return b._cap(fn)


b = boot()
u = b.m.splat.group.unit(0)
q = len(b.splat().writes)
drive(b, lambda: u.note("note_c", hold=True))
at = refuse(b, OFFB, 3)
check("refused noteOff: note_off() returns False and keeps the note",
      drive(b, u.note_off) is False and u._active_note is not None)
b.run(1000)
w = notes_since(b, q)
check("refused noteOff: poll() sends it again until accepted, once",
      [n for t, n, a in w] == ["noteOn", "noteOff"] and w[0][2] == w[1][2]
      and u._active_note is None and u.note_off() is True, str(w))
gaps = [t2 - t1 for t1, t2 in zip(at, at[1:])]
check("refused noteOff: tries are at least STOP_RETRY_MS apart",
      len(at) == 3 and min(gaps) >= splat_api.STOP_RETRY_MS, str(at))
b.run(1000)
check("refused noteOff: nothing more is sent afterwards", len(notes_since(b, q)) == 2)
at = refuse(b, OFFB, 10 ** 6)
drive(b, lambda: u.note("note_c", hold=True))
t0 = b.sim.now
for _ in range(100):               # a game calling note_off() in every loop
    drive(b, u.note_off)
    b.run(10)
check("refused noteOff: a game calling note_off() every loop does not flood the link",
      8 <= len(at) <= 11, "%d tries in %d ms" % (len(at), b.sim.now - t0))

b = boot()                         # the timed stop of a short note is refused
u = b.m.splat.group.unit(0)
q = len(b.splat().writes)
drive(b, lambda: u.note("note_c"))
refuse(b, OFFB, 1)
b.run(splat_api.NOTE_MS + 500)
w = notes_since(b, q)
check("refused noteOff on a timed stop: sent again", [n for t, n, a in w] == ["noteOn", "noteOff"]
      and w[1][0] - w[0][0] <= splat_api.NOTE_MS + 3 * splat_api.STOP_RETRY_MS, str(w))

b = boot()                         # a new note, then a sound, while a stop is pending
u = b.m.splat.group.unit(0)
q = len(b.splat().writes)
drive(b, lambda: u.note("note_c", hold=True))
refuse(b, OFFB, 1)
ok = drive(b, lambda: u.note("note_e"))
check("stop pending: a new note is not started over the old one", ok is False
      and names_since(b, q) == ["noteOn"], str(notes_since(b, q)))
b.run(300)
ok = drive(b, lambda: u.note("note_e"))
b.run(1000)
w = notes_since(b, q)
check("stop pending: the old note stops first, then the next note plays", ok is True
      and [(n, a[0]) for t, n, a in w] == [("noteOn", 1), ("noteOff", 1), ("noteOn", 6), ("noteOff", 6)], str(w))
q = len(b.splat().writes)
drive(b, lambda: u.note("note_c", hold=True))
refuse(b, OFFB, 1)
ok = drive(b, lambda: u.sound("cat"))
b.run(500)
w = [n for t, n, d in b.splat().writes[q:] if n in ("noteOn", "noteOff", "playSound")]
check("stop pending: a sound plays, and the note's stop still goes out", ok is True
      and w == ["noteOn", "playSound", "noteOff"], str(w))

HOLDG = """
SPLATS_LOCAL = 1
import time

def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    while True:
        mt, d, mac = enow.poll()
        if mt in ("stop", "start_game"):
            return
        ev = splats.poll()
        if ev:
            print("holdg:", ev[0], time.ticks_ms())
        if ev and ev[0] == "press":
            pad.note("note_c", hold=True)
            pad.color("turnred")
        elif ev and ev[0] == "release" and not IGNORE:
            pad.note_off()
        time.sleep_ms(1)
"""


def holdg(ignore=False):
    b = boot(games={"holdg": "IGNORE = %s\n" % ignore + HOLDG})
    b.run(1500)
    b.send({"type": "start_game", "name": "holdg"})
    b.run(500)
    return b, len(b.splat().writes)


def held(b, ms, after=500):
    b.comp.ble.button(SPLAT_A, True)
    b.run(ms)
    b.comp.ble.button(SPLAT_A, False)
    b.run(after)


for ms in (300, 2000, 8000):         # no time limit while the replies say "pressed"
    b, q = holdg()
    held(b, ms)
    w = notes_since(b, q)
    check("hold: the note lasts as long as the press (%d ms)" % ms,
          [n for t, n, a in w] == ["noteOn", "noteOff"] and abs(w[1][0] - w[0][0] - ms) <= 100, str(w))
b, q = holdg(ignore=True)          # the game never acts on the release
held(b, 1500, 2000)
w = notes_since(b, q)
check("hold: the driver stops the note on the release, whatever the game does",
      [n for t, n, a in w] == ["noteOn", "noteOff"] and abs(w[1][0] - w[0][0] - 1500) <= 100, str(w))

b, q = holdg(ignore=True)          # the release message never arrives
b.comp.ble.button(SPLAT_A, True)
b.run(1000)
t0 = b.sim.now
b.splat().pressed = False
b.run(1000)
w = notes_since(b, q)
check("hold: a lost release message is corrected by the switch replies",
      [n for t, n, a in w] == ["noteOn", "noteOff"] and 0 < w[1][0] - t0 <= 700, "%s from %d" % (w, t0))

b, q = holdg(ignore=True)          # a change the IRQ saw but could not queue
b.comp.ble.button(SPLAT_A, True)
b.run(1000)
b.splat().pressed = False
b.m.splat.hub.links[0]._irq_raw = False
b.run(300)
check("hold: a release dropped from the event queue still stops the note",
      names_since(b, q) == ["noteOn", "noteOff"], str(notes_since(b, q)))

b, q = holdg()                     # link up, but the Splat stops answering
b.comp.ble.button(SPLAT_A, True)
b.run(3000)
check("hold: still sounding at 3 s", names_since(b, q) == ["noteOn"])
b.splat().answers = False
t0 = b.m.splat.hub.links[0].heard_at
b.run(4000)
w = notes_since(b, q)
check("hold: stops HOLD_QUIET_MS after the last button message",
      [n for t, n, a in w] == ["noteOn", "noteOff"]
      and 0 <= w[1][0] - t0 - splat_api.HOLD_QUIET_MS <= 100, "%s from %d" % (w, t0))

b, q = holdg()                     # a reply or two every 1.4 s is enough
b.comp.ble.button(SPLAT_A, True)
for _ in range(6):
    b.splat().answers = False
    b.run(1000)
    b.splat().answers = True
    b.run(400)
check("hold: unanswered reads for 1 s at a time do not stop it", names_since(b, q) == ["noteOn"],
      str(notes_since(b, q)))

# ── readSwitches replies (05 00 xx) against button change messages (03 00 xx) ──
def events_of(b):
    return [ln.split()[1] for ln in b.out().splitlines() if ln.startswith("holdg:")]


b, q = holdg()                     # the press message never arrives
b.splat().pressed = True
b.run(1000)
check("replies: a lost press message is corrected by the switch replies",
      events_of(b) == ["press"] and names_since(b, q) == ["noteOn"], str(events_of(b)))
b.comp.ble.button(SPLAT_A, False)
b.run(1000)
check("replies: and its release ends it, once", events_of(b) == ["press", "release"]
      and names_since(b, q) == ["noteOn", "noteOff"], str(events_of(b)))

for delay in (130, 280):           # replies sampled before a change arrive after it: one, or two
    b, q = holdg()
    sys.modules["ubluetooth"].REPLY_MS = delay
    edges = []
    for k in range(24):            # changes at every phase of the 150 ms poll
        b.comp.ble.button(SPLAT_A, k % 2 == 0)
        edges.append("press" if k % 2 == 0 else "release")
        b.run(507)
    check("replies: out-of-date ones (%d ms) make no false press or release" % delay, events_of(b) == edges,
          "%d events for %d changes" % (len(events_of(b)), len(edges)))

b, q = holdg()                     # one stray reply, as 05 00 0F on an idle Splat
link = b.m.splat.hub.links[0]
drive(b, lambda: link._process_notification(b"\x05\x00\x0f"))
b.run(1000)
check("replies: a single stray one makes no press", events_of(b) == [], str(events_of(b)))

got = []
link._handle_button = lambda v, polled=False: got.append((v, polled))
for msg, want in ((b"\x03\x00\x0f", [(15, False)]), (b"\x05\x00\x00", [(0, True)]),
                  (b"\x05\x00\x00\x05\x00\x0f", [(0, True), (15, True)]),
                  (b"\x05\x00\x00\x03\x00\x01", [(0, True), (1, False)]),
                  (b"\x05\x00\x00" * 4, [(0, True)] * 4),
                  (b"", []), (b"\x05", []), (b"\x05\x00", []), (b"\x05\x01\x0f", []),
                  (b"\x05\x00\x00\x05", []), (b"\x05\x00\x0f\x00\x20\x13", []),
                  (b"\x00\x20\x13\x00", []), (b"\x00\x00\x0f", [])):
    del got[:]
    drive(b, lambda: link._process_notification(memoryview(msg)))
    check("replies: %s is read as %s" % (msg.hex() or "an empty message", want or "nothing"), got == want, str(got))
del link._handle_button

b = boot()                         # hold=True with the button up (a wand event)
u = b.m.splat.group.unit(0)
q = len(b.splat().writes)
drive(b, lambda: u.note("note_c", hold=True))
b.run(2000)
w = notes_since(b, q)
check("hold: on a Splat that is not pressed it is a short note", [n for t, n, a in w] == ["noteOn", "noteOff"]
      and abs(w[1][0] - w[0][0] - splat_api.NOTE_MS) <= 60, str(w))

b, q = holdg()                     # the link drops while the Splat is pressed
b.comp.ble.button(SPLAT_A, True)
b.run(500)
b.comp.ble.drop(SPLAT_A)
b.run(50)
ev = [ln.split()[1] for ln in b.out().splitlines() if ln.startswith("holdg:")]
check("link dropped mid-hold: the game gets a release at once", ev == ["press", "release"], str(ev))
check("link dropped mid-hold: no noteOff yet, the note is kept", names_since(b, q) == ["noteOn"])
b.splat().pressed = False          # let go while the link is down
b.run(3000)
w = notes_since(b, q)
check("link dropped mid-hold: the noteOff goes out after the reconnect", b.m.splat.connected
      and [n for t, n, a in w] == ["noteOn", "noteOff"] and w[0][2] == w[1][2], str(w))
held(b, 300)
check("link dropped mid-hold: the next press plays again",
      names_since(b, q) == ["noteOn", "noteOff"] * 2, str(notes_since(b, q)))

b, q = holdg()                     # still pressed after the reconnect
b.comp.ble.button(SPLAT_A, True)
b.run(500)
b.comp.ble.drop(SPLAT_A)
b.run(3000)
check("link dropped, still pressed: the old note stops, then a new press plays",
      names_since(b, q) == ["noteOn", "noteOff", "noteOn"], str(notes_since(b, q)))
b.comp.ble.button(SPLAT_A, False)
b.run(300)
check("link dropped, still pressed: the release stops it", names_since(b, q)[-1] == "noteOff")

BLACK = [0xFF, 0x3F, 0, 0, 0]      # setLEDs on all 14, off


def cleared(b, q):
    """(index of the noteOff, index of the all-off write) since q, or None each."""
    ws = b.splat().writes[q:]
    off = [i for i, (t, n, d) in enumerate(ws) if n == "noteOff"]
    dark = [i for i, (t, n, d) in enumerate(ws) if n == "setLEDs" and list(d[2:]) == BLACK]
    return (off[0] if off else None, dark[-1] if dark else None)


b, q = holdg()                     # the game ends mid-note
b.comp.ble.button(SPLAT_A, True)
b.run(500)
b.bcast({"type": "stop"})
b.run(500)
off, dark = cleared(b, q)
check("game end mid-note: noteOff sent, then the lights cleared", len(b.emitted("game_end")) == 1
      and None not in (off, dark) and off < dark, str(b.splat().cmds()[-8:]))
b, q = holdg()
b.comp.ble.button(SPLAT_A, True)
b.run(500)
refuse(b, OFFB, 2)
b.bcast({"type": "stop"})
b.run(1000)
off, dark = cleared(b, q)
check("game end mid-note, noteOff refused: the idle loop sends it", None not in (off, dark)
      and b.m.splat.group.unit(0)._active_note is None, str(b.splat().cmds()[-8:]))
b, q = holdg()
u = b.m.splat.group.unit(0)
u.waiting("turnblue")
b.comp.ble.drop(SPLAT_A)
b.bcast({"type": "stop"})
b.run(100)
check("game end with the link down: waiting() does not go on after it", u._spin is None)

# ── Splat Piano (built in): press = held note, release = note_off, never dark ──
PIANO_LIT = {"inner": 0x1555, "outer": 0x2AAA}


def piano():
    b = boot()
    b.run(sys.modules["mini_splat"].PAIR_SETTLE_MS + 500)
    b.send({"type": "start_game", "name": "splat_piano"})
    b.run(1000)
    return b, len(b.splat().writes)


def led_states(b, since=0):
    """The 14 LEDs after every setLEDs write from `since` on: [(ms, (rgb, ...)), ...]."""
    leds, out = [(0, 0, 0)] * 14, []
    for i, (t, n, d) in enumerate(b.splat().writes):
        if n != "setLEDs":
            continue
        m = d[2] | d[3] << 8
        leds = [tuple(d[4:7]) if m >> k & 1 else c for k, c in enumerate(leds)]
        if i >= since:
            out.append((t, tuple(leds)))
    return out


def lit_parts(leds):
    return [p for p, m in PIANO_LIT.items() if all(any(leds[k]) for k in range(14) if m >> k & 1)]


for ms in (150, 2000, 6000):
    b, q = piano()
    check("piano: waits with the inner ring lit", lit_parts(led_states(b)[-1][1]) == ["inner"])
    held(b, ms)
    w = notes_since(b, q)
    check("piano: a %d ms press plays for as long as it is held" % ms,
          [n for t, n, a in w] == ["noteOn", "noteOff"] and abs(w[1][0] - w[0][0] - ms) <= 100, str(w))
    st = led_states(b, q)
    check("piano: all lit while pressed, the hint again after the release, never dark",
          lit_parts(st[0][1]) == ["inner", "outer"] and lit_parts(st[-1][1]) == ["inner"]
          and all(any(map(any, l)) for t, l in st), str(st))
b, q = piano()
for _ in range(5):
    held(b, 100, 100)
b.run(500)
check("piano: five quick presses (100 ms on, 100 ms off) give five notes",
      names_since(b, q) == ["noteOn", "noteOff"] * 5, str(notes_since(b, q)))
b, q = piano()
b.comp.ble.button(SPLAT_A, True)
b.run(1000)
b.splat().pressed = False          # the release message is lost
b.run(1000)
check("piano: a lost release message still ends the note, and the hint returns",
      names_since(b, q) == ["noteOn", "noteOff"]
      and lit_parts(led_states(b)[-1][1]) == ["inner"], str(notes_since(b, q)))
held(b, 200)
check("piano: plays again after that", names_since(b, q) == ["noteOn", "noteOff"] * 2)
b, q = piano()
b.comp.ble.button(SPLAT_A, True)
b.run(400)
b.comp.ble.drop(SPLAT_A)
b.splat().pressed = False
b.run(3000)
check("piano: link dropped mid-press: stopped after the reconnect, hint relit",
      names_since(b, q) == ["noteOn", "noteOff"] and b.m.splat.connected
      and lit_parts(led_states(b)[-1][1]) == ["inner"], str(notes_since(b, q)))
b.comp.ble.button(SPLAT_A, True)
b.run(300)
b.bcast({"type": "stop"})
b.run(500)
off, dark = cleared(b, len(b.splat().writes) - 12)
check("piano: ended mid-note: note stopped and lights cleared", None not in (off, dark),
      str(b.splat().cmds()[-8:]))

# ── jumpin (built in): never dark ──
b = boot()
b.run(sys.modules["mini_splat"].PAIR_SETTLE_MS + 500)
b.send({"type": "start_game", "name": "jumpin"})
b.run(1000)
q = len(b.splat().writes)
b.run(1000)
check("jumpin: spins while it waits", any(any(map(any, l)) for t, l in led_states(b, q)))
held(b, 500, 1000)
# waiting() clears the ring one write before it lights its first LED.
st = led_states(b, q)
dark = [t2 - t1 for (t1, l), (t2, _) in zip(st, st[1:]) if not any(map(any, l))]
check("jumpin: never dark longer than one write", any(any(map(any, l)) for t, l in st[-2:])
      and max(dark or [0]) <= 60, str(dark))
b.comp.ble.drop(SPLAT_A)
b.run(3000)
q = len(b.splat().writes)
b.run(1000)
check("jumpin: spins again after a reconnect", any(any(map(any, l)) for t, l in led_states(b, q)))

# ── Pairing (user 2026-12-03): nothing kept; first Splat seen, after a random wait;
# a failed attempt or a drop forgets it and searches again; the ID code goes to the
# Splat PAIR_SETTLE_MS after connect, only if the link held. ──
def glow_writes(b, since=0):
    return [(t, d[2] | d[3] << 8) for t, n, d in b.splat().writes[since:] if n == "setLEDs"]


b = boot(splats=(SPLAT_A,))
ms = sys.modules["mini_splat"]
t0 = b.m.splat._linked_at
check("pairing: connected, settle timer running", b.m.splat.connected and t0 is not None, str(t0))
b.run(t0 + ms.PAIR_SETTLE_MS - 100 - b.sim.now)
check("pairing: no ID code on the Splat before PAIR_SETTLE_MS", glow_writes(b) == [], str(glow_writes(b)))
b.run(300)
g = glow_writes(b)
check("pairing: ID code sent PAIR_SETTLE_MS after connect",
      g and all(t - t0 >= ms.PAIR_SETTLE_MS for t, m in g), str(g))

b = boot(splats=(SPLAT_A,))
t0 = b.m.splat._linked_at
b.run(t0 + 3000 - b.sim.now)
disc = b.m.splat.hub.discoveries
b.comp.ble.drop(SPLAT_A)               # drop at 3 s; the Splat advertises again
b.run(2500)
check("pairing: a drop at 3 s sends no ID code", glow_writes(b) == [], str(glow_writes(b)))
check("pairing: after the drop it forgets the Splat and searches again (no reconnect by address)",
      "forgetting AB:42:00:00:7E:B6" in b.out() and b.m.splat.hub.discoveries > disc,
      "discoveries %d -> %d" % (disc, b.m.splat.hub.discoveries))
t1 = b.m.splat._linked_at
b.run(ms.PAIR_SETTLE_MS + 500)
check("pairing: found again; ID code PAIR_SETTLE_MS after the new connect",
      b.m.splat.connected and t1 is not None and t1 > t0 + 3000
      and glow_writes(b) and all(t - t1 >= ms.PAIR_SETTLE_MS for t, m in glow_writes(b)),
      str((t0, t1, glow_writes(b))))

# Battery swap: the Splat goes away, another is switched on; the companion takes it.
b.comp.ble.periph(SPLAT_A).available = False
b.comp.ble.drop(SPLAT_A)
b.comp.splat(SPLAT_B)
b.run(12000)
check("pairing: battery swap -> the new Splat is found and connected",
      b.m.splat.connected and b.m.splat.address() == SPLAT_B, str(b.m.splat.address()))

# Two companions, one Splat: one connects; the other's attempt fails, it keeps no
# address and goes back to searching (a connected Splat stops advertising).
ms = sys.modules["mini_splat"]          # this boot's copy (boot() re-imports the tree)
sim2, bus2 = wandsim.new_sim()
w1 = wandsim.Wand(sim2, bus2, "AA:00:00:00:00:01", "c1")
w2 = wandsim.Wand(sim2, bus2, "AA:00:00:00:00:02", "c2")
shared = w1.ble.periph(SPLAT_A) or w1.splat(SPLAT_A)
w2.ble.periphs.append(shared)
pair = {}


def companion(name, jitter):
    def run():
        import time as _t
        m = ms.MiniSplat()
        m._jitter = lambda: jitter
        pair[name] = m
        while True:
            m.take_connect()
            m.poll()
            _t.sleep_ms(5)
    return run


old = sys.stdout
sys.stdout = buf2 = __import__("io").StringIO()
try:
    sim2.spawn("c1", companion("c1", 0), w1)
    sim2.spawn("c2", companion("c2", 1500), w2)
    sim2.run(1400)
    both = [pair[n].hub.links[0].mac_address for n in ("c1", "c2")]
    sim2.run(30000)
finally:
    sys.stdout = old
c1, c2 = pair["c1"], pair["c2"]
check("two companions: both found the one Splat before either connected", both == [SPLAT_A, SPLAT_A], str(both))
check("two companions: the first (no wait) holds the Splat",
      c1.connected and c1.address() == SPLAT_A, str(c1.address()))
check("two companions: the second's attempt failed; it keeps no address and searches again",
      not c2.connected and c2.address() is None and c2.hub.links[0].failed_attempts >= 1
      and c2.hub.discoveries >= 2, "addr %s failed %d discoveries %d" % (
          c2.address(), c2.hub.links[0].failed_attempts, c2.hub.discoveries))
check("two companions: nothing pinned or saved", compboot.read_pin() is None)
ms.CONNECT_JITTER_MS = 1500
draws = [ms.MiniSplat._jitter(c1) for _ in range(300)]
ms.CONNECT_JITTER_MS = 0
check("pairing: the wait before an attempt is random in 0..1500 ms",
      min(draws) >= 0 and max(draws) <= 1500 and max(draws) - min(draws) > 1000, str((min(draws), max(draws))))

# ── waiting(): a spinner on the inner ring while a game waits (user 2026-12-03) ──
INNER = (0, 2, 4, 6, 8, 10, 12)
INNER_MASK = sum(1 << i for i in INNER)


def spin_writes(b, since):
    return [(t, d[2] | d[3] << 8, tuple(d[4:7])) for t, n, d in b.splat().writes[since:] if n == "setLEDs"]


b = boot()
b.run(sys.modules["mini_splat"].PAIR_SETTLE_MS + 500)      # past the ID-code glow
u = b.m.splat.group.unit(0)
api = sys.modules[type(u).__module__]
q = len(b.splat().writes)
check("waiting: unknown colour refused", u.waiting("turnbrown") is False)
check("waiting: starts", u.waiting("turnblue") is True)
b.run(3600)
w = spin_writes(b, q)
lit = [(t, m) for t, m, c in w if c != (0, 0, 0)]
check("waiting: writes only inner-ring LEDs", w and all(m & ~INNER_MASK == 0 for t, m, c in w),
      str([hex(m) for t, m, c in w][:6]))
check("waiting: first step clears the ring, then one lit LED steps around it in order",
      w[0][1] == INNER_MASK and w[0][2] == (0, 0, 0)
      and [m for t, m in lit][:8] == [1 << i for i in INNER] + [1 << INNER[0]]
      and all(c == api.COLOR_RGB["turnblue"] for t, m, c in w if c != (0, 0, 0)), str(lit[:8]))
gaps = [t2 - t1 for (t1, _), (t2, _) in zip(lit, lit[1:])]
check("waiting: steps no faster than SPIN_MS (>= 300), at most 2 writes a step",
      api.SPIN_MS >= 300 and gaps and min(gaps) >= api.SPIN_MS
      and len(w) <= 2 * (len(lit) + 1), "SPIN_MS %d gaps %s writes %d lit %d" % (api.SPIN_MS, gaps[:4], len(w), len(lit)))
for stop in (lambda: u.color("turnred"), lambda: u.sound("cat"), lambda: u.note("note_c"),
             lambda: u.play(["turngreen"])):
    u.waiting("turngreen")
    b.run(1000)
    stop()
    q = len(b.splat().writes)
    b.run(2000)
    left = [x for x in spin_writes(b, q)]
    check("waiting: stopped by color/sound/note/play (no spinner writes after)", left == [], str(left[:3]))

WAITG = """
SPLATS_LOCAL = 1
import time

def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    pad.waiting("turnblue")
    flash_end = None
    while True:
        mt, d, mac = enow.poll()
        if mt in ("stop", "start_game"):
            return
        ev = splats.poll()
        if ev and ev[0] == "press":
            pad.color("turnred")
            flash_end = time.ticks_add(time.ticks_ms(), 500)
        if flash_end is not None and time.ticks_diff(time.ticks_ms(), flash_end) >= 0:
            flash_end = None
            pad.color("turnoff")
            pad.waiting("turnblue")
        time.sleep_ms(1)
"""
b = boot(games={"waitg": WAITG})
b.run(1000)
b.send({"type": "start_game", "name": "waitg"})
b.run(500)
q = len(b.splat().writes)
b.run(2000)
check("waiting in a game: the spinner runs from the game's splats.poll()",
      len([1 for t, m, c in spin_writes(b, q) if c != (0, 0, 0)]) >= 4)
b.comp.ble.button(SPLAT_A, True)
b.run(100)
b.comp.ble.button(SPLAT_A, False)
b.run(1500)
w = spin_writes(b, q)
cols = [c for t, m, c in w if m & ~INNER_MASK]
check("waiting in a game: press flashes red, then the spinner resumes",
      api.COLOR_RGB["turnred"] in [c for t, m, c in w] and spin_writes(b, len(b.splat().writes) - 4)
      and all(m & ~INNER_MASK == 0 for t, m, c in spin_writes(b, len(b.splat().writes) - 4)), str(w[-6:]))
b.bcast({"type": "stop"})
b.run(500)

# ── P11/P12/P13: a SPLATS_LOCAL game starts with no Splat; a Splat found later plays;
# the Splat is cleared at game start ──
PRESSG = NOTEG.replace('pad.note("note_c")', 'print("pressg: press")')
b = boot(splats=(), games={"pressg": PRESSG})
b.run(1500)
b.send({"type": "start_game", "name": "pressg"})
b.run(500)
check("no Splat: SPLATS_LOCAL game starts anyway", starts(b) == ["pressg"] and not b.emitted("error"),
      str(b.emitted("error")))
b.comp.splat(SPLAT_A)           # a Splat wakes up mid-game
b.run(8000)
check("no Splat: the search finds a Splat during the game", b.m.splat.connected)
b.comp.ble.button(SPLAT_A, True)
b.run(100)
b.comp.ble.button(SPLAT_A, False)
b.run(500)
check("no Splat: the later Splat's press reaches the game", "pressg: press" in b.out())
b.bcast({"type": "stop"})
b.run(500)

b = boot(games={"pressg": PRESSG})
b.run(b.m.splat._linked_at + sys.modules["mini_splat"].PAIR_SETTLE_MS + 500 - b.sim.now)
q = len(b.splat().cmds())
b.send({"type": "start_game", "name": "pressg"})
b.run(500)
check("game start: the Splat is cleared", ("setLEDs", [0x01, 0x50] + BLACK) in [(n, list(d)) for n, d in b.splat().cmds()[q:]],
      str(b.splat().cmds()[q:]))
b.bcast({"type": "stop"})
b.run(500)

# ── The two mute commands can never reach a Splat ──
u = b.m.splat.group.unit(0)
q = len(b.splat().writes)
check("mute commands: refused by the low-level write",
      [drive(b, lambda: u.link._write_command(bytearray(x)))
       for x in (b"\x02\x00", b"\x04\x00", b"\x02\x00\x01")] == [False] * 3
      and "Splat command 02 00 refused" in b.out() and "Splat command 04 00 refused" in b.out()
      and drive(b, lambda: u.link.LEDsOff(1, 0)) is True, str(b.splat().writes[q:]))
bad = [(t, d) for x in BOOTS for p in x.comp.ble.periphs for t, n, d in p.writes
       if bytes(d[:2]) in (b"\x02\x00", b"\x04\x00")]
check("mute commands: no 02 00 or 04 00 written in any test above (%d boots)" % len(BOOTS),
      len(BOOTS) > 30 and bad == [], str(bad[:3]))

check.finish("companion tests passed")
