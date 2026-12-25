"""
Rule Board settings. EVERY PIN AND ADDRESS HERE IS UNCONFIRMED.

They come from web search results about the CrowPanel 5.79" (elecrow.com could
not be opened), not from a board. Check each against the board before wiring.
"""

# Same on both panels. It is also the end of the tag: getcode:ruleboard@rule1
BOARD_ID = "rule1"

# "in" on the panel with the input slider. That panel answers the wands.
# "out" on the panel with the output slider and the knob.
PANEL = "in"

# How a child sets the two ends: "show" (with the wand) or "knob".
ENDS = "show"

# UNCONFIRMED: e-paper, wired on the CrowPanel itself
EPD_SCK = 12
EPD_MOSI = 11
EPD_CS = 45
EPD_DC = 46
EPD_RST = 47
EPD_BUSY = 48
EPD_POWER = 7             # said to need high before the display answers

# UNCONFIRMED: slider reader and knob share one I2C bus on the GPIO header
I2C_SDA = 15
I2C_SCL = 17
I2C_HZ = 100000
NFC_ADDR = 0x24           # PN532
TWIST_ADDR = 0x3F         # SparkFun Qwiic Twist

# Display refresh. Slowest published figures win:
# Good Display (panel maker): full 3 s, partial 0.3 s, at 25 C; a full refresh
# after every 5 partial ones; at least one refresh every 24 hours.
# Elecrow manual: 6 s. Elecrow: 0 to 50 C.
SETTLE_MS = 350           # the slider must rest this long before drawing
MAX_PARTIAL = 5
CLEAN_MS = 15000          # untouched this long: a full refresh clears ghosts
DAY_MS = 86400000
BUSY_LIMIT_MS = 15000     # still busy after this: the display is stuck
