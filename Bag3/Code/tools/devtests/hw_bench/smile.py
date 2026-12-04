# Lights a dim amber smiley on a Bag3 wand's 5x5 matrix (pin 20) so a person can pick it out.
# Run from RAM: mpremote connect PORT resume run smile.py
from machine import Pin
from neopixel import NeoPixel
np = NeoPixel(Pin(20), 25)
for i in range(25):
    np[i] = (0, 0, 0)
for r, c in ((1, 1), (1, 3), (3, 0), (3, 4), (4, 1), (4, 2), (4, 3)):
    np[r * 5 + c] = (60, 40, 0)
np.write()
print("SMILE")
