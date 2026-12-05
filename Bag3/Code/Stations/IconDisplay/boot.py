"""
boot.py -- runs before main.py.

Lights one dim pixel for power-on feedback, then does almost nothing else.
Only chain pixel 0 (the top-right corner) is driven: a 1-pixel NeoPixel is a
3-byte buffer. Never build the 256-pixel panel here -- its NeoPixel buffer,
offset table, LUT and frame buffer taken from the IDF heap before main.py has
claimed the radio is exactly the allocation order that caused "WiFi Out of
Memory" on the wand. The panel is built in main.py, after enow.init(), and
redraws over this pixel.

/lib is already on sys.path on this port.
"""

# Power-on pixel (AGENTS.md radio-first exception, as on the wand); add
# nothing else ahead of the radio.
from neopixel import NeoPixel
from machine import Pin
np = NeoPixel(Pin(0), 1)
np[0] = (5, 5, 5)
np.write()
del np, NeoPixel, Pin

try:
    import memprobe
    memprobe.probe("boot")
except Exception as e:
    print("  [BENCH] memprobe unavailable at boot:", e)
