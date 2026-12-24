"""
stick_beat.py -- Bag3 experiment: super splat companion bench, beeps to press by
================================================================================
Runs from memory on the M5 StickS3, sent by press_test.py, which puts BEAT_MS, PRESSES,
VOLUME and CLICK in front. Prints BEAT <n> at each press. Four short clicks to count in, then for each press: one long high
beep (left) or two short low beeps (right), and a soft click halfway, to let go. Then three long tones: stop.
"""
import time

import M5

M5.begin()
M5.Speaker.begin()
M5.Speaker.setVolume(VOLUME)
start = time.ticks_add(time.ticks_ms(), 500)
COUNT_MS = min(BEAT_MS, 1500)
SLOW = 3 if BEAT_MS >= 2000 else 1          # longer beeps at a slow pace


def at(ms, freq, long):
    while time.ticks_diff(time.ticks_add(start, ms), time.ticks_ms()) > 0:
        time.sleep_ms(1)
    M5.Speaker.tone(freq, long)


for i in range(4):
    at(i * COUNT_MS, 1500, 30)
for i in range(PRESSES):
    t = 4 * COUNT_MS + i * BEAT_MS
    if i % 2:
        at(t, 600, 70 * SLOW)
    else:
        at(t, 1400, 220 * SLOW)
    print("BEAT %d" % i)
    if i % 2:
        at(t + 140 * SLOW, 600, 70 * SLOW)
    if CLICK:
        at(t + BEAT_MS // 2, 2500, 12 * SLOW)
for i in range(3):
    at(4 * COUNT_MS + PRESSES * BEAT_MS + i * 1000, 400, 700)
time.sleep_ms(900)
M5.Speaker.end()
print("BEAT DONE")
