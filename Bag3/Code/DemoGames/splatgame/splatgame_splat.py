"""
Splat Colors — Splat Companion file: show the wand's color; a press plays a short note
"""
import time

SPLATS_LOCAL = 1
LOOP_MS = 20
NOTE_MS = 400        # every note is stopped after this long (under 1 s)
TURN = {"red": "turnred", "green": "turngreen", "blue": "turnblue"}
NOTE = {"red": "note_c", "green": "note_e", "blue": "note_g"}


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    color = "green"
    pad.color(TURN[color])
    note_at = None       # when the playing note started, or None
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "splatgame" and data.get("from") == "wand"):
            e = data.get("e")
            if e == "color" and data.get("c") in TURN and data.get("c") != color:
                color = data.get("c")
                if note_at is None:
                    pad.color(TURN[color])
            elif e == "win":
                pad.off()
                pad.color("turnwhite")
                pad.note("note_c_high")
                note_at = time.ticks_ms()

        ev = splats.poll()
        if ev and ev[0] == "press" and note_at is None:
            pad.off()
            pad.color("turnwhite")
            pad.note(NOTE[color])
            note_at = time.ticks_ms()
            enow.broadcast({"type": "splatgame", "from": "splat", "e": "press"})

        if note_at is not None and time.ticks_diff(time.ticks_ms(), note_at) >= NOTE_MS:
            pad.off()                 # stops the note
            pad.color(TURN[color])
            note_at = None

        time.sleep_ms(LOOP_MS)
