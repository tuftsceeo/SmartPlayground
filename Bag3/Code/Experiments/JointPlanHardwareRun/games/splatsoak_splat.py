"""
splatsoak_splat.py -- load test for the Splat companion (hardware run phase 6)
==============================================================================
Not a classroom game. In SplatCompanions/tests/games/ (the Flasher skips tests/),
beside splatsoak.py, the wand file. Runs until ESP-NOW "stop" or "start_game".

Load, like a class: the Splat changes colour every second (6 colours in turn)
and plays an animal sound every 20 s. Each press is answered at once with a
white flash (Splat and pixels) and a note; the colour comes back FLASH_MS later.

Log lines:
  soak press <n> at <ms> replied <ms> (+<d> ms) [ok|FAILED]
    "at" is when splats.poll() returned the press; "replied" is when the
    flash and note writes had returned.
  soak stats t=<s> presses=.. color_sent=.. color_failed=.. sounds=.. relinks=..
    gap_max=<ms this minute>/<ms whole run> mem=.. wand_rx=.. wand_missed=..
    Printed once a minute.

A colour command "failed" when unit.color() returned False: the Splat was not
linked, or the BLE write raised. The writes are BLE write-without-response, so
True means the companion sent it, not that the Splat confirmed it.
Relinks are reconnects of the Splat's link after the game started.
wand_missed counts gaps in the sequence numbers of splatsoak messages, per wand.
"""

import gc
import time

SPLATS_LOCAL = 1
SLUG = "splatsoak"
COLORS = ("turnred", "turngreen", "turnblue", "turnyellow", "turnpurple", "turnwhite")
NOTES = ("note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b", "note_c_high")
SOUNDS = ("cow", "dog", "cat", "duck")
COLOR_MS = 1000
SOUND_MS = 20000
STATS_MS = 60000
FLASH_MS = 300
WHITE = (40, 40, 40)
DIM = (0, 10, 10)


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    unit = splats.unit(0)
    link = unit.link
    connects0 = link.connects
    start = time.ticks_ms()
    st = {"presses": 0, "color_sent": 0, "color_failed": 0, "sounds": 0,
          "wand_rx": 0, "wand_missed": 0}
    last_seq = {}        # wand mac -> last sequence number seen
    gap_min = 0          # longest loop gap this minute
    gap_run = 0          # longest loop gap this run
    ci = 0
    ni = 0
    si = 0
    flash_until = None

    def color(name):
        st["color_sent"] += 1
        if not unit.color(name):
            st["color_failed"] += 1
            return False
        return True

    print("  %s: running" % SLUG)
    color(COLORS[0])
    leds.fill(DIM)
    now = time.ticks_ms()
    next_color = time.ticks_add(now, COLOR_MS)
    next_sound = time.ticks_add(now, SOUND_MS)
    next_stats = time.ticks_add(now, STATS_MS)
    last_loop = now
    try:
        while True:
            now = time.ticks_ms()
            gap = time.ticks_diff(now, last_loop)
            last_loop = now
            if gap > gap_min:
                gap_min = gap
                if gap > gap_run:
                    gap_run = gap

            mt, data, mac = enow.poll()
            if mt in ("stop", "start_game"):
                print("  %s: exit on %s" % (SLUG, mt))
                return
            if mt == "raw" and isinstance(data, dict) and data.get("type") == SLUG:
                seq = data.get("seq")
                if isinstance(seq, int):
                    st["wand_rx"] += 1
                    prev = last_seq.get(mac)
                    if prev is not None and seq > prev + 1:
                        st["wand_missed"] += seq - prev - 1
                    last_seq[mac] = seq   # a lower seq means the wand restarted

            ev = splats.poll()
            if ev is not None and ev[0] == "press":
                t_in = time.ticks_ms()
                st["presses"] += 1
                leds.fill(WHITE)
                ok = color("turnwhite")
                ok = unit.note(NOTES[ni]) and ok
                ni = (ni + 1) % len(NOTES)
                t_out = time.ticks_ms()
                print("  soak press %d at %d replied %d (+%d ms) %s"
                      % (st["presses"], t_in, t_out, time.ticks_diff(t_out, t_in),
                         "ok" if ok else "FAILED"))
                flash_until = time.ticks_add(t_out, FLASH_MS)

            now = time.ticks_ms()
            if flash_until is not None and time.ticks_diff(now, flash_until) >= 0:
                flash_until = None
                leds.fill(DIM)
                color(COLORS[ci])
            if time.ticks_diff(now, next_color) >= 0:
                next_color = time.ticks_add(now, COLOR_MS)
                ci = (ci + 1) % len(COLORS)
                if flash_until is None:
                    color(COLORS[ci])
            if time.ticks_diff(now, next_sound) >= 0:
                next_sound = time.ticks_add(now, SOUND_MS)
                if unit.sound(SOUNDS[si]):
                    st["sounds"] += 1
                else:
                    print("  soak sound %s FAILED" % SOUNDS[si])
                si = (si + 1) % len(SOUNDS)
            if time.ticks_diff(now, next_stats) >= 0:
                next_stats = time.ticks_add(now, STATS_MS)
                print("  soak stats t=%d presses=%d color_sent=%d color_failed=%d "
                      "sounds=%d relinks=%d gap_max=%d/%d mem=%d wand_rx=%d wand_missed=%d"
                      % (time.ticks_diff(now, start) // 1000, st["presses"],
                         st["color_sent"], st["color_failed"], st["sounds"],
                         link.connects - connects0, gap_min, gap_run, gc.mem_free(),
                         st["wand_rx"], st["wand_missed"]))
                gap_min = 0
            time.sleep_ms(1)
    finally:
        leds.off()
