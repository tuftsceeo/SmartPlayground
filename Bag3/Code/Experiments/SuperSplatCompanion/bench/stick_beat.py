"""
stick_beat.py -- Bag3 experiment: super splat companion bench, beeps to press by
================================================================================
Runs from memory on the M5 StickS3, sent by press_test.py, which puts BEAT_MS, PRESSES,
VOLUME and CLICK in front. Prints BEAT <n> at each press. Four short clicks to count in, then for each press: a high beep
(left) or a low beep (right), and a soft click halfway, to let go. Then three long tones: stop.
"""
import time

import M5

M5.begin()
M5.Speaker.begin()
M5.Speaker.setVolume(VOLUME)
start = time.ticks_add(time.ticks_ms(), 500)


def at(ms, freq, long):
    while time.ticks_diff(time.ticks_add(start, ms), time.ticks_ms()) > 0:
        time.sleep_ms(1)
    M5.Speaker.tone(freq, long)


for i in range(4):
    at(i * BEAT_MS, 1500, 30)
for i in range(PRESSES):
    t = (4 + i) * BEAT_MS
    at(t, 700 if i % 2 else 1400, 90)
    print("BEAT %d" % i)
    if CLICK:
        at(t + BEAT_MS // 2, 2500, 12)
for i in range(3):
    at((4 + PRESSES) * BEAT_MS + i * 1000, 400, 700)
time.sleep_ms(900)
M5.Speaker.end()
print("BEAT DONE")
