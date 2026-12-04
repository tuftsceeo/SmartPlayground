# H3 responder, run from RAM: mpremote connect PORT resume run h3_echo.py
# Echoes every b'HWB' ping straight back to its sender. Silent: no LEDs, no buzzer.
# Packets are unicast and start with b'HWB', which no device firmware parses.
import time, network, espnow, gc
RUN_S = 4800          # host overwrites this line per run
sta = network.WLAN(network.STA_IF)
sta.active(True)
e = espnow.ESPNow()
e.active(True)
print("H3ECHO start ch", sta.config('channel'))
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
