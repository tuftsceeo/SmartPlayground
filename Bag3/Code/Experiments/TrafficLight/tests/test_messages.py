"""light and light_btn, with the real main loop. Run: python3 tests/test_messages.py"""
import json

from tlboot import ME, Station
from tlsim import Chain, lights, lit, most_flashes, wandsim

check = wandsim.Checker()
T = 3000
GAME = '''
def play(nfc, leds, buz, accel, i2c, enow):
    import time
    leds.set_all("BLUE")
    while enow.poll()[0] not in ("stop", "start_game"):
        time.sleep_ms(20)
'''


def light(c, **more):
    return dict({"type": "light", "c": c}, **more)


s = Station(games={"blue": GAME}, claimed="7a3f")
s.tell(T, light(["OFF", "OFF", "GREEN"]), times=3)
s.run(T + 400)
check("light: both sides without s", lit() == "a:001 b:001")
s.tell(4000, light(["OFF", [0, 60, 200], "OFF"], s="a"))
s.run(4400)
check("light: one side, r,g,b, the other side keeps its colors", lit() == "a:010 b:001", lit())
s.press(5000, "red")
s.run(5500)
check("held: a press is sent, with the class, and changes nothing",
      s.sent("light_btn") == [{"type": "light_btn", "b": "red", "cls": "7a3f"}] and lit() == "a:010 b:001", str(s.sent("light_btn")))
s.tell(6000, {"type": "find_device", "mac": ME})
s.run(12000)
check("Find Me, then the held colors come back", lit() == "a:010 b:001", lit())
s.tell(12500, {"type": "stop"})
s.run(13000)
check("stop ends it: back to red", lit() == "a:100 b:100")
s.tell(14000, light(["OFF", "YELLOW", "OFF"], s="b"))
s.run(14400)
check("only side b: side a keeps the traffic light", lit() == "a:100 b:010")
s.run(73900)
a = lit()
s.run(74600)
check("after 60 s: back to the traffic light", a == "a:100 b:010" and lit() == "a:100 b:100", a + " " + lit())

s.tell(75000, light(["PINK", "PINK", "PINK"], to="02:00:00:00:00:CC"))
s.tell(75200, light(["PINK", "PINK", "PINK"], cls="bbbb"))
s.run(75800)
check("for another station or another classroom: ignored", lit() == "a:100 b:100")
s.tell(76000, light(["PINK", "OFF", "OFF"], to=ME.replace(":", "").lower(), cls="7a3f"))
s.run(76400)
check("to this station: obeyed", lights()["a"][0][2] > 0)
s.tell(76500, {"type": "stop"})
s.run(76900)

n = len(Chain.log)
bad = [light(None), light(["RED"]), light("RED"), light(["RED", "RED", "NOPE"]), light(["RED", "RED", [1, 2]]),
       light(["RED", "RED", [1, 2, None]]), light(["RED", "RED", 5]), light(["RED", "RED", "RED"], s="c"),
       light(["RED", "RED", "RED"], s=3), light(["RED", "RED", "RED"], to=5), {"type": "light"},
       light(["RED", "RED", [1, 2, "x"]]), light(["RED", "RED", [1, 2, float("inf")]]), light({"a": 1, "b": 2, "c": 3})]
for i, m in enumerate(bad):
    s.tell(77000 + i * 100, m)
s.run(79500)
check("%d bad messages: nothing changes, nothing breaks" % len(bad), len(Chain.log) == n and lit() == "a:100 b:100")
s.tell(80000, light([[9999, 9999, 9999]] * 3))
s.run(80400)
check("too bright a color is held to the power setting", max(max(v) for v in lights()["a"]) == 24)

s.tell(81000, {"type": "start_game", "name": "blue"})
s.tell(82000, light(["RED", "RED", "RED"]))
s.press(82500, "green")
s.run(83000)
check("in a game: light is ignored and presses are not sent", lights()["a"][0] == (0, 0, 24) and len(s.sent("light_btn")) == 1)
s.tell(84000, {"type": "stop"})
s.run(84500)
check("after the game: the traffic light, not the held colors", lit() == "a:100 b:100")

for i, b in enumerate(("green", "yellow", "red")):
    s.press(85000 + i * 700, b)
s.run(87500)
check("traffic light mode: every press is sent and turns on its light",
      [m["b"] for m in s.sent("light_btn")] == ["red", "green", "yellow", "red"] and lit() == "a:100 b:100")
check("messages are under 240 bytes", max(len(json.dumps(m)) for m in s.sent("light_btn")) < 240
      and len(json.dumps(light([[255, 255, 255]] * 3, s="both", to=ME, cls="7a3f"))) < 240)

t0 = s.sim.now + 500
for i in range(40):
    s.tell(t0 + i * 50, light(["RED" if i % 2 else "OFF"] * 3))
mark = len(Chain.log)
s.run(t0 + 12000)
check("a sender that flashes 10 times a second is held to 3", 1 < most_flashes(Chain.log[mark:]) <= 3, str(most_flashes(Chain.log[mark:])))

s = Station(radio=False)
s.press(6000, "green")
s.run(7000)
check("no radio: a press still works", lit() == "a:001 b:001")
check.finish("all light and light_btn checks passed (simulated)")
