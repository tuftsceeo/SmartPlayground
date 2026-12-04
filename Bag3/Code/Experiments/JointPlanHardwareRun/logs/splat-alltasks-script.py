# allTasksOff test: green unmute (cat vol 40, setVolume 255) + scale; allTasksOff; purple scale. Companion's own SplatHub/SplatLink (from /lib), pinned to the blue Splat; no polling
import time
try:
    splat.hub.close_all()
except Exception as e:
    print("close_all:", e)
time.sleep(1)
from splat_hub import SplatHub
import ble_splat
print("pace", ble_splat._WRITE_PACE_MS)
hub = SplatHub(count=1, macs=["AB:42:00:00:7C:34"])
L = hub.links[0]
t0 = time.ticks_ms()
while not L.ready and time.ticks_diff(time.ticks_ms(), t0) < 40000:
    L.service(time.ticks_ms()); time.sleep_ms(1)
print("ready", L.ready, "direct", L.direct, "connects", L.connects, time.ticks_ms())
def svc(ms_):
    e = time.ticks_add(time.ticks_ms(), ms_)
    while time.ticks_diff(e, time.ticks_ms()) > 0:
        L.service(time.ticks_ms()); time.sleep_ms(1)
if L.ready:
    print(time.ticks_ms(), "setLEDsON green", L.setLEDsON((0, 255, 0))); svc(200)
    print(time.ticks_ms(), "playSound 19 vol 40", L.playSound(19, 40)); svc(2000)
    print(time.ticks_ms(), "setVolume 255", L.setVolume(255))
    svc(1000)
    def scale():
        for name, n, o in (("C", 1, 4), ("D", 3, 4), ("E", 6, 4), ("F", 7, 4), ("G", 10, 4), ("A", 13, 4), ("B", 15, 4), ("C5", 1, 5)):
            print(time.ticks_ms(), "noteOn", name, n, o, L.noteOn(n, 255, o, 16)); svc(400)
            print(time.ticks_ms(), "noteOff", name, L.noteOff(n, 255, o, 16)); svc(150)
    scale(); svc(1000)
    print(time.ticks_ms(), "allTasksOff", L.allTasksOff()); svc(500)
    print(time.ticks_ms(), "setLEDsON purple", L.setLEDsON((160, 0, 255))); svc(1000)
    scale()
    svc(300)
print("events", L.take_events())
hub.close_all()
