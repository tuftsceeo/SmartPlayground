import time, ubluetooth
try:
    ms.hub.close_all()
except Exception as e:
    print("close_all:", e)
time.sleep(1)
ble = ubluetooth.BLE()
if not ble.active():
    ble.active(True)
seen = {}
def name_of(adv):
    i = 0
    while i + 1 < len(adv):
        n = adv[i]
        if n == 0: break
        if adv[i + 1] in (8, 9):
            try: return bytes(adv[i + 2:i + 1 + n]).decode()
            except Exception: return "?"
        i += 1 + n
    return None
def irq(ev, data):
    if ev == 5:
        t, a, at, rssi, adv = data
        nm = name_of(bytes(adv))
        if nm and "plat" in nm:
            k = ":".join("%02X" % b for b in bytes(a))
            c, best = seen.get(k, (0, -200))
            seen[k] = (c + 1, max(best, rssi))
ble.irq(irq)
ble.gap_scan(15000, 30000, 30000)
time.sleep(16)
for k in seen:
    print("SPLAT", k, "adverts", seen[k][0], "best_rssi", seen[k][1])
print("found", len(seen))
