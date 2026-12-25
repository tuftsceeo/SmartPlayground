"""
Splat Colors — tap a color card; every Splat turns that color; press Splats to fill the wand
"""
import time

try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated
from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
import signals
from leds import OFF, RED, GREEN, BLUE, MAGENTA, SHAPE_BULLSEYE

GAME_ICON = (SHAPE_BULLSEYE, MAGENTA)   # start signature

_EXIT_TAGS = exit_tags_excluding("splatgame")
COMMANDS = _EXIT_TAGS | {"red", "green", "blue"}
COLORS = {"red": RED, "green": GREEN, "blue": BLUE}
GOAL = 5             # presses to fill the wand
NFC_EVERY = 25
LOOP_MS = 20         # quick enough to read every message that arrives
SAY_MS = 500         # the wand in charge repeats the state this often
LEAD_MS = 4000       # quiet this long (8 repeats missed): another wand takes over
AGAIN = 15           # repeat a tapped card this often (frames) until the state shows it


def _draw(leds, color, hits):
    # One row of lights per press, filling from the bottom.
    leds.off()
    for row in range(hits):
        for col in range(5):
            leds.np[(4 - row) * 5 + col] = color
    leds.np.write()


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    frame = 0
    last_uid = None
    color = "green"
    hits = 0
    wins = None          # celebrations so far; None until this wand knows
    shown = None         # (color, hits) on the lights
    pressed = {}         # Splat MAC -> its newest press count
    picks = {}           # wand MAC -> its newest card number
    cards = 0            # cards tapped on this wand
    ask = None           # my card message, until the wand in charge shows it
    ask_until = 0
    said_at = 0
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((523, 60), (392, 60), (784, 160)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    # One wand is in charge of the color and the count; the others copy it.
    # Listen for half a second before taking charge.
    in_charge = False
    lead_at = time.ticks_add(time.ticks_ms(), 500 - LEAD_MS)
    try:
        while True:
            msg_type, data, mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            now = time.ticks_ms()
            say = False
            won = False
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "splatgame"):
                e = data.get("e")
                s = data.get("src", 0)
                k = data.get("k", 0)
                if e == "color" and s and data.get("c") in COLORS and (s < me or not in_charge):
                    lead_at = now               # that wand is in charge: copy its state
                    color = data.get("c")
                    if data.get("h", 0) > hits:
                        buz.beep(880, 60)
                    hits = min(data.get("h", 0), GOAL)
                    won = wins is not None and data.get("w", 0) > wins
                    wins = data.get("w", 0)
                    if ask and ask["c"] == color:
                        ask = None
                elif e == "press":
                    # A Splat sends its total, so a lost message loses no press.
                    more = k - pressed.get(mac, k - 1)
                    if more > 0 or more < -3:   # far below: that Splat restarted
                        pressed[mac] = k
                        if in_charge:
                            hits = min(hits + max(more, 1), GOAL)
                            buz.beep(880, 60)
                            say = True
                elif e == "pick" and k != picks.get(mac):
                    picks[mac] = k
                    if in_charge and data.get("c") in COLORS:
                        color = data.get("c")
                        hits = 0
                        say = True

            in_charge = time.ticks_diff(now, lead_at) >= LEAD_MS
            if in_charge and wins is None:
                wins = 0

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if uid is None:
                    last_uid = None
                elif cmd in COLORS and uid != last_uid:
                    last_uid = uid
                    leds.flash_color(COLORS[cmd], times=1, on_ms=150, off_ms=50)
                    buz.confirm()
                    shown = None
                    if in_charge:
                        color = cmd
                        hits = 0
                        say = True
                    else:
                        cards += 1
                        ask = {"type": "splatgame", "from": "wand", "e": "pick",
                               "c": cmd, "k": cards}
                        ask_until = time.ticks_add(time.ticks_ms(), 3000)
                        enow.broadcast(ask)

            if (color, hits) != shown:
                shown = (color, hits)
                _draw(leds, COLORS[color], hits)

            if in_charge:
                ask = None
                if hits >= GOAL:
                    wins += 1
                    hits = 0
                    won = True
                if say or won or time.ticks_diff(now, said_at) >= SAY_MS:
                    said_at = now
                    state = {"type": "splatgame", "from": "wand", "e": "color", "c": color,
                             "h": hits, "w": wins, "src": me}
                    enow.broadcast(state)
                    if won:                     # the celebration blocks: say it twice first
                        time.sleep_ms(30)
                        enow.broadcast(state)
            elif ask and frame % AGAIN == 0:
                if time.ticks_diff(ask_until, now) > 0:
                    enow.broadcast(ask)
                else:
                    ask = None

            if won:
                signals.win(leds, buz)
                shown = None

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
