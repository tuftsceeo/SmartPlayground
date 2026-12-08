"""
Splat Piano - Splat Companion bench test game (one Splat). Press claims a
note (shared over ESP-NOW with other companions) and holds it until release
(note(name, hold=True); off() on release, or after HOLD_MS held). Saved from
companion usbmodem1101 /games/splat_piano.py, 2026-12-03.
"""
import time

SPLATS_LOCAL = 1
LOOP_MS = 20
HOLD_MS = 2000
NOTES = ("note_c", "note_d", "note_e", "note_f",
         "note_g", "note_a", "note_b", "note_c_high")
COLORS = ("turnred", "turnyellow", "turngreen", "turnblue",
          "turnpurple", "turnwhite", "turnred", "turnyellow")


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    mine = -1            # my note number, -1 = none yet
    taken = set()        # note numbers already claimed by any Splat
    last_id = None       # setup number of the wand's last start
    down_at = None       # when the Splat was pressed, None = not pressed
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "splat_piano"):
            e = data.get("e")
            if e == "new" and data.get("id") != last_id:
                last_id = data.get("id")     # new low-to-high setup
                mine = -1
                taken = set()
                pad.off()
                down_at = None
            elif e == "claim":
                taken.add(data.get("n"))

        ev = splats.poll()
        if ev and ev[0] == "press":
            if mine < 0:
                for i in range(len(NOTES)):
                    if i not in taken:
                        mine = i
                        taken.add(i)
                        enow.broadcast({"type": "splat_piano", "from": "splat",
                                        "e": "claim", "n": i})
                        break
            if mine >= 0:
                pad.off()                    # reset so the note plays again
                time.sleep_ms(150)           # longer gap after the reset
                pad.note(NOTES[mine], hold=True)   # held until release (off())
                time.sleep_ms(30)
                pad.color(COLORS[mine])
                down_at = time.ticks_ms()
        elif ev and ev[0] == "release":
            pad.off()
            down_at = None

        if down_at is not None and time.ticks_diff(time.ticks_ms(), down_at) > HOLD_MS:
            pad.off()
            down_at = None

        time.sleep_ms(LOOP_MS)