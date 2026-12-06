"""
Tilt Rainbow -- the LED colour follows the wand's tilt, picked from a 32-entry
colour wheel. Tilting left/right walks round the wheel; tilting forward/back
sets the brightness. The button cycles through three modes:
  0 fill:   every LED shows the tilt colour;
  1 spot:   one LED lights, its position following the tilt;
  2 trail:  the tilt colour fades out behind a moving spot.
A hard shake flashes the whole wheel once. No sound.
"""
import time
import math
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import OFF, SHAPE_DIAMOND, MAGENTA

GAME_ICON = (SHAPE_DIAMOND, MAGENTA)
_EXIT_TAGS = exit_tags_excluding("tilt_rainbow")
NFC_EVERY = 10
LOOP_MS = 40
N_LEDS = 25
SHAKE_G = 1.8
SMOOTH = 0.25
MODES = ("fill", "spot", "trail")

# 32-step colour wheel, red -> yellow -> green -> cyan -> blue -> magenta -> red.
WHEEL = (
    (255, 0, 0), (255, 48, 0), (255, 96, 0), (255, 144, 0),
    (255, 192, 0), (255, 240, 0), (208, 255, 0), (160, 255, 0),
    (112, 255, 0), (64, 255, 0), (16, 255, 0), (0, 255, 32),
    (0, 255, 80), (0, 255, 128), (0, 255, 176), (0, 255, 224),
    (0, 224, 255), (0, 176, 255), (0, 128, 255), (0, 80, 255),
    (0, 32, 255), (16, 0, 255), (64, 0, 255), (112, 0, 255),
    (160, 0, 255), (208, 0, 255), (255, 0, 240), (255, 0, 192),
    (255, 0, 144), (255, 0, 96), (255, 0, 48), (255, 0, 16),
)


def clamp(v, lo, hi):
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def scale(rgb, k):
    return (int(rgb[0] * k), int(rgb[1] * k), int(rgb[2] * k))


def wheel_index(x):
    """Map a tilt of -1..1 g to a wheel index 0..31."""
    t = (clamp(x, -1.0, 1.0) + 1.0) / 2.0
    return clamp(int(t * len(WHEEL)), 0, len(WHEEL) - 1)


def brightness(y):
    """Map a forward/back tilt of -1..1 g to brightness 0.1..0.6."""
    t = (clamp(y, -1.0, 1.0) + 1.0) / 2.0
    return 0.1 + 0.5 * t


def spot_index(x, y):
    """Map the tilt to one LED on the 5x5 grid."""
    col = clamp(int((clamp(x, -1.0, 1.0) + 1.0) * 2.5), 0, 4)
    row = clamp(int((clamp(y, -1.0, 1.0) + 1.0) * 2.5), 0, 4)
    return row * 5 + col


def show_wheel(leds):
    for i in range(len(WHEEL)):
        leds.fill(scale(WHEEL[i], 0.3))
        time.sleep_ms(20)
    leds.off()


def draw(leds, mode, color, spot, trail):
    if mode == 0:
        leds.fill(color)
        return
    if mode == 1:
        leds.show_shape((spot,), color)
        return
    for i in range(N_LEDS):
        trail[i] = trail[i] * 0.7
    trail[spot] = 1.0
    groups = {}
    for i in range(N_LEDS):
        level = int(trail[i] * 4)
        if level > 0:
            c = scale(color, level / 4.0)
            groups.setdefault(c, []).append(i)
    leds.show_pattern(groups)


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, _EXIT_TAGS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    was_down = (btn.value() == 0)
    mode = 0
    frame = 0
    sx = 0.0
    sy = 0.0
    trail = [0.0] * N_LEDS
    leds.show_shape(GAME_ICON[0], GAME_ICON[1])
    time.sleep_ms(800)
    leds.off()
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if frame % NFC_EVERY == 0:
                cmd, uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
            down = (btn.value() == 0)
            if down and not was_down:
                mode = (mode + 1) % len(MODES)
                for i in range(N_LEDS):
                    trail[i] = 0.0
            was_down = down
            if accel:
                x, y, z = accel.read()
                if math.sqrt(x * x + y * y + z * z) > SHAKE_G:
                    show_wheel(leds)
                sx = sx + SMOOTH * (x - sx)
                sy = sy + SMOOTH * (y - sy)
                color = scale(WHEEL[wheel_index(sx)], brightness(sy))
                draw(leds, mode, color, spot_index(sx, sy), trail)
            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
