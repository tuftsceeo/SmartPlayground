"""
Splat Piano — each Splat plays its own note and colour
"""
import time
import machine

SPLATS_LOCAL = 1
LOOP_MS = 20
FLASH_MS = 400
NOTES = ("note_c", "note_d", "note_e", "note_f", "note_g", "note_a")
COLORS = ("turnred", "turnorange", "turnyellow", "turngreen", "turnblue", "turnpurple")


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    me = int.from_bytes(machine.unique_id()[-3:], "big") + 1
    seen = {}
    flash_end = None
    last_hello = time.ticks_ms()
    mine = 0
    pad.waiting(COLORS[0])
    enow.broadcast({"type": "splat_piano", "e": "here", "src": me})
    while True:
        now = time.ticks_ms()
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "splat_piano" and data.get("e") == "here"):
            s = data.get("src", 0)
            if s and s != me:
                seen[s] = now

        if time.ticks_diff(now, last_hello) >= 1000:
            last_hello = now
            enow.broadcast({"type": "splat_piano", "e": "here", "src": me})
            for s in list(seen):
                if time.ticks_diff(now, seen[s]) > 3000:
                    del seen[s]
            rank = 0
            for s in seen:
                if s < me:
                    rank += 1
            new = rank % len(NOTES)
            if new != mine:
                mine = new
                if flash_end is None:
                    pad.waiting(COLORS[mine])

        ev = splats.poll()
        if ev and ev[0] == "press":
            pad.color(COLORS[mine])
            pad.note(NOTES[mine])
            flash_end = time.ticks_add(now, FLASH_MS)

        if flash_end is not None and time.ticks_diff(now, flash_end) >= 0:
            flash_end = None
            pad.waiting(COLORS[mine])

        time.sleep_ms(LOOP_MS)
