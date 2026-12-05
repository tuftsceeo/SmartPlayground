"""
Splat Piano - Splat Companion built-in game (one Splat). Each Splat gets
its own note and plays it held while pressed (note(name, hold=True); off()
on release, or after HOLD_MS held). From tests/games/splat_piano.py
(companion usbmodem1101, 2026-12-03).

Notes are handed out as in ChatBroadcast/knowledge/game_patterns.md ("One
note per Splat"): every companion says "here" about once a second; the one
with the lowest src heard in the last 2 s deals NOTES in order, one per
src, lowest first, and repeats the list about once a second. The others
play the note it gives them.
"""
import time
try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated

SPLATS_LOCAL = 1
LOOP_MS = 20
HOLD_MS = 3000       # longest a held note plays; restarts on each press
SAY_MS = 1000        # "here" and the note list, about once a second
GONE_MS = 2000       # a src not heard for this long is dropped
NOTES = ("note_c", "note_d", "note_e", "note_f",
         "note_g", "note_a", "note_b", "note_c_high")
# The wand Melody game's note colours (Wand Module/melody.py NOTE_COLOR).
COLORS = ("turnred", "turnorange", "turnyellow", "turngreen",
          "turnblue", "turnpurple", "turnpink", "turnwhite")


def _stop(pad):
    """Stop the note and LEDs, then send the noteOff a second time so a
    lost write cannot leave the note sounding."""
    n = pad._active_note
    pad.off()
    if n is not None and pad.connected:
        import splat_api
        time.sleep_ms(30)
        pad.link.noteOff(n[0], splat_api.NOTE_VELOCITY, n[1], splat_api.NOTE_INSTRUMENT)


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    import splat_api
    splat_api.SOUND_VOLUME = 255     # full volume, whatever /splat_volume.txt says
    pad._vol_sent = False            # resent on the next poll and every reconnect
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1
    seen = {}            # src -> when last heard
    lead_src, lead_at = me, 0    # lowest src handing out notes, when heard
    mine = -1            # my note number, -1 = none yet
    said_at = None
    down_at = None       # when the Splat was pressed, None = not pressed
    shown = -1           # note whose hint is lit (inner ring), -1 = none
    while True:
        now = time.ticks_ms()
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        if (msg_type == "raw" and isinstance(data, dict)
                and data.get("type") == "splat_piano"):
            src = data.get("src")
            if isinstance(src, int) and src != me:
                seen[src] = now
                notes = data.get("notes")
                print("  PIANO rx src=%d deal=%s mine_in_it=%s me=%d lead=%d mine=%d" % (src, isinstance(notes, dict), (notes or {}).get(str(me)) if isinstance(notes, dict) else None, me, lead_src, mine))  # EXPERIMENT
                if isinstance(notes, dict) and src < me and (
                        src <= lead_src or time.ticks_diff(now, lead_at) > GONE_MS):
                    lead_src, lead_at = src, now
                    n = notes.get(str(me))
                    if n in NOTES:
                        mine = NOTES.index(n)

        for s in list(seen):
            if time.ticks_diff(now, seen[s]) > GONE_MS:
                del seen[s]
        if lead_src != me and time.ticks_diff(now, lead_at) > GONE_MS:
            lead_src = me                    # the dealer went quiet: deal again

        if said_at is None or time.ticks_diff(now, said_at) >= SAY_MS:
            said_at = now
            msg = {"type": "splat_piano", "from": "splat", "src": me}
            if all(s > me for s in seen):    # lowest src: hand out the notes
                srcs = sorted(list(seen) + [me])
                msg["notes"] = {str(s): NOTES[i % len(NOTES)] for i, s in enumerate(srcs)}
                mine = srcs.index(me) % len(NOTES)   # own broadcast is not heard
                lead_src = me
            print("  PIANO tx me=%d dealer=%s seen=%s mine=%d" % (me, "notes" in msg, sorted(seen), mine))  # EXPERIMENT
            enow.broadcast(msg)

        if not pad.connected:
            shown = -1                       # relight the hint on reconnect
        elif mine >= 0 and down_at is None and shown != mine:
            pad.color("turnoff")             # outer points off
            pad.color(COLORS[mine], "inner")   # inner ring: the note's colour
            shown = mine

        ev = splats.poll()
        if ev and ev[0] == "press":
            if mine >= 0:
                pad.off()                    # reset so the note plays again
                time.sleep_ms(150)           # longer gap after the reset
                pad.note(NOTES[mine], hold=True)   # held until release (off())
                time.sleep_ms(30)
                pad.color(COLORS[mine])
                down_at = time.ticks_ms()
                shown = -1
        elif ev and ev[0] == "release":
            _stop(pad)
            down_at = None
            shown = -1                       # back to the hint

        if down_at is not None and time.ticks_diff(time.ticks_ms(), down_at) > HOLD_MS:
            _stop(pad)
            down_at = None
            shown = -1

        time.sleep_ms(LOOP_MS)
