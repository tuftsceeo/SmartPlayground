"""
tl_config.py -- every number and default of the traffic light station.

Hardware r22. Nothing here has been checked on real parts. The lines marked
BENCH are guesses that only the bring-up tests (bench/) can settle.
Imported after the radio is up (AGENTS.md radio-first rule).
"""

VERSION = "0.2.0"              # status_report "v"

# ---- Power ----------------------------------------------------------------
# The one power setting: the highest value any color may reach, 0-255.
# 24 is the USB level. The station cannot tell USB from battery, so raise this
# only after bench tests 8 and 9, and never with USB plugged in.
POWER = 24                     # BENCH
# 0.2 A per color at 255 and 2.4 A in total: the 18 values may sum to 3060.
# lib/lights.py holds the same number as a ceiling, so this can only lower it.
MAX_SUM = 3060

# ---- Lights ---------------------------------------------------------------
LED_PIN = 0
LED_COUNT = 6
LED_TIMING = 1                 # BENCH test 1: 1 = 800 kHz, 0 = the slower 400 kHz
# Where red, green and blue go in each light's three bytes.
ORDERS = {"RGB": (0, 1, 2), "GRB": (1, 0, 2)}
LED_ORDER = "RGB"              # BENCH test 1: the other choice is "GRB"
# Place in the chain of each side's (top, middle, bottom) light.
CHAIN = {"a": (2, 1, 0), "b": (3, 4, 5)}      # BENCH test 2

# Red, green, blue at full brightness. BENCH test 10: tune through the windows.
COLORS = {
    "OFF": (0, 0, 0),
    "RED": (255, 0, 0),
    "ORANGE": (255, 40, 0),
    "AMBER": (255, 70, 0),
    "YELLOW": (255, 110, 0),
    "LIME": (110, 200, 0),
    "GREEN": (0, 200, 0),
    "TEAL": (0, 200, 90),
    "CYAN": (0, 180, 220),
    "SKY": (0, 60, 200),
    "BLUE": (0, 0, 255),
    "PURPLE": (120, 0, 255),
    "PALE_PURPLE": (190, 127, 255),     # reading a card, as on the icon display
    "MAGENTA": (255, 0, 160),
    "PINK": (255, 90, 110),
    "WHITE": (255, 130, 130),
}
FADE_MS = 150                  # default fade for state changes that fade
FRAME_MS = 20                  # step while a fade or pulse runs

# ---- Buttons ---------------------------------------------------------------
# (name, GPIO), top to bottom. Pull-up inputs: pressed reads 0.
BUTTONS = (("red", 1), ("yellow", 2), ("green", 18))
DEBOUNCE_MS = 30               # BENCH test 3: raise it if a press counts twice

# ---- Traffic light mode (no game running) ----------------------------------
FIRST_LIGHT = "red"
LIGHT_FADE_MS = 0              # a pressed light comes on at once
LEFT_ALONE_MS = 600000         # dim after 10 minutes with no button or card
DIM_LEVEL = 0.25               # never fully off

# ---- Feedback --------------------------------------------------------------
# The colors mean the same as on the icon display: purple = reading a card,
# blue = getting a game, green = worked, red = did not work, amber = the
# controller is busy or has no such game (and a missing part at power on).
POWER_ON_MS = 1000             # fill from the bottom
POWER_ON_COLOR = "WHITE"
POWER_ON_LEVEL = 0.3
WARN_COLOR = "AMBER"           # bottom = no radio, middle = no card reader
WARN_MS = 2000
CARD_COLOR = "PALE_PURPLE"     # one soft pulse
CARD_MS = 300
LOAD_COLOR = "SKY"             # fills upward
LOAD_START_LEVEL = 0.15        # the light being filled starts this bright
WORKED_COLOR = "GREEN"         # all six
WORKED_MS = 700
FAILED_COLOR = "RED"           # all six, then back to where it was
BUSY_COLOR = "AMBER"           # the same pulses: controller busy, or no such game
FAILED_MS = 600                # each pulse
FAILED_PULSES = 2
FIND_MS = 5000

# ---- Card reader (PN532, no interrupt or reset wire) -----------------------
I2C_SDA = 22
I2C_SCL = 23
I2C_FREQ = 100000
CARD_EVERY_MS = 500            # between card checks with no game running
CARD_WAIT_MS = 250             # how long one check waits for a card
SAME_CARD_MS = 1500            # a card left on the reader counts once

# ---- "light" messages from other devices ------------------------------------
LIGHT_HOLD_MS = 60000          # then back to the traffic light

# ---- Main loop -------------------------------------------------------------
LOOP_MS = 10
