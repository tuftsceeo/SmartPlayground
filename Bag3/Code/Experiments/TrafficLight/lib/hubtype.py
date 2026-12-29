"""
hubtype.py — Device type detection and per-device configuration
================================================================
Reads /hubtype.txt to determine what kind of device this is,
then provides hardware constants and feature flags.

/hubtype.txt contains a single line: wand, splat_companion,
programming_station, score_board, or icon_display.

Usage:
    from hubtype import HUB_TYPE, HUB_CONFIG

Bag3 wand hardware:
    • LED matrix is 5×5 (25 LEDs), row-major (index = row*5 + col).
    • NFC reader is the original PN532 at I2C 0x24 (lib/pn532.py).
    • A discrete power-status LED is wired to GPIO 2 (power_led_pin).
"""

_CONFIGS = {
    "wand": {
        "num_leds":       25,       # 5×5 matrix
        "led_pin":        20,
        "matrix_cols":    5,        # 5 columns laid left→right
        "matrix_rows":    5,        # 5 rows; row-major, index = row*5 + col
        "has_nfc":        True,
        "nfc_addr":       0x24,     # PN532 I2C address
        "has_accel":      True,
        "has_battery":    True,
        "has_buzzer":     True,
        "has_motor":      True,
        "has_button":     True,
        "has_ble":        True,
        "has_power_led":  True,     # Bag3 only: discrete power-status LED
        "power_led_pin":  2,
        "uses_ble":       False,  # not actively connecting to Splats (yet)
        "buzzer_pin":     19,
        "motor_pin":      21,
        "button_pin":     0,
        "accel_int1_pin": 1,
        "i2c_sda":        22,
        "i2c_scl":        23,
        "i2c_freq":       100_000,
    },
    "splat_companion": {
        "num_leds":       3,
        "led_pin":        20,
        "has_nfc":        False,
        "has_accel":      False,
        "has_battery":    True,
        "has_buzzer":     False,
        "has_motor":      False,
        "has_button":     False,
        "has_ble":        True,
        "uses_ble":       True,  # actively connects to Splat
        "i2c_sda":        22,
        "i2c_scl":        23,
        "i2c_freq":       400_000,
    },
    "programming_station": {
        "num_leds":       18,
        "led_pin":        21,
        "has_nfc":        True,
        "has_accel":      False,
        "has_battery":    False,
        "has_buzzer":     False,
        "has_motor":      False,
        "has_button":     True,
        "has_ble":        True,
        "uses_ble":       False,
        "button_pin":     0,
        "mux_rst_pin":    1,
        "pn532_rst_pin":  2,
        "i2c_sda":        22,
        "i2c_scl":        23,
        "i2c_freq":       100_000,
    },
    "score_board": {
        "num_leds":       40,
        "led_pin":        0,
        "has_nfc":        False,
        "has_accel":      False,
        "has_battery":    False,
        "has_buzzer":     False,
        "has_motor":      False,
        "has_button":     False,
        "has_ble":        True,
        "uses_ble":       False,
    },
    # Broadcast icon display: 16x16 WS2812B (256 px) on a XIAO ESP32-C6 plus
    # a Seeed LED driver board. Addressing, orientation and the intensity
    # ceiling live in icon_matrix.py, not here -- this entry only says which
    # pins the device drives and which parts are fitted.
    #
    # UNVERIFIED LED PIN. The driver board has two data outputs (A0 screw
    # terminal -> GPIO0, D5 Grove -> GPIO23) and which one is wired differs
    # per unit; icon_matrix.DATA_PIN is 0 for the bench unit.
    #
    # The card reader IS fitted, but which one and where depends on the build:
    #   v1: WS1850S at 0x28 (as on the Box), SDA 22 / SCL 23 (D4/D5)
    #   v2: PN532 at 0x24 (as on the wands), SDA 16 / SCL 23 (D6/D5); D4 is
    #       v2's button (has_button stays False: nothing reads it yet)
    # main.py tries each pair in i2c_pins and lib/nfc_detect.py starts
    # whichever chip answers, so hubtype.txt stays "icon_display" on both
    # (the Box/Dial serve games by that name).
    "icon_display": {
        "num_leds":       256,      # 16x16
        "led_pin":        0,        # A0 screw terminal; D5 Grove is 23
        "matrix_cols":    16,
        "matrix_rows":    16,
        "has_nfc":        True,
        "has_accel":      False,
        "has_battery":    False,
        "has_buzzer":     False,
        "has_motor":      False,
        "has_button":     False,
        "has_ble":        True,
        "uses_ble":       False,
        "i2c_pins":       ((16, 23), (22, 23)),  # (sda, scl): v2, then v1
        "i2c_freq":       100_000,  # wand-matching bus speed
    },
    # Traffic light station: 6 WS2811 lights, 3 buttons and a PN532 on a XIAO
    # ESP32-C6. Its pins and every other number are in tl_config.py.
    "traffic_light": {
        "num_leds":       6,
        "has_nfc":        True,
        "has_accel":      False,
        "has_battery":    False,
        "has_buzzer":     False,
        "has_motor":      False,
        "has_button":     True,
        "has_ble":        True,
        "uses_ble":       False,
    },
}

_DEFAULT_TYPE = "wand"


def _read_hubtype():
    try:
        with open("hubtype.txt", "r") as f:
            raw = f.read().strip().lower()
        if raw in _CONFIGS:
            return raw
        print("[hubtype] Unknown '%s', defaulting to '%s'" % (raw, _DEFAULT_TYPE))
        return _DEFAULT_TYPE
    except OSError:
        print("[hubtype] No hubtype.txt, defaulting to '%s'" % _DEFAULT_TYPE)
        return _DEFAULT_TYPE


HUB_TYPE = _read_hubtype()
HUB_CONFIG = _CONFIGS[HUB_TYPE]
print("[hubtype] %s (%d LEDs)" % (HUB_TYPE, HUB_CONFIG["num_leds"]))
