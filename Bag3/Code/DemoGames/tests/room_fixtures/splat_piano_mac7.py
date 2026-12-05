"""
Splat Piano, the 12-04 rerun's way (known bad, for the room test): each Splat
picks its own note from its radio MAC, KEYS[mac[-1] % 7], with no leader.
ESP32 MACs end in a multiple of 4, and 8 Splats share 7 keys, so notes collide.
"""
import time
import network

SPLATS_LOCAL = 1
LOOP_MS = 20
KEYS = ("note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b")
COLORS = ("turnred", "turnblue", "turnyellow", "turnpurple", "turngreen", "turnorange", "turnpink")


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    mac = network.WLAN(network.STA_IF).config("mac")
    i = mac[-1] % 7
    pad.waiting(COLORS[i])
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        ev = splats.poll()
        if ev and ev[0] == "press":
            pad.color(COLORS[i])
            pad.note(KEYS[i])
        time.sleep_ms(LOOP_MS)
