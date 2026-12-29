"""The whole station, simulated: cards, radio, loading and running games.
Run: python3 tests/test_station.py"""
import hashlib
import json
import os
import time

import tlboot
from tlboot import CTL, ME, Station, device_file
from tlsim import Chain, Pin, lights, lit, most_flashes, wandsim

check = wandsim.Checker()

LOOP = '''
def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
    import time
    from cards import wants_out
    leds.set_all("BLUE")
    n = 0
    while True:
        mt, d, m = enow.poll()
        if mt in ("stop", "start_game"):
            return
        for b in leds.presses():
            enow.broadcast({"type": "pressed", "b": b})
        n += 1
        if n % 12 == 0 and wants_out(nfc, "loopgame"):
            return
        time.sleep_ms(20)
'''
CRASH = '''
def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
    leds.set_all("PURPLE", 5000)
    leds.wait(1000)
    raise ValueError("a bug in the game")
'''
SHORT = '''
def play(nfc, leds, buz, accel, i2c, enow):
    import time
    leds.set_side("a", ["CYAN", "OFF", "OFF"])
    for _ in range(50):
        enow.poll()
        time.sleep_ms(20)
'''
READY = 3000            # start up is over by then
GAMES = {"loopgame": LOOP, "crash": CRASH, "short": SHORT, "broken": "def play(:\n"}


def running(s, slug):
    return s.main._RUNNING == slug


def pulses(start):
    """Color of the last full-strength pulse since start: "red", "amber" ..."""
    names = {(24, 0, 0): "red", (24, 6, 0): "amber"}
    seen = [names.get(lights(raw)["a"][0]) for ms, raw in Chain.log
            if ms >= start and len(set(lights(raw)["a"] + lights(raw)["b"])) == 1]
    seen = [n for n in seen if n]
    return seen[-1] if seen and len(set(seen)) == 1 else str(set(seen))


def host(files, lose=lambda n: False, busy=False):
    """A controller that serves game files, as code_sender.py does."""
    def script(w):
        offer, n = None, 0
        while True:
            time.sleep_ms(1)
            src, msg = w.irecv(0)
            if msg is None:
                continue
            try:
                d = json.loads(msg)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if d.get("type") == "code_req":
                slug = d["slug"]
                data = files.get(slug, "").encode()
                offer = {"type": "code_offer", "id": d["id"], "name": slug + ".py", "size": len(data),
                         "sha": hashlib.sha256(data).hexdigest(), "chunks": -(-len(data) // 200), "chunk": 200}
                if busy:
                    offer = {"type": "code_offer", "id": d["id"], "size": 0, "why": "busy", "retry_ms": 2000}
                script.reqs.append(d)
                w.send(src, json.dumps(offer), False)
            elif d.get("type") == "code_get":
                for q in range(d["from"], d["from"] + d["n"]):
                    n += 1
                    time.sleep_ms(4)
                    if not lose(n):
                        w.send(src, b"CX" + bytes([d["id"], q >> 8, q & 255]) + data[q * 200:q * 200 + 200], False)
            elif d.get("type") == "code_done":
                script.done.append(d)
    script.reqs, script.done = [], []
    return script


# ---- start up ----
s = Station().run(READY)
check("start up: fills from the bottom, then red", s.frames() == ["000", "001", "011", "111", "000", "100"], str(s.frames()))
check("one LED object, antenna pins as in the shared radio code", Chain.made == 1
      and Pin.levels.get(3) == 0 and Pin.levels.get(14) == 0, str(Chain.made))
check("only the pins of this station are used", Pin.used == {0, 1, 2, 3, 14, 18, 22, 23}, str(sorted(Pin.used)))

s = Station(reader=False, games=GAMES)
s.press(5000, "green")
s.tell(6000, {"type": "start_game", "name": "loopgame"})
s.run(4500)
check("no card reader: middle amber for 2 s, then red", "010" in s.frames() and lit() == "a:100 b:100", str(s.frames()))
s.run(5500)
check("...buttons still work", lit() == "a:001 b:001")
s.run(6500)
check("...games still start by radio", running(s, "loopgame") and lit() == "a:111 b:111")

s = Station(radio=False, games=GAMES)
s.press(5000, "yellow")
s.show_card(6000, "loopgame")
s.run(4500)
check("no radio: bottom amber for 2 s, then red", s.frames()[-2:] == ["000", "100"] and s.frames().count("001") == 2, str(s.frames()))
s.run(5500)
check("...buttons still work", lit() == "a:010 b:010")
s.run(9000)
check("...games still start by card", running(s, "loopgame"))
s.show_card(10000, "stop")
s.run(12000)
check("...and stop by card", s.main._RUNNING is None and lit() == "a:010 b:010", lit())
s.show_card(13000, "getcode:newgame")
s.run(17000)
check("...a load says it didn't work and the light comes back", lit() == "a:010 b:010" and "111" in s.frames(13000))

# ---- buttons with the real loop ----
s = Station()
slow = []
for i in range(60):
    at = READY + i * 737
    s.press(at, ("red", "yellow", "green")[(i + 1) % 3], ms=50)
for i in range(60):
    at = READY + i * 737
    s.run(at)
    want = {"red": "100", "yellow": "010", "green": "001"}[("red", "yellow", "green")[(i + 1) % 3]]
    s.sim.run_until(lambda: lit()[2:5] == want, 700)
    slow.append(s.sim.now - at)
check("60 presses at every point of the loop: each shows, within 50 ms", max(slow) <= 50, "slowest %d ms" % max(slow))

s = Station()
s.show_card(READY, "unknown card", ms=900)
for k, b in enumerate(("yellow", "green")):
    s.press(READY + 150 + k * 200, b, 60)
s.run(READY + 4000)
check("2 presses while a card is read: the last one is showing after it", lit() == "a:001 b:001", lit())
s = Station()
Pin_all = ("red", "yellow", "green")
for b in Pin_all:
    s.press(READY, b, 100)
s.run(READY + 1000)
check("three buttons at once: the last one wins", lit() == "a:001 b:001")
s.press(5000, "red", 20000)
s.run(24000)
n = len(Chain.log)
check("held for 20 s: its light stays on, nothing repeats", lit() == "a:100 b:100" and s.frames(5100, 24000) == [])

# ---- games by card and radio ----
s = Station(games=GAMES)
s.show_card(READY, "loopgame", ms=4000)
s.run(READY + 1900)
check("game card: a purple pulse, then the game", running(s, "loopgame") and lights()["a"][0] == (0, 0, 24))
s.press(READY + 2100, "red", 50)
s.press(READY + 2300, "red", 50)
s.press(READY + 2500, "green", 50)
s.run(READY + 4500)
got = [m["b"] for m in s.sent("pressed")]
check("in a game, presses during its card checks all arrive", got == ["red", "red", "green"], str(got))
check("...and its own card, still on the reader, does not end it", running(s, "loopgame"))
s.show_card(8000, "stop")
s.run(9500)
check("stop card: game over, back to red", s.main._RUNNING is None and lit() == "a:100 b:100", lit())
s.tell(10000, {"type": "start_game", "name": "loopgame"})
s.run(10200)
a = running(s, "loopgame")
s.tell(11000, {"type": "stop"})
s.run(11250)
check("start and stop by radio, stop within 250 ms", a and s.main._RUNNING is None and lit() == "a:100 b:100", lit())
s.tell(12000, {"type": "start_game", "name": "loopgame"})
s.run(12200)
s.tell(12300, {"type": "start_game", "name": "short"})
s.run(12400)
check("start_game in a game switches to the new one", running(s, "short") and lit() == "a:100 b:000", lit())
s.run(14000)
check("a game that ends by itself: back to red", s.main._RUNNING is None and lit() == "a:100 b:100")
s.tell(15000, {"type": "start_game", "name": "wandgame"})
s.run(16500)
check("a start_game for a game not here (a wand game) shows nothing", s.frames(15000) == [])
s.show_card(17000, "wandgame")
s.run(20500)
check("a card for a game not here: red, then back", pulses(17500) == "red" and lit() == "a:100 b:100")

# ---- lost message ----
s = Station(games=GAMES)
s.tell(READY, {"type": "start_game", "name": "loopgame"})
s.run(READY + 200)
lost = []


def drop_first(src, dst, obj):
    if dst == ME and isinstance(obj, dict) and obj.get("type") == "stop" and not lost:
        lost.append(1)
        return True
    return False


s.bus.drop_frame = drop_first
s.tell(5000, {"type": "stop"}, times=3)
s.run(5400)
check("the first stop is lost: a later copy still ends the game", lost and s.main._RUNNING is None and lit() == "a:100 b:100")

# ---- errors in games ----
s = Station(games=GAMES)
s.tell(READY, {"type": "start_game", "name": "crash"})
s.run(READY + 990)
a = running(s, "crash") and lit() == "a:111 b:111"
s.run(READY + 5000)
dark = [ms for ms, raw in Chain.log if ms > READY + 500 and not any(raw)]
check("a game that crashes in a fade: all off, didn't work, back to red, fade gone",
      a and dark and s.main._RUNNING is None and lit() == "a:100 b:100" and s.frames(READY + 4000) == [], str(s.frames(READY)))
s.press(9000, "green")
s.run(9500)
check("...the station carries on", lit() == "a:001 b:001")
s.show_card(10000, "broken")
s.run(14000)
check("a game that cannot be read: didn't work, then back", lit() == "a:001 b:001" and s.frames(10000).count("111") >= 2, str(s.frames(10000)))
check("the whole run stayed within the flash limit", most_flashes() <= 3, str(most_flashes()))

# ---- Find Me ----
s = Station(games=GAMES)
s.tell(READY, {"type": "start_game", "name": "loopgame"})
s.tell(4000, {"type": "find_device", "mac": ME}, times=3)
s.run(4300)
six = lights()
one = six["a"][0]
check("Find Me in a game: all six in one ID color", any(one) and set(six["a"] + six["b"]) == {one} and one != (0, 0, 24), str(one))
s.run(8900)
a = lights()["a"][0] == one
s.run(9500)
check("...for 5 s, then the game starts again", a and running(s, "loopgame") and lights()["a"][0] == (0, 0, 24))
s.tell(10000, {"type": "stop"})
s.tell(11000, {"type": "find_device", "mac": "02:00:00:00:00:CC"})
s.run(12000)
check("Find Me for another device is ignored", lit() == "a:100 b:100" and s.frames(11000) == [])

# ---- status, classroom ----
s = Station(games=GAMES)
s.tell(READY, {"type": "status_poll"})
s.run(8000)
r = s.sent("status_report")[0]
check("status_report: type, version, battery null, games",
      r["kind"] == "traffic_light" and r["battery"] is None and r["v"] == "0.2.0" and len(r["g"]) == 4, str(r))
check("...under 240 bytes", len(json.dumps(r, separators=(",", ":"))) <= 240)
s.show_card(9000, "claim@7a3f")
s.run(12500)
check("claim card: saved, all green, back to red", device_file() == {"cls": "7a3f"} and "111" in s.frames(9000)
      and lit() == "a:100 b:100", str(device_file()))
s.tell(13000, {"type": "set_config", "mac": ME, "cls": "7a3f", "nk": "T1", "sh": "STAR", "co": "TEAL"})
s.run(13500)
check("set_config: name and color saved, no shape", device_file() == {"cls": "7a3f", "nk": "T1", "co": "TEAL"}, str(device_file()))
check("...answered with one status_report", s.sent("status_report")[-1].get("nk") == "T1")
s.tell(14000, {"type": "start_game", "name": "loopgame", "cls": "bbbb"})
s.run(14500)
check("another classroom's start_game is ignored", s.main._RUNNING is None)
s.tell(15000, {"type": "find_device", "mac": ME, "cls": "7a3f"})
s.run(15500)
check("Find Me now uses the color that was set", lights()["b"][2] == (0, 18, 8), str(lights()["b"][2]))

# ---- loading ----
NEW = LOOP.replace("loopgame", "newgame").replace("BLUE", "PINK") + "# padding\n" * 400
for how in ("card", "code_push"):
    s = Station(games=GAMES)
    h = host({"newgame": NEW}, lose=lambda n: n % 9 == 0)
    s.controller(h, start_ms=READY - 100)
    if how == "card":
        s.show_card(READY, "getcode:newgame@7a3f")
    else:
        s.tell(READY, {"type": "code_push", "mac": ME, "slug": "newgame", "host": "7a3f", "replace": "short"})
    s.sim.run_until(lambda: s.restarted, 20000)
    f = s.frames(READY)
    check("load by %s, 1 frame in 9 lost: fills upward, green, restarts" % how,
          s.restarted and h.done and h.done[-1]["ok"] and f[-4:] == ["001", "011", "111", "000"], str(f))
    check("...asks as a traffic_light, names the controller", h.reqs[0]["hub"] == "traffic_light" and h.reqs[0]["host"] == "7a3f")
    check("...within the flash limit", most_flashes() <= 3, str(most_flashes()))
    s = Station(keep=True).run(1500)
    check("...after the restart the game runs, with no start up fill", running(s, "newgame")
          and s.frames() in (["000", "111"], ["000", "100", "000", "111"]), str(s.frames()))
kept = [n for n in os.listdir(tlboot.GAMES) if n.endswith(".py")]
check("at most 3 loaded games are kept; code_push names the one to drop", len(kept) == 3, str(kept))
check("...and it was dropped", "short.py" not in os.listdir(tlboot.GAMES))

for what, want, serve, ms in (
        ("no controller answers", "red", None, 9000),
        ("the controller lacks the game", "amber", host({}), 9000),
        ("the controller stays busy", "amber", host({"newgame": NEW}, busy=True), 140000),
        ("the transfer breaks off", "red", host({"newgame": NEW}, lose=lambda n: n > 6), 30000),
        ("the file does not compile", "red", host({"newgame": "def play(:\n"}), 9000)):
    s = Station(games=GAMES)
    if serve:
        s.controller(serve, start_ms=READY - 100)
    s.press(READY - 500, "yellow")
    s.show_card(READY, "getcode:newgame")
    s.run(READY + ms)
    check("load fails, %s: %s, back to yellow" % (what, want),
          pulses(READY + 500) == want and not s.restarted and lit() == "a:010 b:010" and "newgame.py" not in os.listdir(tlboot.GAMES), pulses(READY + 500))

# ---- left alone ----
s = Station()
s.run(READY + 605000)
dim = lights()["a"][0][0]
s.show_card(s.sim.now + 100, "stop")
s.run(s.sim.now + 3000)
check("dims after 10 minutes and a card wakes it", dim == 5 and lights()["a"][0][0] == 24, str(dim))
check.finish("all station checks passed (simulated)")
