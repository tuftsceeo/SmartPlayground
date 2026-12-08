"""
pins_v2.py -- pin assignments for the icon display v2 hardware.

XIAO ESP32-C6 pad -> GPIO. The pads are the D-numbers printed on the board.

    D0 = GPIO0   LED data (into the 74AHCT125)
    D4 = GPIO22  push button to GND (internal pull-up)
    D5 = GPIO23  NFC I2C, one of SDA/SCL
    D6 = GPIO16  NFC I2C, the other

Which of D5/D6 is SDA is not recorded yet: test_nfc.py tries both and prints
the pair that answered. Put that pair in I2C_SDA / I2C_SCL below.

Note this differs from v1 (I2C on D4/D5, no button), so v1's hubtype.py
pins cannot be reused as they are.
"""

LED_PIN = 0
BUTTON_PIN = 22
NFC_PIN_D5 = 23
NFC_PIN_D6 = 16

I2C_SDA = 16     # D6; test_nfc.py 2026-12-02, PN532 answered SDA=D6 SCL=D5
I2C_SCL = 23     # D5
I2C_FREQ = 100_000

NUM_LEDS = 256
