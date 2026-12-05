# Same note C x4 per round; each round adds one command the game sends. LED colour marks the round.
import time
try:
    splat.hub.close_all()
except Exception as e:
    print("close_all:", e)
time.sleep(1)
from splat_hub import SplatHub
hub = SplatHub(count=1, macs=["AB:42:00:00:7C:34"])
L = hub.links[0]
t0 = time.ticks_ms()
while not L.ready and time.ticks_diff(time.ticks_ms(), t0) < 40000:
    L.service(time.ticks_ms()); time.sleep_ms(1)
print("ready", L.ready, time.ticks_ms())
poll = False
last_sw = last_ka = time.ticks_ms()
def svc(ms_):
    global last_sw, last_ka
    e = time.ticks_add(time.ticks_ms(), ms_)
    while time.ticks_diff(e, time.ticks_ms()) > 0:
        now = time.ticks_ms(); L.service(now)
        if poll and time.ticks_diff(now, last_sw) >= 150:
            last_sw = now; L.readSwitches()
        if poll and time.ticks_diff(now, last_ka) >= 2500:
            last_ka = now; L.keepAlive()
        time.sleep_ms(1)
ROUNDS = (("red", (255,0,0), ()), ("yellow", (255,180,0), ("soundOff",)),
          ("green", (0,255,0), ("soundOff","allTasksOff")),
          ("blue", (0,0,255), ("soundOff","allTasksOff","allLEDsOff")),
          ("purple", (160,0,255), ("soundOff","allTasksOff","allLEDsOff","poll")))
if L.ready:
    for name, rgb, extra in ROUNDS:
        poll = "poll" in extra
        print(time.ticks_ms(), "ROUND", name, extra)
        L.setLEDsON(rgb); svc(800)
        for i in range(4):
            print(time.ticks_ms(), name, "noteOn", i, L.noteOn(1, 255, 4, 16)); svc(400)
            print(time.ticks_ms(), "noteOff", L.noteOff(1, 255, 4, 16)); svc(50)
            for c in extra:
                if c != "poll":
                    print(time.ticks_ms(), c, getattr(L, c)()); svc(50)
            if "allLEDsOff" in extra:
                L.setLEDsON(rgb)
            svc(500)
        svc(1500)
print("done")
hub.close_all()
