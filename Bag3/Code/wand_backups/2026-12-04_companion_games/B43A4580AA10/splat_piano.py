"""
Splat Piano — Splat Companion file: one colour and one piano note per Splat
"""
import time
import network

SPLATS_LOCAL = 1
LOOP_MS = 20
FLASH_MS = 500

# (Splat colour, Splat note, wand beep in Hz)
KEYS = (
    ("turnred", "note_c", 523),
    ("turnorange", "note_d", 587),
    ("turnyellow", "note_e", 659),
    ("turngreen", "note_f", 698),
    ("turncyan", "note_g", 784),
    ("turnblue", "note_a", 880),
    ("turnpurple", "note_b", 988),
)


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    # This companion's own key, taken from its radio address
    mac = network.WLAN(network.STA_IF).config("mac")
    color, note, freq = KEYS[mac[-1] % len(KEYS)]
    pad.waiting(color)
    flash_end = None
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return

        ev = splats.poll()
        if ev and ev[0] == "press":
            pad.color(color)
            pad.note(note)
            flash_end = time.ticks_add(time.ticks_ms(), FLASH_MS)
            enow.broadcast({"type": "splat_piano", "from": "splat",
                            "c": color, "f": freq})
        if flash_end is not None and time.ticks_diff(time.ticks_ms(), flash_end) >= 0:
            flash_end = None
            pad.waiting(color)

        time.sleep_ms(LOOP_MS)