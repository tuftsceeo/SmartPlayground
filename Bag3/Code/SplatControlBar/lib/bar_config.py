"""
bar_config.py -- every setting of the Splat control bar
=======================================================
NOT VERIFIED ON HARDWARE. Both boards carry this file. Times are in ms.
Spots are 0-11 in code and 1-12 on the case.
"""

SPOTS = 12

# ─── Bluetooth board ──────────────────────────
# Splats the second board may hold. 12 needs the custom firmware (BUILD_FIRMWARE.md);
# 4 is the fallback for stock MicroPython. The board reports it in HELLO.
SPLAT_LIMIT = 12
# Search for missing Splats, as (interval, window) in microseconds: how often the
# radio listens and for how long. LIGHT is used while any Splat is connected.
SEARCH_FULL = (30_000, 30_000)
SEARCH_LIGHT = (100_000, 30_000)
SEARCH_RUN_MS = 10_000  # one search; the next starts by itself
HEARD_MS = 1000         # connect only to a Splat heard within this time
CONNECT_MS = 2000       # the radio gives up a connect after this
READY_MS = 5000         # connected but not usable after this: try again
RETRY_MS = 1000         # before the same Splat is tried again; others go first
NEW_TRIES = 3           # a new Splat that never works loses its spot after this
ERROR_TRIES = 5         # a Splat of ours: yellow after this many failed tries,
ERROR_AWAY_MS = 10_000  # or after this long away, if it was here since the start
TAKE_SPOT_MS = 10_000   # all spots taken: one whose Splat is away this long goes to a new one
FORGET_MS = 60_000      # an unpaired Splat is not paired again this long: switch it off
LEAVE_MS = 500          # to go dark and quiet before it is disconnected
STATE_MS = 250          # every spot's STATE at least this often

# ─── Relay (main board; the wand's own times are in wand/splat_bar.py) ───
RELAY_ON = True         # may wands and icon displays borrow Splats? False: the bar ignores them
RELAY_HOLD_MS = 60_000  # a silent wand keeps its Splats this long
RELAY_STATE_MS = 1000   # bar_state goes out at least this often, for each wand or group
RELAY_AGAIN_MS = (40, 120)   # and twice more after each change
RELAY_GAP_MS = 20       # never sooner than this after the last one
RELAY_MEMBERS_MAX = 40  # wands in one group: more do not fit in a message
RELAY_ENDED_MAX = 64    # ended requests remembered
GAP_MS = 10_000         # a Splat lost this long is replaced, in a bar game too

# ─── Bar games (main board) ───────────────────
TICK_MS = 20            # bar.tick()
GAME_STATE_MS = 1000    # bar_game goes out at least this often
GAME_WAND_MS = 6000     # a wand silent this long has left the game
SHARE_MAX = 140         # bytes of a game's own dict, inside a 240-byte message
LOADED_MS = 1000        # wait for the presses made while a game loaded, to drop them
START_AGAIN_MS = 3000   # the same Start this soon is a copy. After one that was refused:
REFUSED_AGAIN_MS = 300  # the M5Paper Remote sends each Start twice, 100 ms apart

# ─── Main board pins ──────────────────────────
LED_PIN = 0
I2C_SDA = 22
I2C_SCL = 23
I2C_FREQ = 100_000      # PN532 and Twist share the bus
RESET_PIN = 1           # D1, to the Bluetooth board's EN. Open-drain: never driven high
RESET_LOW_MS = 10
RESET_AFTER_MS = 10_000     # link down this long: restart the Bluetooth board
RESET_AGAIN_MS = 30_000     # before it is tried again
FAULT_MS = 500          # link down this long: bar fault. At power-up FAULT_START_MS
FAULT_START_MS = 5000

# ─── Serial link (both boards, crossed) ───────
LINK_UART = 1           # never UART0: boot text comes out there
LINK_TX = 16
LINK_RX = 17
LINK_BAUD = 921_600
LINK_RESEND_MS = 40
LINK_HELLO_MS = 250     # HELLO goes out this often, whatever else is sent
LINK_SILENT_MS = 3000   # nothing heard for this long: link down, bar fault
LINK_RX_BUFFER = 4096   # about 44 ms of a full wire: rides out a card page or an LED write
LINK_WINDOW = 8         # messages sent ahead of their acknowledgment
LINK_QUEUE_MAX = 64

# ─── Watchdog (both boards) ───────────────────
WATCHDOG_MS = 8000

# ─── Lights ───────────────────────────────────
BRIGHTNESS_CAP = 0.25   # bar_lights.py also refuses anything over its HARD_CAP
LEDS_PER_RING = 8       # 7 arms, then the status dot
FRAME_MS = 20           # shortest time between two frames

# One row per spot: (ring's place on the data chain, LED of arm 0, direction).
# Order is the U in SPEC.md section 8. LED and direction are NOT known yet: the
# one-LED-at-a-time bench script will fill them in.
RING_MAP = (
    (0, 0, 1), (1, 0, 1), (2, 0, 1), (3, 0, 1), (4, 0, 1), (5, 0, 1),
    (11, 0, 1), (10, 0, 1), (9, 0, 1), (8, 0, 1), (7, 0, 1), (6, 0, 1),
)

# Colors at full scale; the cap is applied on output. They mean the same as on the
# icon display: purple = reading a card, yellow = a part is missing, red = failed.
GREEN = (0, 255, 0)
YELLOW = (255, 170, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)
PURPLE = (160, 0, 255)
OFF = (0, 0, 0)

POINTER_BLINK_MS = 300          # on, then off, for this long each
PICKED_GAP_MS = 100             # pointer on a picked Splat: steady, with this short gap
CRITICAL_BLINK_MS = 500
DOUBLE_BLINK_MS = (120, 120, 120, 840)   # on, off, on, off: Splat error and bar fault
ERROR_STAGGER_MS = 100          # shift per spot, so 12 errors don't flash together
CARD_PULSE_MS = 600             # one purple pulse of all dots
FAILED_PULSE_MS = 600           # "didn't work": each red pulse of all arms
FAILED_PULSES = 2

# ─── Knob ─────────────────────────────────────
KNOB_POLL_MS = 10
KNOB_GONE = 20          # this many reads failed in a row: no knob,
KNOB_RETRY_MS = 1000    # so look this seldom
KNOB_SETTLE_MS = 30     # after an edge, others this soon are the switch bouncing
DOUBLE_PRESS_MS = 400   # second press within this of the first: menu
HOLD_MS = 2000          # stop the game and clear every Splat
KNOB_TIMEOUT_MS = 10_000
# Menu entries in turning order, each with the knob's own light color.
MENU = (("switch", (0, 0, 255)), ("release", (160, 0, 255)), ("reset", (255, 150, 0)),
        ("unpair", (255, 0, 0)), ("cancel", (255, 255, 255)))
MENU_START = "switch"   # shown first: it does nothing unless two Splats are picked

# ─── NFC reader ───────────────────────────────
CARD_AGAIN_MS = 1500    # the same card counts again after this long away
CARD_LOOK_MS = 200      # pause between looks while a card lies on the reader
CARD_TRIES = 3          # reads of a card that gives no command, before it counts as unknown
CARD_LOST_MS = 500      # a card gone this long before it was read counts as unreadable
READER_REFRESH_MS = 10_000   # restart a search that has found nothing
READER_RETRY_MS = 5000  # between attempts to wake a reader that failed twice
