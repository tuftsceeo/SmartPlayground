# Utility Tags -> Label Splat: hear the one Splat next to the Box over BLE.
# Imported lazily by bbox_server when the entry is opened, after the radio
# is up (memory rule). PEER: SplatTagWriter/main.py (the wand version).
# Never connects or pairs; reads advertisements only.
# The caller turns ESP-NOW off first; BLE is on only inside listen().
import time

LISTEN_MS = 1500
SCAN_INTERVAL_US = 100000
SCAN_WINDOW_US = 30000      # 30 % duty
MIN_RSSI = -65              # a Splat must be at least this strong (dBm)
MARGIN_DB = 10              # ... and this far ahead of the next Splat

_seen = {}
_done = [False]


def _irq(event, data):
    if event == 5:
        if b"Splat" in bytes(data[4]):
            mac = ":".join(["%02X" % b for b in bytes(data[1])])
            r = data[3]
            if mac not in _seen or r > _seen[mac]:
                _seen[mac] = r
    elif event == 6:
        _done[0] = True


def listen():
    """One BLE listen. Returns (mac, status, ranked): status is 'ok' (mac
    set), 'none' (no Splat heard), 'weak' or 'many'. BLE is off on return."""
    try:
        import bluetooth
    except ImportError:
        import ubluetooth as bluetooth
    ble = bluetooth.BLE()
    _seen.clear()
    _done[0] = False
    ble.active(True)
    try:
        ble.irq(_irq)
        ble.gap_scan(LISTEN_MS, SCAN_INTERVAL_US, SCAN_WINDOW_US, True)
        t = time.ticks_ms()
        while not _done[0] and time.ticks_diff(time.ticks_ms(), t) < LISTEN_MS + 500:
            time.sleep_ms(20)
    finally:
        try:
            ble.gap_scan(None)
            ble.irq(None)
        except Exception:
            pass
        ble.active(False)
    ranked = sorted([(r, m) for m, r in _seen.items()], reverse=True)
    if not ranked:
        return None, "none", ranked
    if ranked[0][0] < MIN_RSSI:
        return None, "weak", ranked
    if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < MARGIN_DB:
        return None, "many", ranked
    return ranked[0][1], "ok", ranked


def tag_text(mac):
    """Card text the wand's parse_splat_card() reads."""
    return "splat-" + mac.replace(":", "")
