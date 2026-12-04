"""
test_one_led.py -- first light for the icon display v2 hardware.

Lights the FIRST pixel in the chain (strip index 0), then the LAST
(index 255), one colour at a time, dim. Nothing else on the board is used:
no radio, no NFC, no button.

  index 0 lights   -> XIAO D0 -> 74AHCT125 -> 330 ohm -> DIN path works.
  index 255 lights -> data passes through the whole panel.

Run it from the computer without copying it to the board:

    python3 -m mpremote connect <PORT> run test_one_led.py

Read the printed step and compare it with what the panel shows.
"""

import time
import machine
import neopixel

DATA_PIN = 0       # XIAO D0, into 74AHCT125 pin 2 (1A)
N = 256            # 16x16 panel
LEVEL = 24         # out of 255: ~9% per channel, about 15 mA a pixel at most
HOLD_MS = 1500

COLOURS = (
    ("red", (LEVEL, 0, 0)),
    ("green", (0, LEVEL, 0)),
    ("blue", (0, 0, LEVEL)),
    ("white", (LEVEL, LEVEL, LEVEL)),
)

np = neopixel.NeoPixel(machine.Pin(DATA_PIN, machine.Pin.OUT), N)


def clear():
    np.fill((0, 0, 0))
    np.write()


def show(index, name, rgb):
    clear()
    np[index] = rgb
    np.write()
    print(f"  index {index}: {name}")
    time.sleep_ms(HOLD_MS)


print("test_one_led: start (everything off for 1 s)")
clear()
time.sleep_ms(1000)

try:
    for index in (0, N - 1):
        print(f"Pixel {index} ({'first' if index == 0 else 'last'} in the chain)")
        for name, rgb in COLOURS:
            show(index, name, rgb)
    print("Both ends white together")
    clear()
    np[0] = (LEVEL, LEVEL, LEVEL)
    np[N - 1] = (LEVEL, LEVEL, LEVEL)
    np.write()
    time.sleep_ms(HOLD_MS * 2)
finally:
    clear()
    print("test_one_led: done, panel off")
