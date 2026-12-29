"""
boot.py -- runs before main.py. Lights one dim light for power-on feedback and
nothing else: nothing may allocate before the radio is up (AGENTS.md).
One light is a 3-byte buffer. main.py builds the real driver after the radio.
"""

from neopixel import NeoPixel
from machine import Pin
np = NeoPixel(Pin(0), 1)
np[0] = (4, 4, 4)
np.write()
del np, NeoPixel, Pin
