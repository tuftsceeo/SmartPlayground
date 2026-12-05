"""
Splat Piano DEBUG copy of v2 (prints what it hears): each Splat has its own note and colour, handed out by one leader Splat
"""
import time
import machine

SPLATS_LOCAL = 1
LOOP_MS = 20
FLASH_MS = 500
NOTES = ("note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b", "note_c_high")
COLORS = ("turnred", "turnblue", "turnyellow", "turnpurple", "turngreen", "turnorange", "turnpink", "turncyan")


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    me = int.from_bytes(machine.unique_id()[-3:], "big") + 1
    order = [me]          # Splat IDs in note order; position = note
    seen = {}             # ID -> last time heard
    lead_src = me
    lead_at = 0
    last_here = 0
    last_map = 0
    flash_end = None
    shown = -1
    last_dbg = 0
    print("DBG me=%d" % me)

    def idx():
        if me in order:
            return order.index(me) % 8
        return 0

    try:
        while True:
            now = time.ticks_ms()
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if msg_type is not None and msg_type != "raw":
                print("DBG rx type=%s" % msg_type)
            if msg_type == "raw":
                print("DBG rx raw %s" % (data,))
            if msg_type == "raw" and isinstance(data, dict) and data.get("type") == "splat_piano":
                s = data.get("src", 0)
                e = data.get("e")
                if s and s != me:
                    if e == "here":
                        seen[s] = now
                    elif e == "map" and s < me:
                        stale = time.ticks_diff(now, lead_at) >= 2000
                        if s <= lead_src or stale:
                            lead_src = s
                            lead_at = now
                            seen[s] = now
                            ids = data.get("ids")
                            if isinstance(ids, list):
                                order = list(ids)

            for s in list(seen):
                if time.ticks_diff(now, seen[s]) > 3000:
                    del seen[s]
            following = False
            for s in seen:
                if s < me:
                    following = True

            if not following:
                # I am the leader: add new Splats at the end, keep old notes
                if me not in order:
                    order.append(me)
                for s in seen:
                    if s not in order and len(order) < 8:
                        order.append(s)
                if time.ticks_diff(now, last_map) >= 1000:
                    last_map = now
                    ok = enow.broadcast({"type": "splat_piano", "e": "map", "src": me, "ids": order})
                    print("DBG tx map ok=%s" % ok)

            if time.ticks_diff(now, last_dbg) >= 1000:
                last_dbg = now
                print("DBG me=%d following=%s lead=%d seen=%s order=%s idx=%d" % (me, following, lead_src, list(seen), order, idx()))
            if time.ticks_diff(now, last_here) >= 1000:
                last_here = now
                enow.broadcast({"type": "splat_piano", "e": "here", "src": me})

            ev = splats.poll()
            if ev and ev[0] == "press":
                i = idx()
                pad.color(COLORS[i])
                pad.note(NOTES[i])
                flash_end = time.ticks_add(now, FLASH_MS)

            if flash_end is not None and time.ticks_diff(now, flash_end) >= 0:
                flash_end = None
                shown = -1
            if flash_end is None:
                i = idx()
                if shown != i:
                    shown = i
                    pad.waiting(COLORS[i])

            time.sleep_ms(LOOP_MS)
    finally:
        pass
