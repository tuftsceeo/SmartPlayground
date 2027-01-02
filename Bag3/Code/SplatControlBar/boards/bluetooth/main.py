# Splat control bar, Bluetooth board: this file goes to /main.py there. NOT VERIFIED ON HARDWARE.
# The radio takes its memory before anything else is loaded (AGENTS.md).
import ubluetooth
ubluetooth.BLE().active(True)
from machine import Pin
Pin(3, Pin.OUT).value(0)           # XIAO C6: RF switch on
import time
time.sleep_ms(100)
Pin(14, Pin.OUT).value(0)          # onboard antenna

import bar_bluetooth
bar_bluetooth.start()
