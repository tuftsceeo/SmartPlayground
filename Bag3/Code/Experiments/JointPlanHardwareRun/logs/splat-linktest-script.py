# Companion's own MiniSplat/SplatHub/SplatLink on the current (fresh) BLE stack
import time
try:
    s3.disconnect()
except Exception as e:
    print("s3.disconnect:", e)
time.sleep(1)
from mini_splat import MiniSplat
import ble_splat
print("pace", ble_splat._WRITE_PACE_MS)
ms = MiniSplat()
L = ms.hub.links[0]
t0 = time.ticks_ms()
while not L.ready and time.ticks_diff(time.ticks_ms(), t0) < 40000:
    L.service(time.ticks_ms()); time.sleep_ms(1)
print("ready", L.ready, "direct", L.direct, "connects", L.connects, time.ticks_ms())
def svc(ms_):
    e = time.ticks_add(time.ticks_ms(), ms_)
    while time.ticks_diff(e, time.ticks_ms()) > 0:
        L.service(time.ticks_ms()); time.sleep_ms(1)
if L.ready:
    print(time.ticks_ms(), "setLEDsON red", L.setLEDsON((255, 0, 0)))
    print("waiting 25 s for pairing"); svc(25000)
    print(time.ticks_ms(), "noteOn(1,255,4,16)", L.noteOn(1, 255, 4, 16)); svc(500)
    print(time.ticks_ms(), "noteOff(1,255,4,16)", L.noteOff(1, 255, 4, 16)); svc(300)
    print(time.ticks_ms(), "setLEDsON green", L.setLEDsON((0, 255, 0))); svc(300)
