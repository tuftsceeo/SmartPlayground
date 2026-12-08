# H1 baseline, run from RAM: mpremote connect PORT resume run h1_baseline.py
# Prints MAC, every file's size and sha256, and the IDF heap after boot (H2 "after").
import os, gc, hashlib, binascii, machine
try:
    import esp32
except ImportError:
    esp32 = None

def hx(b):
    return binascii.hexlify(b).decode()

def walk(d):
    for e in os.ilistdir(d):
        p = (d.rstrip('/') + '/' + e[0])
        if e[1] & 0x4000:
            walk(p)
        else:
            h = hashlib.sha256()
            n = 0
            try:
                with open(p, 'rb') as f:
                    while True:
                        b = f.read(1024)
                        if not b:
                            break
                        n += len(b)
                        h.update(b)
                print(f"H1F {p} {n} {hx(h.digest())}")
            except Exception as ex:
                print(f"H1F {p} ERR {ex}")

try:
    import network
    mac = network.WLAN(network.STA_IF).config('mac')
except Exception as ex:
    print("H1MAC_ERR", ex)
    mac = machine.unique_id()
print("H1MAC", ':'.join('%02X' % b for b in mac))
gc.collect()
print("H2GC free", gc.mem_free())
if esp32:
    for r in esp32.idf_heap_info(esp32.HEAP_DATA):
        print("H2IDF total=%d free=%d largest=%d minfree=%d" % (r[0], r[1], r[2], r[3]))
root = '/flash' if 'flash' in os.listdir('/') else '/'
print("H1ROOT", root)
walk(root)
print("H1DONE")
