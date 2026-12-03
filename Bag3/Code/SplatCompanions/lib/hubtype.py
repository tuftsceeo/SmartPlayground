"""
hubtype.py -- Mini Splat Companion pin map (not a copy of the Wand's)
=====================================================================
Same module API as Wand Module/lib/hubtype.py (HUB_TYPE, HUB_CONFIG) so the
copied libs (leds.py, espnow_manager.py ...) import it unchanged, but only
one type exists here: splat_mini, one XIAO ESP32-C6 with 3 NeoPixels on
GPIO20 and a MAX17048 fuel gauge on I2C 22/23 (as on the Bag2 board).
The battery wiring is the Bag2 board's; it was not confirmed against this
build (README "Assumed, not confirmed").

splat_capsule: an M5Stack Capsule (StampS3A, ESP32-S3) as a backup companion,
one RGB LED that shows the ID code colours in turn (main.py _status_pixels).
Pins are from M5Stack docs / M5Unified and the repo's Capsule note, NOT
checked on a device (README "Capsule companion", to confirm). No fuel gauge:
has_battery False, so batt is None. The power-hold pin (G46) is set by the
Capsule's own boot.py (capsule_boot.py), not here.
"""

_CONFIGS = {
    "splat_mini": {
        "num_leds":       3,
        "led_pin":        20,
        "has_nfc":        False,
        "has_accel":      False,
        "has_battery":    True,
        "has_buzzer":     False,
        "has_motor":      False,
        "has_button":     False,
        "has_ble":        True,
        "uses_ble":       True,
        "i2c_sda":        22,
        "i2c_scl":        23,
        "i2c_freq":       400_000,
    },
    "splat_capsule": {
        "num_leds":       1,
        "led_pin":        21,      # StampS3A RGB LED (to confirm)
        "has_nfc":        False,
        "has_accel":      False,   # BMI270 fitted, unused
        "has_battery":    False,   # no fuel gauge; battery ADC (G6?) not read
        "has_buzzer":     False,   # buzzer G2, unused
        "has_motor":      False,
        "has_button":     False,   # button G42, unused
        "has_ble":        True,
        "uses_ble":       True,
        "i2c_sda":        8,       # internal I2C (BMI270, BM8563) (to confirm)
        "i2c_scl":        10,
        "i2c_freq":       400_000,
    },
}

_DEFAULT_TYPE = "splat_mini"


def _read_hubtype():
    try:
        with open("hubtype.txt", "r") as f:
            raw = f.read().strip().lower()
        if raw in _CONFIGS:
            return raw
    except OSError:
        pass
    return _DEFAULT_TYPE


HUB_TYPE = _read_hubtype()
HUB_CONFIG = _CONFIGS[HUB_TYPE]
