# H3 sender, run from RAM: mpremote connect PORT resume run h3_ping.py
# Pings each peer 5 times a second with b'HWB' + kind + seq + send time, and times the echo.
# Lost = no echo within 1 s. Late = echo after 100 ms. Prints a summary per peer every minute.
import time, network, espnow, struct, gc
RUN_S = 4500          # host overwrites this line per run
PEERS = []            # host overwrites this line per run: list of 6-byte MACs
PERIOD_MS = 200
LATE_MS = 100
LOST_MS = 1000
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
for p in PEERS:
    try:
        e.add_peer(p)
    except Exception:
        pass
print("H3PING start ch", sta.config('channel'), "pm", sta.config('pm'), "peers", len(PEERS))
st = {}
for p in PEERS:
    st[p] = {'sent': 0, 'noack': 0, 'echo': 0, 'late': 0, 'lost': 0, 'max': 0, 'sum': 0, 'pend': {}}
seq = 0
t0 = time.ticks_ms()
last_sum = t0
next_send = t0
def name(m):
    return ':'.join('%02X' % b for b in m[3:])
while time.ticks_diff(time.ticks_ms(), t0) < RUN_S * 1000:
    now = time.ticks_ms()
    if time.ticks_diff(now, next_send) >= 0:
        next_send = time.ticks_add(next_send, PERIOD_MS)
        seq += 1
        for p in PEERS:
            s = st[p]
            s['sent'] += 1
            s['pend'][seq] = now
            try:
                if not e.send(p, b'HWB\x00' + struct.pack('<I', seq), True):
                    s['noack'] += 1
            except Exception:
                s['noack'] += 1
    mac, msg = e.recv(5)
    if msg and msg[:4] == b'HWB\x01' and mac in st:
        s = st[mac]
        q = struct.unpack('<I', msg[4:8])[0]
        t = s['pend'].pop(q, None)
        if t is not None:
            rtt = time.ticks_diff(time.ticks_ms(), t)
            s['echo'] += 1
            s['sum'] += rtt
            if rtt > s['max']:
                s['max'] = rtt
            if rtt > LATE_MS:
                s['late'] += 1
    now = time.ticks_ms()
    for p in PEERS:
        pend = st[p]['pend']
        for q in [q for q in pend if time.ticks_diff(now, pend[q]) > LOST_MS]:
            del pend[q]
            st[p]['lost'] += 1
    if time.ticks_diff(now, last_sum) >= 60000:
        last_sum = now
        gc.collect()
        for p in PEERS:
            s = st[p]
            avg = s['sum'] // s['echo'] if s['echo'] else -1
            print("H3PING t=%d peer=%s sent=%d noack=%d echo=%d lost=%d late=%d avg=%d max=%d" % (
                time.ticks_diff(now, t0) // 1000, name(p), s['sent'], s['noack'], s['echo'],
                s['lost'], s['late'], avg, s['max']))
    time.sleep_ms(1)
for p in PEERS:
    s = st[p]
    avg = s['sum'] // s['echo'] if s['echo'] else -1
    print("H3PING final peer=%s sent=%d noack=%d echo=%d lost=%d late=%d avg=%d max=%d" % (
        name(p), s['sent'], s['noack'], s['echo'], s['lost'] + len(s['pend']), s['late'], avg, s['max']))
print("H3PING done")
