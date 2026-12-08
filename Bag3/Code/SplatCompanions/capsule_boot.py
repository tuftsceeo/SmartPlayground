# Capsule companion only: copy to the Capsule as /boot.py (README "Capsule
# companion"). Never deployed to a XIAO companion.
# M5Capsule power hold: on battery the board stays on only while HOLD (G46)
# is driven high, so this runs before main.py's radio prewarm. It is the one
# allocation allowed ahead of the radio (AGENTS.md). Pin from M5Stack docs,
# to confirm on the device.
from machine import Pin
Pin(46, Pin.OUT, value=1)
