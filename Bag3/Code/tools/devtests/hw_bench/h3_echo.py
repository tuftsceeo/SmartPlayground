# H3 responder, run from RAM: mpremote connect PORT resume run h3_echo.py
# Echoes every b'HWB' ping straight back to its sender. Silent: no LEDs, no buzzer.
# Packets are unicast and start with b'HWB', which no device firmware parses.
import time, network, espnow, gc
RUN_S = 4800          # host overwrites this line per run
import sys
from machine import Pin
if 'c6' in sys.platform.lower() or 'C6' in sys.implementation._machine:
    # Same antenna choice as the wand firmware (lib/espnow_manager.py, EXTERNAL_ANTENNA = True):
    # GPIO3 = 0 enables the RF switch, GPIO14 = 1 selects the u.FL antenna. Wands only.
    print("ANT before", Pin(3).value(), Pin(14).value())
    Pin(3, Pin.OUT).value(0)
    Pin(14, Pin.OUT).value(1)
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.disconnect()
try:
    sta.config(pm=sta.PM_NONE)   # modem sleep drops ESP-NOW frames
except Exception as ex:
    print('pm config failed', ex)
e = espnow.ESPNow()
print("ESPNOW was active", e.active())
e.active(False)
e.config(rxbuf=4096)
e.active(True)
print("H3ECHO start ch", sta.config('channel'), "pm", sta.config('pm'))
peers = set()
n = 0
t0 = time.ticks_ms()
last = t0
while time.ticks_diff(time.ticks_ms(), t0) < RUN_S * 1000:
    mac, msg = e.recv(20)
    if msg and msg[:3] == b'HWB' and msg[3] == 0:
        if mac not in peers:
            try:
                e.add_peer(mac)
            except Exception:
                pass
            peers.add(mac)
        try:
            e.send(mac, b'HWB\x01' + msg[4:], False)
        except Exception as ex:
            print("H3ECHO send err", ex)
        n += 1
    now = time.ticks_ms()
    if time.ticks_diff(now, last) >= 60000:
        last = now
        gc.collect()
        print("H3ECHO t=%d echoed=%d free=%d" % (time.ticks_diff(now, t0) // 1000, n, gc.mem_free()))
    time.sleep_ms(1)
print("H3ECHO done echoed=%d" % n)
