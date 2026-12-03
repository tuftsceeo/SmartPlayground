"""
test_corners.py -- which strip index lands in which corner.

Lights one pixel in each corner, each a different colour, using v1's mapping
(icon_matrix.py: MIRROR_X = True, FLIP_Y = False, SERPENTINE = True). If the
v2 panel is mounted the same way as v1's, you see, viewed from the front:

    top-left  RED       top-right  GREEN
    bottom-left BLUE    bottom-right WHITE

Anything else tells you which flag to change before porting the v1 code:
red and green swapped -> MIRROR_X; red and blue swapped -> FLIP_Y.
(Serpentine phase shows up in the next test, not this one.)

    python3 -m mpremote connect <PORT> run test_corners.py
"""

import time
import machine
import neopixel

DATA_PIN = 0
W = 16
H = 16
LEVEL = 24
HOLD_MS = 10000

MIRROR_X = True
FLIP_Y = False
SERPENTINE = True


def pixel_index(col, row):
    if MIRROR_X:
        col = W - 1 - col
    if FLIP_Y:
        row = H - 1 - row
    if SERPENTINE and row % 2:
        col = W - 1 - col
    return row * W + col


np = neopixel.NeoPixel(machine.Pin(DATA_PIN, machine.Pin.OUT), W * H)
np.fill((0, 0, 0))

corners = (
    ("top-left", 0, 0, "red", (LEVEL, 0, 0)),
    ("top-right", W - 1, 0, "green", (0, LEVEL, 0)),
    ("bottom-left", 0, H - 1, "blue", (0, 0, LEVEL)),
    ("bottom-right", W - 1, H - 1, "white", (LEVEL, LEVEL, LEVEL)),
)

try:
    for where, col, row, name, rgb in corners:
        i = pixel_index(col, row)
        np[i] = rgb
        print(f"  {where:12s} (col {col:2d}, row {row:2d}) -> index {i:3d}: {name}")
    np.write()
    print(f"Holding {HOLD_MS // 1000} s -- check the corners")
    time.sleep_ms(HOLD_MS)
finally:
    np.fill((0, 0, 0))
    np.write()
    print("test_corners: done, panel off")
