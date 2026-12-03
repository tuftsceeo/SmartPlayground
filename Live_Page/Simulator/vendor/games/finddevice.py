"""
Find Device — hidden identify animation (ESP-NOW targeted only).

Triggered when the teacher clicks this wand in a device list. The hub/remote
broadcasts {"type":"start_game","name":"finddevice","mac":<this wand's MAC>};
espnow_manager.poll() delivers it only to the matching wand, which runs this.

Shows the wand's ID and beeps so it can be picked out of a pile: the nickname
letter by letter in its colour, then its shape; or, unset, the last 6 MAC
digits in the default ID colour (lib/device_cfg.py id_parts). Stops after 5
seconds, or when the wand button is pressed, or on stop / another game's
start_game. Repeat finddevice copies (the Dial sends 3) are ignored; main.py
_run_games relaunches the game Find Me interrupted. Not an NFC game — listed in
game_tags.HIDDEN_TAGS only.

Standard game shape: play(nfc, leds, buz, accel, i2c, enow).
"""

import time
from machine import Pin

import leds as leds_mod

BUTTON_PIN = 0          # active-low (PULL_UP); 0 == pressed
DURATION_MS = 5000      # auto-stop after 5 s
FRAME_MS = 60
BEEP_EVERY_FRAMES = 12  # ~ every 0.72 s
BEEP_FREQ = 1500
BEEP_MS = 60
GLYPH_ON_MS = 500       # each ID character, then dark for GLYPH_OFF_MS
GLYPH_OFF_MS = 120      # so a repeated digit reads as two


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    print("\n  === FIND DEVICE (identify) ===")
    btn = Pin(BUTTON_PIN, Pin.IN, Pin.PULL_UP)
    btn_was_down = (btn.value() == 0)
    import device_cfg
    from espnow_manager import get_own_mac
    names, co = device_cfg.id_parts(get_own_mac())
    glyphs = [getattr(leds_mod, n) for n in names if hasattr(leds_mod, n)]
    color = getattr(leds_mod, co, leds_mod.WHITE)
    try:
        if buz:
            buz.confirm()
        start = time.ticks_ms()
        frame = 0
        while time.ticks_diff(time.ticks_ms(), start) < DURATION_MS:
            # Exit on ESP-NOW stop / another start_game (force-switch).
            if enow:
                msg_type, data, _ = enow.poll()
                if msg_type == "start_game" and data.get("name") == "finddevice":
                    pass                      # a repeat copy
                elif msg_type in ("stop", "start_game"):
                    print("  Find: interrupted by %s" % msg_type)
                    return

            # Exit on a fresh button press.
            down = (btn.value() == 0)
            if down and not btn_was_down:
                print("  Find: stopped by button")
                return
            btn_was_down = down

            el = time.ticks_diff(time.ticks_ms(), start)
            k, t = divmod(el, GLYPH_ON_MS + GLYPH_OFF_MS)
            if t < GLYPH_ON_MS and glyphs:
                leds.show_shape(glyphs[k % len(glyphs)], color)
            else:
                leds.off()
            if buz and frame % BEEP_EVERY_FRAMES == 0:
                buz.beep(BEEP_FREQ, BEEP_MS)

            time.sleep_ms(FRAME_MS)
            frame += 1
        print("  Find: done (5s)")
    finally:
        # Beeps are one-shot (PWM deinits after each), so nothing to silence;
        # just clear the LEDs on the way out.
        leds.off()
        print("  === RETURNING TO PROGRAMMING MODE ===\n")


def main():
    """Standalone bench test: run the identify animation once."""
    import machine
    from leds import Leds
    from buzzer import Buzzer
    from espnow_manager import ESPNowManager

    leds = Leds()
    buz = Buzzer(19)
    enow = ESPNowManager()
    try:
        enow.init()
    except Exception:
        enow = None
    play(None, leds, buz, None, None, enow)


if __name__ == "__main__":
    main()
