"""
test_button.py -- the push button on D4 (GPIO22), wired to GND.

For 20 s, prints each press and release and lights the panel's first pixel
blue while the button is held. Uses the internal pull-up, so the pin reads
1 when released and 0 when pressed.

    python3 -m mpremote connect <PORT> run test_button.py
"""

import time
import machine
import neopixel

BUTTON_PIN = 22    # XIAO D4
LED_PIN = 0
RUN_MS = 20000
DEBOUNCE_MS = 30
LEVEL = 24

btn = machine.Pin(BUTTON_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
np = neopixel.NeoPixel(machine.Pin(LED_PIN, machine.Pin.OUT), 256)
np.fill((0, 0, 0))
np.write()

print(f"Button reads {btn.value()} at rest (expect 1). Press it a few times ({RUN_MS // 1000} s)...")
state = btn.value()
presses = 0
changed_at = time.ticks_ms()
deadline = time.ticks_add(changed_at, RUN_MS)
try:
    while time.ticks_diff(deadline, time.ticks_ms()) > 0:
        v = btn.value()
        now = time.ticks_ms()
        if v != state and time.ticks_diff(now, changed_at) >= DEBOUNCE_MS:
            state = v
            changed_at = now
            if v == 0:
                presses += 1
                print(f"  pressed ({presses})")
                np[0] = (0, 0, LEVEL)
            else:
                print("  released")
                np[0] = (0, 0, 0)
            np.write()
        time.sleep_ms(1)
finally:
    np.fill((0, 0, 0))
    np.write()
print(f"test_button: done, {presses} presses")
