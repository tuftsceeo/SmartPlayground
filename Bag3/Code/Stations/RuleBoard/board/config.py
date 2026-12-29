"""
Rule Board settings. EVERY PIN AND ADDRESS HERE IS UNCONFIRMED.

Pins are the ones proposed in the design hand-off (r24). No board has been
built or powered. Check each against the board before wiring.
"""

# Same on both screens. It is also the end of the tag: getcode:ruleboard@rule1
BOARD_ID = "rule1"

# "in" on screen 1 (top, slider 1). That screen answers the wands.
# "out" on screen 2 (bottom, slider 2, speaker, tap spot).
PANEL = "in"

# E-paper, wired on the CrowPanel itself. Matches Elecrow's schematics (V1.0,
# V1.2, V1.3) and example code; not tried on a board.
EPD_SCK = 12
EPD_MOSI = 11
EPD_CS = 45
EPD_DC = 46
EPD_RST = 47
EPD_BUSY = 48
EPD_POWER = 7             # high switches the display on
UPSIDE_DOWN = False       # False: the display's ribbon cable is on the left

# UNCONFIRMED: slider reader
I2C_SDA = 15
I2C_SCL = 16
I2C_HZ = 100000
NFC_ADDR = 0x24           # PN532

# Only for coins left blank: {"04:A1:...": "rbi:pitch"}. Written coins need nothing here.
COINS = {}

# UNCONFIRMED: the two NeoKey buttons beside this screen, and their lights
BTN_LEFT = 9
BTN_RIGHT = 14
BTN_LIGHTS = 8            # left first, then right

# UNCONFIRMED: speaker amplifier (MAX98357), on screen 2 only
AMP_BCLK = 21
AMP_LRCLK = 38
AMP_DIN = 3

# Display refresh. Slowest published figures win:
# Good Display (panel maker): full 3 s, partial 0.3 s, at 25 C; a full refresh
# after every 5 partial ones; at least one refresh every 24 hours.
# Elecrow manual: 6 s. Elecrow: 0 to 50 C.
SETTLE_MS = 350           # the slider must rest this long before drawing
MAX_PARTIAL = 5
CLEAN_MS = 15000          # untouched this long: a full refresh clears ghosts
DAY_MS = 86400000
BUSY_LIMIT_MS = 15000     # still busy after this: the display is stuck

# ── DEFAULTS NOT DECIDED YET ──
# What each button steps through, in order, for the end it sits at.
#   pitch, yaw, roll, light: 0 (first end) to 10 (last end)
#   side: 1 to 6     button: 1 pressed, 0 released
#   volume, tone, bright: 0 (off) to 10     count: 0 to 25     number: 0 to 9
#   color: 0 red, orange, yellow, green, light blue, blue, 6 violet
CHOICES = {
    "pitch": (0, 5, 10), "yaw": (0, 5, 10), "roll": (0, 5, 10), "light": (0, 5, 10),
    "side": (1, 2, 3, 4, 5, 6), "button": (1, 0),
    "volume": (0, 2, 4, 6, 8, 10), "tone": (0, 1, 3, 5, 8, 10),
    "color": (0, 1, 2, 3, 4, 5, 6), "bright": (0, 2, 4, 6, 8, 10),
    "count": (0, 5, 10, 15, 20, 25), "number": (0, 1, 3, 5, 7, 9),
}
# The two ends at power-on: the whole range. Changes are forgotten at power-off.
START = {
    "pitch": (0, 10), "yaw": (0, 10), "roll": (0, 10), "light": (0, 10),
    "side": (1, 6), "button": (1, 0),
    "volume": (0, 10), "tone": (0, 10), "color": (0, 6), "bright": (0, 10),
    "count": (0, 25), "number": (0, 9),
}
SOUNDS = True             # a click at each new stop, a chime when a wand gets a rule
EQUAL_ENDS = False        # may both ends be the same?

# Button lights, steady: white, or the color that end is set to.
LIGHT_PLAIN = (40, 40, 40)
LIGHT_COLORS = ((80, 0, 0), (80, 25, 0), (70, 50, 0), (0, 70, 0), (0, 50, 60), (0, 0, 90),
                (45, 0, 70))

# Written into the wand's game when this board installs it (board_setup.py).
WAND = {
    "HOST": BOARD_ID,
    # Both use all 25 lights: "newest", "count" or "number" shows.
    "COUNT_OR_NUMBER": "newest",
    # Which side is up: 1 first, 6 last.
    "FACES": ("face up", "upright", "right side up", "upside down", "left side up", "face down"),
}
