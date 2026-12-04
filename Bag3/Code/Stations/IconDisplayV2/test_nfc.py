"""
test_nfc.py -- find the NFC reader on D5/D6, say which chip it is, read cards.

1. Tries the bus both ways round (SDA on D5, then SDA on D6) and prints
   every address each scan found.
2. Starts whichever reader answered: PN532 (0x24) or WS1850S (0x28).
3. For 30 s, prints the UID of any card held to the reader, and lights the
   panel's first pixel green while a card is there.

Needs lib/ on the board or mounted. From this folder:

    python3 -m mpremote connect <PORT> mount . run test_nfc.py
"""

import sys
import time
import machine
import neopixel

sys.path.append("lib")

import pins_v2
from nfc_detect import detect

RUN_MS = 30000
LEVEL = 24

np = neopixel.NeoPixel(machine.Pin(pins_v2.LED_PIN, machine.Pin.OUT), pins_v2.NUM_LEDS)
np.fill((0, 0, 0))
np.write()

d5 = pins_v2.NFC_PIN_D5
d6 = pins_v2.NFC_PIN_D6
reader = None
for sda, scl, label in ((d5, d6, "SDA=D5 SCL=D6"), (d6, d5, "SDA=D6 SCL=D5")):
    i2c = machine.SoftI2C(sda=machine.Pin(sda), scl=machine.Pin(scl), freq=pins_v2.I2C_FREQ)
    reader, kind, info = detect(i2c)
    if reader is None:
        found = ", ".join("0x%02X" % a for a in info) or "nothing"
        print(f"{label}: no reader (scan found {found})")
        continue
    print(f"{label}: {kind} found, info {info}")
    print(f"  -> set I2C_SDA = {sda}, I2C_SCL = {scl} in lib/pins_v2.py")
    break

if reader is None:
    print("No reader on either orientation. Check 3V3, GND, the I2C mode switches")
    print("(PN532: switch 1 ON, 2 OFF) and that the wires go to D5 and D6.")
else:
    print(f"Hold a card to the reader ({RUN_MS // 1000} s)...")
    last = None
    deadline = time.ticks_add(time.ticks_ms(), RUN_MS)
    try:
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            try:
                tag = reader.read_passive_target(timeout=200)
            except Exception as e:
                print(f"  read error: {e}")
                tag = None
            uid = tag["uid_hex"] if tag else None
            if uid != last:
                if uid:
                    print(f"  card {uid}  SAK 0x{tag['sak']:02X}")
                    np[0] = (0, LEVEL, 0)
                else:
                    print("  card removed")
                    np[0] = (0, 0, 0)
                np.write()
                last = uid
            time.sleep_ms(1)
    finally:
        np.fill((0, 0, 0))
        np.write()
print("test_nfc: done")
