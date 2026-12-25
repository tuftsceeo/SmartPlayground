"""
Hot Potato — pass the potato card from wand to wand; it gets hotter each pass
"""
import time
from machine import Pin

try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated
from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
import signals
from leds import OFF, YELLOW, ORANGE, RED, SKY, SHAPE_FLAME, SHAPE_HAND

# room test: one holder = holding
GAME_ICON = (SHAPE_FLAME, ORANGE)   # start signature

_EXIT_TAGS = exit_tags_excluding("hotpotato")
COMMANDS = _EXIT_TAGS | {"potato"}
NFC_EVERY = 10
LOOP_MS = 50
COOKED = 8          # passes until the potato is cooked
SAY_MS = 500        # the holder repeats its state this often
COOKED_MS = 3000    # the wand that cooked it keeps saying so this long


def _heat(n):
    if n < 3:
        return YELLOW
    if n < 6:
        return ORANGE
    return RED


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    motor = Pin(21, Pin.OUT, value=0)
    frame = 0
    n = 0               # passes so far this round
    r = 0               # round number: goes up each time the potato is cooked
    holding = False
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1
    owner = 0           # src of the wand that has the potato
    said = None         # my newest message, repeated while I hold or have just cooked it
    said_at = 0
    cooked_at = None
    last_uid = None
    shown = None

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    for freq, ms in ((392, 70), (330, 70), (523, 140)):
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        while True:
            cooked = False
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if (msg_type == "raw" and isinstance(data, dict)
                    and data.get("type") == "hotpotato"):
                m = data.get("n", 0)
                mr = data.get("r", 0)
                s = data.get("src", 0)
                # Newest pass wins; on a tie, the wand with the lower src keeps it.
                if data.get("e") == "got" and (mr > r or (mr == r and (
                        m > n or (m == n and s < owner)))):
                    if holding:
                        holding = False
                        buz.beep(660, 60)
                        buz.beep(440, 90)
                    r = mr
                    n = m
                    owner = s
                    if n >= COOKED:
                        cooked = True

            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if uid is None:
                    last_uid = None
                elif cmd == "potato" and uid != last_uid:
                    last_uid = uid
                    if not holding:
                        holding = True
                        n += 1
                        owner = me
                        said = {"type": "hotpotato", "e": "got", "n": n, "r": r, "src": me}
                        said_at = time.ticks_ms()
                        cooked_at = None
                        enow.broadcast(said)
                        motor.value(1)
                        buz.beep(523, 60)
                        buz.beep(784, 120)
                        motor.value(0)
                        if n >= COOKED:
                            cooked = True

            if cooked:
                signals.win(leds, buz)
                if holding:
                    cooked_at = time.ticks_ms()
                n = 0
                r += 1
                owner = 0
                holding = False
                shown = None

            now = time.ticks_ms()
            if cooked_at is not None and time.ticks_diff(now, cooked_at) >= COOKED_MS:
                cooked_at = None
            if (holding or cooked_at is not None) and time.ticks_diff(now, said_at) >= SAY_MS:
                said_at = now
                enow.broadcast(said)

            want = ("hold", n) if holding else ("wait", 0)
            if want != shown:
                if holding:
                    leds.show_shape(SHAPE_FLAME, _heat(n), bg=OFF)
                else:
                    leds.show_shape(SHAPE_HAND, SKY, bg=OFF)
                shown = want

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        motor.value(0)
        leds.off()
