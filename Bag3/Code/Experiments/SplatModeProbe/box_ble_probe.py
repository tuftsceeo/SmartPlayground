# REPL probe (run with mpremote exec/run, not copied to the device):
# can the Broadcast Box drop ESP-NOW/WiFi, start BLE, hear Splats, stop BLE
# and bring ESP-NOW back? Prints memory at each step.
import gc, time, esp32, network

def mem(tag):
    gc.collect()
    try:
        big = esp32.idf_heap_info(esp32.HEAP_DATA)
        lb = max(h[2] for h in big)
    except Exception:
        lb = -1
    print("MEM", tag, "free", gc.mem_free(), "idf_largest", lb)

mem("start")
# Bring the radio up first, as the running server would have it.
network.WLAN(network.STA_IF).active(True)
import espnow as _en
_en.ESPNow().active(True)
mem("espnow on")
try:
    import espnow
    e = espnow.ESPNow()
    print("espnow active", e.active())
    e.active(False)
except Exception as ex:
    print("espnow off err", ex)
w = network.WLAN(network.STA_IF)
print("wlan active", w.active())
w.active(False)
mem("radio off")

try:
    import bluetooth
except ImportError:
    import ubluetooth as bluetooth
ble = bluetooth.BLE()
t = time.ticks_ms()
try:
    ble.active(True)
    print("BLE up ms", time.ticks_diff(time.ticks_ms(), t))
except Exception as ex:
    print("BLE up FAILED", ex)
    raise SystemExit
mem("ble on")

seen = {}
done = [False]
def irq(ev, data):
    if ev == 5:
        if b"Splat" in bytes(data[4]):
            m = ":".join("%02X" % b for b in bytes(data[1]))
            if m not in seen or data[3] > seen[m]:
                seen[m] = data[3]
    elif ev == 6:
        done[0] = True
ble.irq(irq)
ble.gap_scan(3000, 100000, 30000, True)
t = time.ticks_ms()
while not done[0] and time.ticks_diff(time.ticks_ms(), t) < 4000:
    time.sleep_ms(50)
ble.gap_scan(None)
ble.irq(None)
print("SPLATS", sorted([(r, m) for m, r in seen.items()], reverse=True))
ble.active(False)
mem("ble off")

w.active(True)
try:
    e = espnow.ESPNow()
    e.active(True)
    print("espnow back", e.active())
except Exception as ex:
    print("espnow back FAILED", ex)
mem("radio back")
