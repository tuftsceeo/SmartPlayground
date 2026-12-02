"""
Wand Module — NFC Multi-Trigger Event Engine
==============================================
Board: Seeed XIAO ESP32-C6
Requires hubtype.txt containing: wand

Triggers: buttondown, buttonup, whenshake
Actions:  playnote, note_a-g/note_c_high, turnred/green/blue/purple/yellow/white/off,
          cat, chicken, cow, dog, pig, duck, elephant, horse, goat
Combinators: and, then
Controls: start, stop, plus game tags (see lib/game_tags.py);
          start_game may also be received over ESP-NOW
Utility: battery (LED flash; status_poll is auto-answered by espnow_manager)
"""

# Radio prewarm, before any other import (the wand's prewarm_ap(); AGENTS.md:
# nothing may allocate before the radio claims its memory). ESPNowManager.init()
# in _boot() finds ESP-NOW active and keeps it. Same antenna and rxbuf as
# lib/espnow_manager.py (EXTERNAL_ANTENNA, ESPNOW_RXBUF).
try:
    import network, espnow
    from machine import Pin
    Pin(3, Pin.OUT).value(0)
    import time
    time.sleep_ms(100)
    Pin(14, Pin.OUT).value(1)
    network.WLAN(network.STA_IF).active(True)
    _e = espnow.ESPNow()
    _e.config(rxbuf=4096)
    _e.active(True)
    del _e
except Exception as _err:
    print("  [WARN] radio prewarm failed; ESPNowManager.init() will retry:", _err)
# Splat host: BLE up before other imports (see known_issues 2026-11-12).
try:
    import os
    os.stat("/role.txt")
    import ubluetooth
    ubluetooth.BLE().active(True)
except Exception:
    pass

import machine
import time
import sys
import json
import gc
import os

from hubtype import HUB_TYPE, HUB_CONFIG
from pn532 import PN532
from lis2dw12 import LIS2DW12, RANGE_4G
from max17048 import MAX17048

from leds import (
    Leds, TRIGGER_ORDER, battery_color, WHITE, OFF,
    SHAPE_CHECK, SHAPE_X, RED, GREEN, AMBER, CYAN, BLUE_DIM,
    # GAME_ICON palette/shapes (loading indicator, see below).
    PURPLE, ORANGE, LIME, SKY, TEAL, MAGENTA, PINK, ROSE, INDIGO, YELLOW,
    SHAPE_BULLSEYE, SHAPE_INNER_3x3, SHAPE_FLAME, SHAPE_MUSIC,
    SHAPE_ARROW_UP, SHAPE_ROW3, SHAPE_SPIRAL, SHAPE_SLASH_L, SHAPE_WIFI,
    SHAPE_WIFI_2, BLUE, ORANGE,
    SHAPE_RAINDROP, SHAPE_DIAMOND, SHAPE_POINTER, SHAPE_EXCLAIM,
    SHAPE_FASTFORWARD,
)
from power_led import PowerLed
from buzzer import Buzzer
from nfc_reader import NfcReader, split_prefixed, parse_splat_card, is_valid_slug
import nfc_reader
from actions import ActionRunner, ACTIONS, ANIMAL_SOUNDS, ACTION_RESOURCE, resolve_and_group, chain_to_str
from battery import show_battery
from espnow_manager import ESPNowManager
from game_tags import GAME_TAGS, CONTROL_TAGS, HIDDEN_TAGS
import brightness
import game_store
import memprobe  # BENCH: see lib/memprobe.py docstring

# Games pulled from the Broadcast Box live in /games/<slug>.py. Putting that
# directory on sys.path is what lets _load_play() import a pulled game with
# the same bare __import__(name) it uses for a built-in -- no special loader,
# no path juggling at launch time. Done here, before anything calls
# game_store.slugs(), so ALL_COMMANDS below sees the library.
game_store.ensure_dir()
if game_store.GAMES_DIR not in sys.path:
    sys.path.append(game_store.GAMES_DIR)

# ─────────────────────────────────────────────
# GAME MODULES (lazy import on tap -- see below)
# ─────────────────────────────────────────────
# Each game used to be a top-level `from <game> import play` here: 15
# imports, 4719 lines of game source compiled to RAM-resident bytecode on
# EVERY boot, of which exactly one game ever runs in a given session. That
# was the root cause of "OSError: WiFi Out of Memory" at enow.init() below
# -- MicroPython's GC heap is carved out of the IDF heap in splits that
# are never returned, and the eager-import baseline left too little
# contiguous IDF heap for esp_wifi_init()/esp_wifi_start() to succeed.
# See Bag3/Code/TeacherTools/BroadcastBox/docs_and_design/old/2026-09-01-wifi-handoff-diagnosis.md.
#
# GAME_MODULES maps tag name -> module basename (not a callable -- the
# module is compiled only when its tag is actually tapped or ESP-NOW
# start_game names it). _load_play() below does the import.
GAME_MODULES = {
    "colorquest":     "color_quest",
    "freezedance":    "freeze_dance",
    "jumpin":         "jumpin",
    "cooking":        "cooking",
    "melody":         "melody",
    "shake":          "shake",
    "shakerainbow":   "shake_rainbow",
    "rainbow":        "rainbow",
    "jump":           "jump",
    "sound":          "sound",
    "nfcsound":       "nfc_sound",
    "simpleicecream": "simpleicecream",
    "multiicecream":  "multiicecream",
    "gestures":       "gestures",
    # Two-device game: this is the wand half. The icon display runs its own
    # goalrace.py, a different program that happens to play the same game.
    "goalrace":       "goalrace",
    # Two-device game: wand half; the Splat Companion runs its splatecho.py.
    "splatecho":      "splatecho",
    # Hidden (ESP-NOW only, never NFC): targeted identify animation.
    "finddevice":     "finddevice",
}

if set(GAME_MODULES.keys()) != (GAME_TAGS | HIDDEN_TAGS):
    print("  [ERR] GAME_MODULES keys do not match GAME_TAGS|HIDDEN_TAGS in game_tags.py")
    print("        modules:  %s" % sorted(GAME_MODULES.keys()))
    print("        expected: %s" % sorted(GAME_TAGS | HIDDEN_TAGS))

# GAME_MODULES above is the BUILT-IN table only, and the drift check is
# deliberately scoped to it: games pulled from the Broadcast Box live in
# /games/<slug>.py and are discovered at runtime, so they can never appear
# in game_tags.py and must not trip that check.
#
# Everything downstream asks game_module()/is_game() instead of indexing
# GAME_MODULES directly, so a pulled game loads, chains and unloads by
# exactly the same path as a built-in.


def _module_on_flash(mod):
    """True if <mod>.py (or .mpy) is in the flash root.

    Accepts .mpy so a future mpy-cross precompile pass needs no change here.
    """
    for ext in (".py", ".mpy"):
        try:
            os.stat(mod + ext)
            return True
        except OSError:
            continue
    return False


def game_module(name):
    """Module basename for a game tag, or None if this wand cannot play it.

    Every game is optional on every device. A built-in is only playable if
    its file is actually on flash, exactly as a pulled game is only playable
    if /games holds it -- so a tag whose file was never installed or was
    removed reads as "not a game here" and falls through to the ordinary
    unknown-tag response, rather than a load failure.

    Built-ins win over pulled games: a pulled file can never shadow one
    (the app also refuses those slugs at name-entry time), but if one ever
    lands on flash the built-in is still what runs.
    """
    if name in GAME_MODULES:
        mod = GAME_MODULES[name]
        if _module_on_flash(mod):
            return mod
        # Falls through rather than returning None: the built-in games are
        # moving out of the flash root and into /games, alongside the pulled
        # ones, and /games is on sys.path either way. Being in GAME_MODULES
        # is a claim about the tag, not about where the file sits -- so a
        # game found only in /games is still this wand's to play.
    if game_store.exists(name):
        return name          # /games is on sys.path; slug == module name
    return None


# ─────────────────────────────────────────────
# JSON TELEMETRY (output-only)
# ─────────────────────────────────────────────
# The wand otherwise only prints prose, which ChatBroadcast's direct-USB-push
# path cannot tell apart from any other MicroPython board, or wait on to know
# a push landed. This is the wand-side mirror of BBoxFirmware/bbox_server.py's
# `identity`/`heartbeat` lines -- same shapes, so ChatBroadcast's existing
# NDJSON line reader (ChatBroadcast/js/device/bboxLink.js) parses it unchanged.
#
# Output-only: there is no command listener here. ChatBroadcast drives file
# pushes and resets from the raw REPL, same as for the Box's firmware install.
#
# The main loop and the boot countdown still read and discard stdin
# (lib/stdin_drain.py, every 250 ms) so that Ctrl-C keeps working: on
# MicroPython v1.28 a program that never reads stdin over USB-Serial-JTAG
# fills its 259-byte buffer with whatever the host sends, and from then on
# every Ctrl-C is left unseen in the USB FIFO. lib/stdin_drain.py has the
# source details; known_issues/2026-11-17-wand-ctrlc-stdin-full.md the test.
WAND_VERSION = "0.2.0"


def _emit(obj):
    """Print one JSON line. No try/except -- a bad payload here is a bug in
    this file, not a runtime condition to hide (HARDWARE_PROTOCOL.md: "every
    abort prints its reason ... zero silent failures")."""
    print(json.dumps(obj))


def is_game(name):
    return game_module(name) is not None


memprobe.probe("after-imports")  # BENCH: the number that proves the fix

# ─────────────────────────────────────────────
# GAME ICON (shown briefly while a game's module is being imported)
# ─────────────────────────────────────────────
# No such name -> icon table existed anywhere on the wand before this.
# Colors are grounded where a brand color is already published to
# teachers in Live_Page/wand_icons.html (colorquest, freezedance, cooking,
# melody); the rest are chosen for maximum pairwise distinction. A
# per-pixel RGB icon system is planned separately (Stations/Icon Display
# Station/wand_icon.md) and may supersede this SHAPE_*-based table --
# noted at decision time, kept anyway per request.
GAME_ICON = {
    "colorquest":     (SHAPE_BULLSEYE,   GREEN),
    "freezedance":    (SHAPE_INNER_3x3,  PURPLE),
    "cooking":        (SHAPE_FLAME,      ORANGE),
    "melody":         (SHAPE_MUSIC,      CYAN),
    "jumpin":         (SHAPE_ARROW_UP,   LIME),
    "jump":           (SHAPE_ARROW_UP,   SKY),
    "rainbow":        (SHAPE_ROW3,       TEAL),
    "shakerainbow":   (SHAPE_SPIRAL,     MAGENTA),
    "shake":          (SHAPE_SLASH_L,    AMBER),
    "sound":          (SHAPE_MUSIC,      AMBER),
    "nfcsound":       (SHAPE_WIFI,       AMBER),
    "simpleicecream": (SHAPE_RAINDROP,   PINK),
    "multiicecream":  (SHAPE_DIAMOND,    ROSE),
    "gestures":       (SHAPE_POINTER,    INDIGO),
    "goalrace":       (SHAPE_FASTFORWARD, LIME),
    "splatecho":      (SHAPE_DIAMOND,    YELLOW),
    "finddevice":     (SHAPE_EXCLAIM,    WHITE),
}

if set(GAME_ICON.keys()) != set(GAME_MODULES.keys()):
    print("  [ERR] GAME_ICON keys do not match GAME_MODULES")
if len(set(GAME_ICON.values())) != len(GAME_ICON):
    print("  [ERR] GAME_ICON has duplicate (shape, color) pairs -- "
          "two games would look identical while loading")

# ─────────────────────────────────────────────
# PINS FROM HUBTYPE
# ─────────────────────────────────────────────
I2C_SDA      = HUB_CONFIG["i2c_sda"]
I2C_SCL      = HUB_CONFIG["i2c_scl"]
BUZZER_PIN   = HUB_CONFIG["buzzer_pin"]
MOTOR_PIN    = HUB_CONFIG["motor_pin"]
SWITCH_PIN   = HUB_CONFIG["button_pin"]
ACCEL_INT1   = HUB_CONFIG["accel_int1_pin"]
# PN532 NFC reader lives at I2C 0x24 (lib/pn532.py).
NFC_ADDR     = HUB_CONFIG.get("nfc_addr", 0x24)

# ─────────────────────────────────────────────
# TAG COMMANDS
# ─────────────────────────────────────────────
FIXED_TRIGGERS = {"buttondown", "buttonup", "whenshake"}
COMBINATORS    = {"and", "then"}
CONTROLS       = GAME_TAGS | CONTROL_TAGS
UTILITY        = {"battery", "splathost", "player"}
BROADCAST      = {"getcode", "claim"}
BASE_COMMANDS  = FIXED_TRIGGERS | ACTIONS | ANIMAL_SOUNDS | COMBINATORS | CONTROLS | UTILITY | BROADCAST
# Pulled games answer to their own slug as a tag. Computed once at import:
# the wand resets after every successful pull, so this can never go stale.
ALL_COMMANDS   = BASE_COMMANDS | set(game_store.slugs())

# ─────────────────────────────────────────────
# ADDING A NEW GAME
# ─────────────────────────────────────────────
# Each game is a separate module in this folder that exposes a single
# `play(...)` entry point, imported lazily (on tap) rather than at boot --
# see the GAME_MODULES comment above for why. To add a new game named
# "yourgame":
#
#   1. Create `yourgame.py` in this folder exposing
#      `def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None): ...`
#      returning when the "stop" NFC tag, ESP-NOW stop, or ESP-NOW
#      start_game is received (poll enow every loop). Parameters are
#      passed positionally up to as many as play() declares (6, 7 or 8);
#      `batt` is the MAX17048 fuel gauge and is None when the board has
#      none. The 8th argument is `net` for a lobby game (SPLAT_HOST with
#      SPLATS_MIN, or PLAYERS_MIN alone), the wand's own Splats for a
#      SPLATS_LOCAL game, else None (see README.md).
#   2. Add the tag name `"yourgame"` to GAME_TAGS in lib/game_tags.py.
#   3. Add `"yourgame": "yourgame"` to GAME_MODULES in this file --
#      key is the tag name, value is the module's filename (no `.py`).
#      They differ for a few games (e.g. "colorquest" -> "color_quest");
#      match your actual filename.
#   4. In yourgame.py, union EXIT_TAGS into COMMANDS and exit when
#      `cmd in EXIT_TAGS` so kids can switch games via any game tag.
#   5. The teacher prints an NFC tag whose NDEF text payload is
#      `yourgame`. Tapping it from idle enters the game; tapping the
#      `stop` tag or another game tag exits back to programming mode.
#   6. Do NOT have yourgame.py register a persistent callback on enow,
#      leds, nfc, or any Pin (e.g. enow.set_status_provider, Pin.irq), and
#      do not stash a reference to any object play() was passed in a
#      module-level or other long-lived name. A game is imported and
#      unloaded on every play; a callback or stored reference into it
#      keeps the whole module pinned in RAM even after unload, defeating
#      the point of lazy loading and silently doubling the module's
#      memory cost on the next tap.
#
# See `jumpin.py` for the simplest possible example and
# `freeze_dance.py` for a more complete game (ESP-NOW messaging,
# accelerometer-driven state, multi-role logic).

# ─────────────────────────────────────────────
# NFC SLEEP TIMEOUT
# ─────────────────────────────────────────────
NFC_SLEEP_MS = 30_000  # 30 seconds of inactivity before NFC sleeps
SOC_REFRESH_MS = 60_000  # battery gauge re-read while idle or asleep

# ─────────────────────────────────────────────
# HARDWARE (LEDs init FIRST for boot indicator)
# ─────────────────────────────────────────────
leds     = Leds()

# ── BOOT STEP 1: Power-status LED + boot indicator on immediately ──
pled     = PowerLed()   # discrete power LED on Pin 2 (Bag3)
pled.on()

# /boot_ok is written after a boot with no warning or failure and removed by
# any later one (and by tools/deploy.py). Without it, main() runs the debug
# boot: boot-stage LEDs, memory probes and the held result bar.
BOOT_OK_PATH = "/boot_ok"
try:
    os.stat(BOOT_OK_PATH)
    DEBUG_BOOT = False
except OSError:
    DEBUG_BOOT = True
if DEBUG_BOOT:
    leds.boot_power()

i2c      = machine.SoftI2C(sda=machine.Pin(I2C_SDA), scl=machine.Pin(I2C_SCL), freq=HUB_CONFIG["i2c_freq"])
buz      = Buzzer(BUZZER_PIN)
btn      = machine.Pin(SWITCH_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
int1_pin = machine.Pin(ACCEL_INT1, machine.Pin.IN)
motor    = machine.Pin(MOTOR_PIN, machine.Pin.OUT, value=0)

# ─────────────────────────────────────────────
# SCAN FEEDBACK
# ─────────────────────────────────────────────
def on_tag_detect(uid_hex, sak):
    pass

def on_scan_progress(frame):
    leds.scan_animate(frame)

def on_scan_complete(command):
    leds.scan_complete()
    if command:
        buz.beep(1200, 50)
        motor.value(1); time.sleep_ms(60); motor.value(0)
    else:
        buz.beep(400, 80)

def read_with_feedback(reader):
    return reader.read_command(on_detect=on_tag_detect, on_progress=on_scan_progress, on_complete=on_scan_complete)

def read_quiet(reader):
    return reader.read_command()

# ─────────────────────────────────────────────
# PRINT HELPERS
# ─────────────────────────────────────────────
def print_rules(rules, editing):
    print("  +---- Rules --------------------------------")
    has_any = False
    for trig in TRIGGER_ORDER:
        marker = " *" if trig == editing else ""
        if trig in rules and len(rules[trig]) > 0:
            print("  | %s -> [%s]%s" % (trig, chain_to_str(rules[trig]), marker))
            has_any = True
        elif trig == editing:
            print("  | %s -> (awaiting actions)%s" % (trig, marker))

    if not has_any and not editing:
        print("  | (empty -- tap a trigger tag)")
    print("  +----------------------------------------")


# ─────────────────────────────────────────────
# GAME LAUNCH (NFC + ESP-NOW force-switch)
# ─────────────────────────────────────────────
class _StartGameCapture:
    """Wrap enow so in-game start_game polls capture the target game name."""

    def __init__(self, enow):
        self._enow = enow
        self.pending_name = None

    def poll(self, timeout_ms=0):
        mt, data, mac = self._enow.poll(timeout_ms)
        if mt == "start_game":
            self.pending_name = data.get("name") if isinstance(data, dict) else None
        elif mt == "code_push":
            _queue_push(data)
            return "stop", data, mac            # end the game; idle loop pulls
        elif mt == "set_config":
            _set_config(self._enow, data, mac)
            return None, None, None
        elif mt == "raw" and _pair_ctl is not None and isinstance(data, dict):
            r = _pair_ctl.on_msg(data, mac)
            if r == "who":
                return None, None, None
            if r == "release":
                return "stop", data, mac     # pw_release_all ends the game
        return mt, data, mac

    def __getattr__(self, attr):
        return getattr(self._enow, attr)


def _load_play(name):
    """Compile a game's module on demand and return its play(). Raises on
    failure -- caller (_launch_game) turns that into the loud failure path.

    Shows the game's GAME_ICON, if it has one (built-ins only), while the
    (blocking) import/compile runs, so a tap gets an immediate response even
    before the module's own entry fanfare. Pulled games show nothing. No
    animation here by design -- Phase 3 measures per-game import time before
    deciding whether one is warranted.
    """
    mod_name = game_module(name)
    # Only built-ins have an icon. A pulled game used to get a white music
    # note here, which testers read as the game itself; show nothing instead.
    icon = GAME_ICON.get(name)
    if icon is not None:
        leds.show_shape(icon[0], icon[1])
    else:
        leds.off()
    memprobe.probe("pre-import:%s" % name)   # BENCH
    tok = memprobe.mark()                    # BENCH
    mod = __import__(mod_name)
    memprobe.span("import:%s" % name, tok)   # BENCH
    return getattr(mod, "play")


def _splat_limits(name):
    """(SPLATS_MIN, SPLATS_MAX, SPLAT_HOST, PLAYERS_MIN) if the loaded game
    module declares a lobby game, else None. Raises ValueError for an
    invalid declaration."""
    # A lobby with Splats is a Splat host game: SPLAT_HOST = True and
    # SPLATS_MIN 1..4 (pairing.HOST_MAX_SPLATS). A lobby without Splats
    # declares PLAYERS_MIN alone: (None, None, False, PLAYERS_MIN).
    mod = sys.modules[game_module(name)]
    lo = getattr(mod, "SPLATS_MIN", None)
    hi = getattr(mod, "SPLATS_MAX", None)
    host = getattr(mod, "SPLAT_HOST", False) is True
    pmin = getattr(mod, "PLAYERS_MIN", None)
    if pmin is not None and (not isinstance(pmin, int) or isinstance(pmin, bool) or pmin < 1):
        raise ValueError("%s: PLAYERS_MIN=%r (need int >= 1)" % (name, pmin))
    if not host:
        if lo is not None or hi is not None:
            raise ValueError("%s: SPLATS_MIN/SPLATS_MAX need SPLAT_HOST = True" % name)
        if pmin is None:
            return None
        return None, None, False, pmin
    if (not isinstance(lo, int) or isinstance(lo, bool) or lo < 1 or lo > 4
            or (hi is not None and (not isinstance(hi, int) or isinstance(hi, bool)
                                    or hi < lo or hi > 4))):
        raise ValueError("%s: SPLATS_MIN=%r SPLATS_MAX=%r (int 1..4)" % (name, lo, hi))
    return lo, hi, True, 1 if pmin is None else pmin


def _splats_local(name):
    """SPLATS_LOCAL (1 or 2) if the loaded game drives its own paired Splats
    without a lobby, else None. Raises ValueError for an invalid value or a
    mix with SPLATS_MIN / SPLAT_HOST."""
    mod = sys.modules[game_module(name)]
    n = getattr(mod, "SPLATS_LOCAL", None)
    if n is None:
        return None
    if (not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > 2
            or getattr(mod, "SPLATS_MIN", None) is not None
            or getattr(mod, "PLAYERS_MIN", None) is not None
            or getattr(mod, "SPLAT_HOST", False) is True):
        raise ValueError("%s: SPLATS_LOCAL=%r (int 1..2, alone)"
                         % (name, n))
    return n


def _unload_game(name):
    """Drop a finished game's module so the next one starts from a
    cleaner heap rather than stacking on top of it.

    Reclaims the module's globals dict, its function objects/bytecode,
    and its non-interned constants. Does NOT reclaim interned strings --
    MicroPython interns every identifier and string literal into a qstr
    pool that is never freed short of a reset, so each *distinct* game
    loaded in one boot leaves a small permanent residual behind. See
    import_bench.py's bench_unload_cycle() for the measured size of that
    residual. Safe only because no game may hold a callback or retained
    reference into itself -- see rule 6 in "ADDING A NEW GAME" above.
    """
    mod_name = game_module(name)
    if mod_name and mod_name in sys.modules:
        del sys.modules[mod_name]
    gc.collect()


UNLOAD_AFTER_GAME = True  # bench toggle -- see the post-unload probe


def _too_few_splats(name, need, have):
    """A solo game with fewer Splats connected than SPLATS_LOCAL: the needed
    count in amber, three times with the reject sound, so it reads apart
    from the load-failure X."""
    from leds import SHAPE_1, SHAPE_2
    print("  [FAIL] %s needs %d Splat(s), %d connected" % (name, need, have))
    _emit({"type": "error", "where": "game_load", "slug": name,
           "err": "needs %d Splat(s), %d connected" % (need, have)})
    shape = SHAPE_1 if need == 1 else SHAPE_2
    for _ in range(3):
        leds.show_shape(shape, AMBER)
        buz.reject()
        time.sleep_ms(400)
        leds.off()
        time.sleep_ms(150)
    _unload_game(name)


def _game_load_failed(name, exc):
    """Loud, unmissable, non-fatal. Wand returns to idle and stays usable.

    Deliberately not boot_stage_fail(): that writes one pixel on the numbered
    boot ladder and belongs to the boot sequence. A mid-session load failure
    has no stage number and must read from across a room, so it clears the
    whole matrix (show_shape does this) and repeats -- three flashes with a
    two-tone beep, distinct from the single-X-plus-descending-beeps used for
    a *pull* failure in _pull_fail(), so field triage without a serial
    cable can tell "pull failed" from "game wouldn't load".
    """
    print("  [FAIL] game load: %s (module %s)"
          % (name, game_module(name)))
    sys.print_exception(exc)
    _emit({"type": "error", "where": "game_load", "slug": name, "err": str(exc)})
    memprobe.probe("load-fail:%s" % name)   # BENCH
    memprobe.frag("load-fail:%s" % name)    # BENCH
    for _ in range(3):
        leds.show_shape(SHAPE_X, RED)
        buz.beep(300, 180)
        time.sleep_ms(80)
        leds.off()
        buz.beep(200, 180)
        time.sleep_ms(80)
    leds.show_shape(SHAPE_X, RED)
    time.sleep_ms(700)
    leds.off()
    # A partial success (module compiled, no play()) can leave a stub
    # entry in sys.modules; clear it so the next tap recompiles cleanly
    # instead of reusing a module that will fail the same way silently.
    _unload_game(name)


def _is_arity_error(e):
    """True if this TypeError is "wrong number of arguments", not a fault
    from inside the game. MicroPython words it distinctively."""
    msg = str(e)
    return ("positional argument" in msg
            or ("argument" in msg and "given" in msg))


def _start_play(play_func, name, nfc, leds, buz, accel, i2c, wrapper, batt_ref, net=None):
    """Call a game's play(), tolerating the older six- and seven-parameter
    signatures.

    batt became a real seventh parameter long after games had been written
    and pulled against six, and net an eighth for lobby games. Those games
    are still on flash and still on the Box. Refusing to run them would make
    every game a teacher generated before the change dead on this wand, which
    is a worse outcome than calling them the way they were written. net is
    None for a game that is not a lobby game.

    Where the port exposes __code__.co_argcount the arity is read outright
    and the right call is made first time. Where it does not, the eight-arg
    call is tried and an arity TypeError falls back to seven, then six -- the
    game has not started at that point, because Python raises on arity before
    entering the function.
    """
    args = (nfc, leds, buz, accel, i2c, wrapper, batt_ref, net)
    code = getattr(play_func, "__code__", None)
    n = getattr(code, "co_argcount", None) if code is not None else None
    if n is not None:
        return play_func(*args[:n]) if n < len(args) else play_func(*args)
    for k in (8, 7, 6):
        try:
            return play_func(*args[:k])
        except TypeError as e:
            if not _is_arity_error(e) or k == 6:
                raise
            print("  %s does not take %d arguments; trying %d" % (name, k, k - 1))


def _enter_lobby(name, limits, enow, nfc, leds, buz):
    # Lobby for a lobby game. Returns a lobby_game.Net in its game phase, or None
    # (cancelled, left or lost), after giving feedback.
    import lobby_game
    from espnow_manager import get_own_mac
    net = lobby_game.enter(enow, name, limits[0], limits[1], _pair_ctl, get_own_mac(),
                      nfc, leds, buz, lambda: btn.value() == 0,
                      limits[2], limits[2] and _ROLE == "splat_host", limits[3])
    if net is None and lobby_game.pair_card:
        card, lobby_game.pair_card = lobby_game.pair_card, None
        leds.off()
        _pair_card(card, enow)       # resets after a new pairing
        return None
    if net is None:
        if lobby_game.last_end in ("left", "external"):
            buz.stop()
        else:
            leds.show_shape(SHAPE_X, RED)
            buz.reject()
            time.sleep_ms(500)
        leds.off()
    return net


def _launch_game(name, nfc, leds, buz, accel, i2c, enow, batt_ref):
    """Run a game (and any chained force-switches), then give a paired
    wand's Splats their idle state back."""
    pled.game()
    try:
        _run_games(name, nfc, leds, buz, accel, i2c, enow, batt_ref)
    finally:
        if _pair_ctl is not None:
            _pair_ctl.after_game()


def _run_games(name, nfc, leds, buz, accel, i2c, enow, batt_ref):
    """Run a game and chain force-switches without returning to idle.
    Find Me (finddevice) interrupting a game relaunches that game after it."""
    global _RUNNING
    resume = None
    while is_game(name):
        try:
            play_func = _load_play(name)
        except Exception as e:
            _game_load_failed(name, e)
            return
        wrapper = _StartGameCapture(enow)
        net = None
        splats = None
        try:
            limits = _splat_limits(name)
            local = _splats_local(name)
        except ValueError as e:
            _game_load_failed(name, e)
            return
        if _ROLE == "splat_host" and (limits is None or not limits[2]):
            print("  Splat host: %s is not a Splat host game" % name)
            leds.show_shape(SHAPE_X, RED)
            buz.reject()
            time.sleep_ms(500)
            leds.off()
            play_func = None
            _unload_game(name)
            break
        if limits is not None:
            net = _enter_lobby(name, limits, wrapper, nfc, leds, buz)
        elif local is not None:
            splats = _pair_ctl.game_handle() if _pair_ctl is not None else None
            have = splats.count if splats is not None else 0
            if have < local:
                if splats is not None:
                    splats.close()
                _too_few_splats(name, local, have)
                return
        if limits is None or net is not None:
            _emit({"type": "game_start", "slug": name})
            enow.class_only = getattr(sys.modules[game_module(name)], "CLASS_ONLY", False) is True
            _RUNNING = name
            nfc_reader.on_splat = lambda a: _splat_join(enow, a)
            try:
                try:
                    _start_play(play_func, name, nfc, leds, buz, accel, i2c,
                                wrapper, batt_ref, net if net is not None else splats)
                except TypeError as e:
                    # A game that cannot even be CALLED is a load failure, not a
                    # reason to take the main loop down with it. Anything raised
                    # from inside a running game still propagates, as before.
                    if not _is_arity_error(e):
                        raise
                    _game_load_failed(name, e)
                    return
            finally:
                enow.class_only = False
                _RUNNING = None
                nfc_reader.on_splat = None
                if net is not None:
                    net.close()
                if splats is not None:
                    splats.close()
            _emit({"type": "game_end", "slug": name})
        next_name = wrapper.pending_name
        # Drop the reference before unloading -- play_func is what pins
        # the module in this frame; a chained force-switch must not
        # compile the next game on top of a still-referenced one.
        play_func = None
        wrapper = None
        memprobe.probe("post-game:%s" % name)      # BENCH
        if UNLOAD_AFTER_GAME:
            _unload_game(name)
        memprobe.probe("post-unload:%s" % name)    # BENCH
        if name == "finddevice":
            if next_name == "finddevice":
                next_name = None              # a repeat copy (the Dial sends 3)
            if not next_name:
                next_name = resume            # relaunch the interrupted game
            resume = None
        elif next_name == "finddevice":
            resume = name
        if not next_name or not is_game(next_name):
            break
        name = next_name


def _clear_rules_state(enow):
    """Teardown shared with broadcast stop and start_game dispatch."""
    if enow and enow.is_active:
        enow.send_stop_all_peers()
        enow.clear_peers()


# ─────────────────────────────────────────────
# CHECK BROADCAST (used in multiple places)
# ─────────────────────────────────────────────
def check_broadcast(enow, batt_ref, leds_ref, buz_ref):
    """
    Poll ESP-NOW for broadcast stop/battery/start_game.
    Returns "stop", "battery", ("start_game", name), or None.
    """
    msg_type, data, mac_str = enow.poll()
    if msg_type == "stop":
        return "stop"
    if msg_type == "battery":
        show_battery(batt_ref, leds_ref, buz_ref)
        return "battery"
    if msg_type == "start_game":
        name = data.get("name") if isinstance(data, dict) else None
        if is_game(name):
            return ("start_game", name)
        print("  ESP-NOW: ignoring unknown start_game name: %r" % name)
    if msg_type == "code_push":
        _queue_push(data)
        return "stop"                           # idle loop runs the pull
    if msg_type == "set_config":
        _set_config(enow, data, mac_str)
    if msg_type == "set_role" and isinstance(data, dict):
        import splat_host
        splat_host.set_role(data.get("role"))   # resets on a change
    if msg_type == "raw" and _pair_ctl is not None and isinstance(data, dict):
        _pair_ctl.on_msg(data, mac_str)
    return None


# ─────────────────────────────────────────────
# IDLE DISPLAY HELPER
# ─────────────────────────────────────────────
def show_idle(last_soc, idle_frame):
    """Show the correct idle display based on battery level."""
    pled.idle(last_soc)
    if last_soc <= 10:
        leds.idle_low_blink(idle_frame)
    else:
        leds.idle_default(last_soc)
    if _pair_ctl is not None:
        _pair_ctl.mark(leds)


# ─────────────────────────────────────────────
# EVENT LOOP (RUNNING)
# ─────────────────────────────────────────────
def run_event_loop(reader, rules, runner, accel_ref, enow=None, batt_ref=None):
    btn_was_down = (btn.value() == 0)
    if accel_ref and "whenshake" in rules:
        accel_ref.clear_wake()

    nfc_cnt = 0
    espnow_cnt = 0

    print("  Event loop active:")
    for trig in sorted(rules.keys()):
        if len(rules[trig]) > 0:
            print("    %s -> [%s]" % (trig, chain_to_str(rules[trig])))

    while True:
        fired = None
        btn_down = (btn.value() == 0)

        if btn_down and not btn_was_down:
            time.sleep_ms(30)
            if btn.value() == 0:
                if "buttondown" in rules and len(rules["buttondown"]) > 0:
                    fired = "buttondown"
        elif not btn_down and btn_was_down:
            time.sleep_ms(30)
            if btn.value() == 1:
                if "buttonup" in rules and len(rules["buttonup"]) > 0:
                    fired = "buttonup"
        btn_was_down = btn_down

        if fired is None and accel_ref and "whenshake" in rules and len(rules["whenshake"]) > 0:
            if int1_pin.value() == 1:
                accel_ref.clear_wake(); time.sleep_ms(100); accel_ref.clear_wake()
                fired = "whenshake"

        if fired:
            chain = rules[fired]
            print("  * %s -> [%s]" % (fired, chain_to_str(chain)))
            runner.run_chain(chain)

        # ESP-NOW broadcast check
        if enow and enow.is_active:
            espnow_cnt += 1
            if espnow_cnt >= 5:
                espnow_cnt = 0
                result = check_broadcast(enow, batt_ref, leds, buz)
                if result == "stop":
                    return None
                if isinstance(result, tuple) and result[0] == "start_game":
                    return result[1]
                if result == "battery":
                    leds.show_running(rules)

        nfc_cnt += 1
        if nfc_cnt >= 15:
            nfc_cnt = 0
            try:
                cmd, _ = read_quiet(reader)
                if cmd == "stop":
                    return
            except Exception:
                pass

        time.sleep_ms(20)


# Seconds of countdown before main() takes the board, so a Ctrl-C can land
# and leave you at the REPL. Short: with stdin drained (lib/stdin_drain.py)
# the main loop answers Ctrl-C too, so this is only a backstop. Was 30 from
# 2026-11-12 until the drain fix; 2 since 2026-11-17.
GRACE_S = 2


def _boot_grace():
    if GRACE_S <= 0:
        return
    print("# booting -- Ctrl-C within %ds to stay at the REPL" % GRACE_S)
    # Drain stdin here too: on the bench a full stdin survived a reset by
    # port reopen (not a power-off), which would hide this countdown's
    # Ctrl-C. Why it survives is not known (see the comment above
    # WAND_VERSION and the stdin-full known-issue note).
    import stdin_drain
    drain = stdin_drain.Drainer()
    for remaining in range(GRACE_S, 0, -1):
        print("# %d..." % remaining)
        for _q in range(4):
            drain.drain()
            time.sleep_ms(250)


# ─────────────────────────────────────────────
# CODE PULL DISPLAY
# ─────────────────────────────────────────────
def _pull_fail(shape, color, sound="error"):
    """Show one failure glyph, play `sound`, and go dark.

    red wifi bars = no host answered, orange = host has no such game,
    amber = host busy, red X = transfer itself broke.
    """
    leds.show_shape(shape, color)
    buz.play(sound)
    time.sleep_ms(900)
    leds.off()


def _pull_progress(received, total):
    """Light the matrix left-to-right as bytes land.

    Palette colors only: every write is scaled by brightness.MULTIPLIER
    (0.05 indoors), so a raw dim tuple like (0, 20, 40) would arrive as
    (0, 1, 2) -- invisible.
    """
    pled.flicker()
    pct = (received / total) if total else 0
    lit = max(1, int(pct * leds.num))
    for i in range(leds.num):
        leds.np[i] = CYAN if i < lit else BLUE_DIM
    leds.np.write()


# ─────────────────────────────────────────────
# ESP-NOW CODE PULL — getcode over the radio already up, no reset
# ─────────────────────────────────────────────
def _espnow_pull_and_launch(enow, slug, host_id, nfc, accel, i2c, batt, replace=""):
    """Receive a game from the Box/Dial over ESP-NOW (lib/espnow_code.py),
    then launch it. On failure the old copy stays and the wand returns to
    idle with the pull-failure display."""
    import espnow_code
    print("# getcode (slug=%r host=%r) via espnow" % (slug, host_id))
    if slug:
        _unload_game(slug)
    gc.collect()
    leds.fill(BLUE_DIM)
    buz.start()
    ok = espnow_code.receive(enow, slug=slug, hubtype=HUB_TYPE,
                             on_progress=_pull_progress, verbose=True,
                             host_id=host_id)
    stats = espnow_code.LAST_STATS or {}
    _emit({"type": "pull", "slug": slug or "", "host": host_id or "",
           "result": str(ok), "why": stats.get("why"),
           "bytes": stats.get("bytes"), "total_ms": stats.get("total_ms")})
    if ok == 'nohost':
        _pull_fail(SHAPE_WIFI_2, RED)
    elif ok == 'norequest':
        _pull_fail(SHAPE_WIFI_2, ORANGE, sound="reject")
    elif ok == 'busy':
        _pull_fail(SHAPE_WIFI_2, AMBER)
    elif ok is not True:
        _pull_fail(SHAPE_X, RED)
    else:
        leds.show_shape(SHAPE_CHECK, GREEN)
        buz.success()
        time.sleep_ms(600)
        name = stats.get("name") or slug
        import game_slots
        for old in game_slots.record(name, replace):
            _unload_game(old)
        _unload_game(name)
        _launch_game(name, nfc, leds, buz, accel, i2c, enow, batt)


# ─────────────────────────────────────────────
# SPLAT PAIRING (boot)
# ─────────────────────────────────────────────
# Both functions run from main() after enow.init(). Nothing here may be
# called, and no pairing module imported, ahead of the radio claim.
_PAIRING_PATH = "/pairing.json"   # same file as lib/pairing.py PATH
_PAIR_BOOT_PATH = "/pair_boot"    # same file as lib/splatpair.py PAIR_BOOT_PATH
_pair_ctl = None                  # splatpair.SplatPairing for a paired wand
_ROLE_PATH = "/role.txt"          # same file as lib/pairing.py ROLE_PATH
_ROLE = ""                        # "splat_host" or "" (read after the radio is up)
_pending_push = None              # (slug, host, replace) from a Dial code_push
_RUNNING = None                   # slug of the game running now, for status_report "r"


def _status_extra():
    """status_report fields beyond battery/rssi/kind (message-format.md)."""
    import game_slots
    import device_cfg
    d = game_slots.report(_ROLE)
    d.update(device_cfg.status())
    if _RUNNING:
        d["r"] = _RUNNING
    d["v"] = WAND_VERSION
    return d


def _set_config(enow, data, mac):
    """set_config from the claiming controller: applied only if its cls is
    ours (device_cfg), then one status_report so the app sees the change."""
    import device_cfg
    import leds as leds_mod
    if device_cfg.set_config(data, lambda v: hasattr(leds_mod, "SHAPE_" + v)):
        enow.broadcast_status_report(enow._read_battery_for_report(), enow.get_rssi(mac))
    else:
        print("  set_config refused: %r" % (data,))


def _splat_join(enow, addr):
    """A Splat sticker was read: tell the companion holding that Splat to
    take this wand's class and join the running game (3 copies)."""
    import device_cfg
    msg = {"type": "splat_join", "s": addr, "name": _RUNNING}
    c = device_cfg.get("cls")
    if c:
        msg["cls"] = c
    for i in range(3):
        if i:
            time.sleep_ms(60)
        enow.broadcast(msg)


def _queue_push(data):
    """Record a Dial code_push; the idle loop runs it as a getcode pull."""
    global _pending_push
    _pending_push = (data.get("slug") or "", data.get("host") or "",
                     data.get("replace") or "")


def _read_pairing():
    # Inline read: lib/pairing.py is not imported on an unpaired boot.
    # Only the reset that follows a Splat card tap keeps the pairing
    # (splatpair.PAIR_BOOT_PATH); every other boot clears it, so BLE stays
    # off until a Splat card is tapped.
    try:
        os.stat(_PAIRING_PATH)
    except OSError:
        return []
    try:
        os.remove(_PAIR_BOOT_PATH)
    except OSError:
        if _ROLE == "splat_host":
            with open(_PAIRING_PATH) as f:     # a Splat host keeps its Splats
                return [m for m in json.load(f)["splats"] if isinstance(m, str)]
        os.remove(_PAIRING_PATH)
        print("  Pairing cleared (no Splat card tap before this boot)")
        return []
    with open(_PAIRING_PATH) as f:
        items = json.load(f)["splats"]
    return [m for m in items if isinstance(m, str)]


def _boot_pairing(enow):
    global _pair_ctl
    try:
        macs = _read_pairing()
        if not macs:
            return
        import ubluetooth
        ubluetooth.BLE().active(True)
        import splatpair
        _pair_ctl = splatpair.SplatPairing(macs, enow, leds, buz, motor=motor)
        print("  Splat pairing: %d Splat(s) %s" % (_pair_ctl.count, _pair_ctl.macs))
    except Exception as e:
        print("  [WARN] Splat pairing unavailable, booting unpaired:")
        sys.print_exception(e)
        _emit({"type": "error", "where": "pairing", "err": str(e)})
        _pair_ctl = None
        try:
            os.stat(_PAIRING_PATH)
        except OSError:
            pass        # nothing on flash to clear
        else:
            os.remove(_PAIRING_PATH)
        _boot_warn()
        _stage("boot_stage_ok", 0, row_colors=[OFF, OFF, AMBER, GREEN if enow.is_active else AMBER])


def _pair_card(cmd, enow):
    # A Splat card or the unpair card, idle loop only. An unpaired wand
    # builds a controller without a hub; adding a pairing resets the wand.
    global _pair_ctl
    import splatpair
    if _pair_ctl is None:
        _pair_ctl = splatpair.SplatPairing([], enow, leds, buz, motor=motor)
    if _pair_ctl.on_card(cmd) == "reset":
        time.sleep_ms(300)           # let the confirm tone finish
        machine.reset()


_boot_clean = True


def _stage(name, *args, **kwargs):
    # Boot-stage LED call, debug boot only.
    if DEBUG_BOOT:
        getattr(leds, name)(*args, **kwargs)


def _boot_warn(stage=None):
    global _boot_clean
    _boot_clean = False
    if stage is not None:
        _stage("boot_stage_warn", stage)


def _forget_boot_ok():
    try:
        os.remove(BOOT_OK_PATH)
    except OSError:
        pass


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def _boot():
    """Bring up every device. Returns (enow, batt, nfc, accel, accel_ok,
    last_soc); nfc is None after a fatal NFC failure.

    DEBUG_BOOT adds the boot-stage LEDs, memory probes and a 1.5 s hold on
    the result bar. Any warning or failure removes /boot_ok so the next boot
    is a debug boot; a clean debug boot writes it."""
    t0 = time.ticks_ms()
    if DEBUG_BOOT:
        memprobe.probe("main-entry")  # BENCH
    print("\n" + "=" * 50)
    print("  PlaygroundV5 -- Multi-Trigger Event Engine")
    print("  Hub type: %s" % HUB_TYPE)
    print("  Boot: %s" % ("debug" if DEBUG_BOOT else "fast"))
    print("=" * 50)

    # LED 0 green: main() was reached and imports succeeded. If an import
    # fails before main() runs, LED 0 stays dim white (debug boot only).
    _stage("boot_stage_ok", 0)

    # ── ESP-NOW init — radio-first, ahead of every other boot stage ──
    # esp_wifi_init()/esp_wifi_start() need tens of KB of *contiguous*
    # internal IDF heap, and MicroPython's GC heap is carved out of that same
    # IDF heap in splits that are never returned, so WiFi asks first. See
    # docs_and_design/old/2026-09-01-wifi-handoff-diagnosis.md.
    # Reports into stage 0's data row (rightmost cell); non-fatal.
    enow = ESPNowManager()
    if DEBUG_BOOT:
        memprobe.probe("pre-enow"); memprobe.frag("pre-enow")  # BENCH
    try:
        enow.init()
        _stage("boot_stage_ok", 0, row_colors=[OFF, OFF, OFF, GREEN])
    except Exception as e:
        print("  [WARN] ESP-NOW:"); sys.print_exception(e)
        _boot_warn()
        _stage("boot_stage_ok", 0, row_colors=[OFF, OFF, OFF, AMBER])
    if DEBUG_BOOT:
        memprobe.probe("post-enow")  # BENCH

    # ── Role, then Splat pairing: BLE comes up only for a paired wand, after
    # the radio has claimed its memory. ──
    global _ROLE
    try:
        with open(_ROLE_PATH) as f:
            _ROLE = f.read().strip()
    except OSError:
        _ROLE = ""
    import game_slots    # after the radio claim; adds role and slots to status_report
    import device_cfg    # after the radio claim: classroom and ID (/device.json)
    enow.cls = device_cfg.get("cls")
    enow.status_extra = _status_extra
    _boot_pairing(enow)
    if DEBUG_BOOT:
        memprobe.probe("post-ble")  # BENCH

    # ── Stage 1: Brightness calibration (OPT3002) ──
    # Fast boot starts the first conversion here and reads it after the
    # other stages, instead of waiting 120 ms and taking three samples.
    _stage("boot_stage_start", 1)
    light = None
    light_t0 = 0
    try:
        from opt3002 import OPT3002
        light = OPT3002(i2c)
        light.init(wait=DEBUG_BOOT)
        light_t0 = time.ticks_ms()
    except Exception as e:
        print("  [WARN] OPT3002: %s — brightness x1.00" % e)
        light = None
        _boot_warn(1)
    if DEBUG_BOOT and light is not None:
        _calibrate_light(light, brightness.CAL_SAMPLES)

    # ── Stage 2: Battery gauge (MAX17048) ──
    _stage("boot_stage_start", 2)
    batt = None
    last_soc = 100
    try:
        batt = MAX17048(i2c)
        v, s = batt.read_all()
        last_soc = max(0, min(100, int(s)))
        print("  Battery: %.2fV, %.1f%%" % (v, s))
        # 1-4 LED bar in battery_color proportional to SOC.
        lit = max(1, round(last_soc / 100 * 4))
        batt_col = battery_color(last_soc)
        row = [batt_col if i < lit else OFF for i in range(4)]
        _stage("boot_stage_ok", 2, row_colors=row, row_flash=5 if last_soc <= 10 else 0)
    except Exception as e:
        print("  [WARN] Battery:"); sys.print_exception(e)
        _boot_warn(2)

    if batt is not None:
        enow.set_status_provider(lambda b=batt: int(b.soc), kind=HUB_TYPE)
    else:
        enow.set_status_provider(lambda: None, kind=HUB_TYPE)

    # ── Stage 3: NFC init (fatal on failure) ──
    _stage("boot_stage_start", 3)
    nfc = PN532(i2c, NFC_ADDR)
    try:
        ic, ver, rev = nfc.begin()
        print("  PN532 firmware %d.%d (IC 0x%02X) -- NFC ready" % (ver, rev, ic))
        _stage("boot_stage_ok", 3)
    except Exception as e:
        print("  [FAIL] NFC:"); sys.print_exception(e)
        _forget_boot_ok()
        if not DEBUG_BOOT:
            # The debug boot shows which stage failed.
            machine.reset()
        leds.boot_stage_fail(3)
        return enow, batt, None, None, False, last_soc

    # ── Stage 4: Accelerometer ──
    _stage("boot_stage_start", 4)
    accel = None
    accel_ok = False
    try:
        accel = LIS2DW12(i2c)
        accel.init(fs_range=RANGE_4G)
        accel_ok = True
        print("  Accelerometer OK")
        _stage("boot_stage_ok", 4)
    except Exception as e:
        print("  [WARN] Accel:"); sys.print_exception(e)
        _boot_warn(4)

    # Wake-up interrupt failing disables sleep-on-movement: stage 4 amber.
    if accel_ok:
        try:
            accel.enable_wake_int1(threshold=8)
            print("  Accel wake-up (INT1) armed")
        except Exception as e:
            print("  [WARN] Accel wake:"); sys.print_exception(e)
            accel_ok = False
            _boot_warn(4)

    if not DEBUG_BOOT and light is not None:
        # The first 100 ms conversion must have finished; before that the
        # result register reads 0 lux.
        left = 120 - time.ticks_diff(time.ticks_ms(), light_t0)
        if left > 0:
            time.sleep_ms(left)
        _calibrate_light(light, 1)
    if light is not None:
        try:
            light.shutdown()
        except Exception:
            pass

    if _boot_clean:
        print("  Boot complete — all systems OK (%d ms)" % time.ticks_diff(time.ticks_ms(), t0))
        if DEBUG_BOOT:
            try:
                with open(BOOT_OK_PATH, "w") as f:
                    f.write("1")
            except OSError:
                pass
    else:
        print("  Boot complete with warnings (%d ms); next boot is a debug boot"
              % time.ticks_diff(time.ticks_ms(), t0))
        _forget_boot_ok()
    if DEBUG_BOOT:
        memprobe.probe("boot-complete")  # BENCH
    # Volunteered once per boot, same rule as the Box's identity (bbox_server.py
    # _identity_payload docstring): a host that attaches later never sees it,
    # so `heartbeat` below is what actually proves the link is alive.
    _emit({
        "type": "identity", "device": "wand", "version": WAND_VERSION,
        "hub": HUB_TYPE, "games": sorted(list(GAME_MODULES.keys()) + game_store.slugs()),
    })
    if DEBUG_BOOT:
        time.sleep_ms(1500)  # hold boot bar so it can be read before idle takes over
        leds.off()
        time.sleep_ms(100)
    else:
        leds.off()
    return enow, batt, nfc, accel, accel_ok, last_soc


def _calibrate_light(light, samples):
    m, lux = brightness.calibrate(light, samples, brightness.CAL_DELAY_MS if samples > 1 else 0)
    if lux is None:
        print("  Light: sensor reads failed, brightness x%.2f" % m)
        _boot_warn(1)
        return
    print("  Light: %.0f lux -> brightness x%.2f" % (lux, m))
    # 1-4 LED bar in WHITE for the ambient light level.
    if lux < 200:    lit = 1   # very dim indoor
    elif lux < 600:  lit = 2   # typical indoor
    elif lux < 8000: lit = 3   # bright indoor / overcast outdoor
    else:            lit = 4   # outdoor / direct light
    _stage("boot_stage_ok", 1, row_colors=[WHITE if i < lit else OFF for i in range(4)])


def _nfc_wake(nfc):
    # The first transfer to a powered-down PN532 wakes it and may fail.
    for _ in range(3):
        try:
            nfc.begin()
            return
        except Exception as ex:
            err = ex
            time.sleep_ms(20)
    print("  NFC wake error: %s" % str(err))


def _read_soc(batt, last_soc):
    if batt:
        try:
            _, s = batt.read_all()
            return max(0, min(100, int(s)))
        except Exception:
            pass
    return last_soc


def main():
    global _pending_push
    _boot_grace()
    try:
        enow, batt, nfc, accel, accel_ok, last_soc = _boot()
    except Exception:
        _forget_boot_ok()
        raise
    pled.start()

    # Stdin drain (see the comment above WAND_VERSION). Set up here, after
    # the radio is up, so nothing is allocated for it at import.
    import stdin_drain
    drain = stdin_drain.Drainer()

    if nfc is None:
        pled.boot_fail()
        return
    reader = NfcReader(nfc, ALL_COMMANDS, prefixes=BROADCAST)
    runner = ActionRunner(leds, buz)

    # ── State ──
    rules = {}
    editing = None
    pending_combinator = None
    last_uid = None

    # ── Idle / NFC sleep state ──
    last_activity_ms = time.ticks_ms()
    nfc_sleeping = False
    idle_frame = 0
    last_soc_ms = time.ticks_ms()

    # ── Heartbeat ──
    # Idle-loop only, same as the Box's SERVE-blocks-heartbeat behaviour
    # (bbox_server.py HEARTBEAT_MS) -- a running game blocks this loop for
    # its whole duration, so silence here does not by itself mean "gone",
    # and the app already models that with a longer silence limit.
    HEARTBEAT_MS = 5000
    last_heartbeat_ms = time.ticks_ms()

    # ── Auto-launch a just-pushed game ──
    # ChatBroadcast's direct USB push (wandGameInstaller.js) writes the game,
    # calls game_store.set_last_pulled() and soft-resets. take_last_pulled()
    # clears the marker as it reads, so this fires once.
    _just_pulled = game_store.take_last_pulled()
    if _just_pulled:
        print("  Launching just-pulled game: %s" % _just_pulled)
        try:
            _launch_game(_just_pulled, nfc, leds, buz, accel, i2c, enow, batt)
        except Exception as e:
            _game_load_failed(_just_pulled, e)
        last_activity_ms = time.ticks_ms()
        last_uid = None

    if _ROLE == "splat_host":
        import splat_host
        splat_host.run(enow, nfc, leds, buz, lambda: _pair_ctl,
                       lambda t: _pair_card(t, enow),
                       lambda n: _launch_game(n, nfc, leds, buz, accel, i2c, enow, batt),
                       lambda sl, h, r="": _espnow_pull_and_launch(enow, sl, h, nfc, accel, i2c, batt, r),
                       is_game, lambda: btn.value() == 0)

    show_idle(last_soc, 0)
    print("\n  Tap a TRIGGER tag to start programming\n")

    while True:
        # Checked every iteration, ahead of the try block below, because
        # several branches inside it `continue` past the loop's tail
        # sleep_ms(1) -- a check placed there would miss them and stall
        # the heartbeat for however long those branches keep recurring.
        if time.ticks_diff(time.ticks_ms(), last_heartbeat_ms) >= HEARTBEAT_MS:
            last_heartbeat_ms = time.ticks_ms()
            _emit({"type": "heartbeat", "up": last_heartbeat_ms})
        try:
            # Inside the try, ahead of every `continue`, so both the awake and
            # the sleep paths run it, and a Ctrl-C it uncovers reaches the
            # `except KeyboardInterrupt` below.
            drain.tick()

            # ── DIAL CODE PUSH ── same path as a getcode card tap.
            if _pending_push is not None:
                wanted, wanted_host, wanted_replace = _pending_push
                _pending_push = None
                _clear_rules_state(enow)
                rules = {}; editing = None; pending_combinator = None
                buz.stop()
                if nfc_sleeping:
                    _nfc_wake(nfc)
                nfc_sleeping = False
                _espnow_pull_and_launch(enow, wanted, wanted_host, nfc, accel, i2c, batt,
                                        wanted_replace)
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                show_idle(last_soc, 0)
                last_uid = None
                continue

            if _pair_ctl is not None:
                for _i, _ev in _pair_ctl.poll():
                    if _ev == "press":
                        _pair_ctl.on_press(_i)
                        motor.value(1); time.sleep_ms(80); motor.value(0)
                        if not nfc_sleeping:
                            show_idle(last_soc, 0)
                _pair_ctl.refresh_glow()

            # ─────────────────────────────────────
            # NFC SLEEPING — minimal power mode
            # ─────────────────────────────────────
            if nfc_sleeping:
                if time.ticks_diff(time.ticks_ms(), last_soc_ms) > SOC_REFRESH_MS:
                    last_soc_ms = time.ticks_ms()
                    last_soc = _read_soc(batt, last_soc)
                    pled.asleep(last_soc)

                # Check ESP-NOW broadcasts while sleeping
                result = check_broadcast(enow, batt, leds, buz)
                if result is not None:
                    _nfc_wake(nfc)
                if result == "stop":
                    _clear_rules_state(enow)
                    rules = {}; editing = None; pending_combinator = None
                    buz.stop()
                    nfc_sleeping = False
                    last_activity_ms = time.ticks_ms()
                    idle_frame = 0
                    show_idle(last_soc, 0)
                    print("  Reset via broadcast")
                elif isinstance(result, tuple) and result[0] == "start_game":
                    _, name = result
                    _clear_rules_state(enow)
                    rules = {}; editing = None; pending_combinator = None
                    buz.stop()
                    nfc_sleeping = False
                    leds.off()
                    _launch_game(name, nfc, leds, buz, accel, i2c, enow, batt)
                    last_activity_ms = time.ticks_ms()
                    idle_frame = 0
                    show_idle(last_soc, 0)
                    last_uid = None
                elif result == "battery":
                    last_activity_ms = time.ticks_ms()
                    nfc_sleeping = False

                # Check accelerometer or button for wake
                wake = False
                if btn.value() == 0:
                    wake = True
                elif accel_ok:
                    try:
                        x, y, z = accel.read()
                        mag = abs(x) + abs(y) + abs(z)
                        # At rest mag ≈ 1.0g; movement pushes it above 1.4
                        if mag > 1.4:
                            wake = True
                    except Exception:
                        pass

                if wake:
                    print("  Movement detected — waking NFC")
                    _nfc_wake(nfc)
                    nfc_sleeping = False
                    last_activity_ms = time.ticks_ms()
                    idle_frame = 0
                    last_soc = _read_soc(batt, last_soc)
                    last_soc_ms = time.ticks_ms()
                    show_idle(last_soc, 0)

                time.sleep_ms(100)
                continue

            # ─────────────────────────────────────
            # NORMAL NFC POLLING
            # ─────────────────────────────────────
            held = _pair_ctl is not None and _pair_ctl.count > 0
            uid_peek, sak_peek = reader.detect_tag(_pair_ctl.detect_ms if held else 250)

            if uid_peek is None:
                if last_uid is not None:
                    last_uid = None

                # Check broadcast while idle
                result = check_broadcast(enow, batt, leds, buz)
                if result == "stop":
                    _clear_rules_state(enow)
                    rules = {}; editing = None; pending_combinator = None
                    buz.stop()
                    last_activity_ms = time.ticks_ms()
                    idle_frame = 0
                    show_idle(last_soc, 0)
                    print("  Reset via broadcast")
                elif isinstance(result, tuple) and result[0] == "start_game":
                    _, name = result
                    _clear_rules_state(enow)
                    rules = {}; editing = None; pending_combinator = None
                    buz.stop()
                    leds.off()
                    _launch_game(name, nfc, leds, buz, accel, i2c, enow, batt)
                    last_activity_ms = time.ticks_ms()
                    idle_frame = 0
                    show_idle(last_soc, 0)
                    last_uid = None
                elif result == "battery":
                    last_activity_ms = time.ticks_ms()

                if time.ticks_diff(time.ticks_ms(), last_soc_ms) > SOC_REFRESH_MS:
                    last_soc_ms = time.ticks_ms()
                    last_soc = _read_soc(batt, last_soc)

                # Idle display — battery-colored inner ring (static)
                idle_frame += 1
                show_idle(last_soc, idle_frame)

                # Check if we should sleep the NFC
                if accel_ok and time.ticks_diff(time.ticks_ms(), last_activity_ms) > NFC_SLEEP_MS:
                    nfc_sleeping = True
                    print("  NFC sleeping (30s idle) — move or press button to wake")
                    try:
                        nfc.power_down()
                    except Exception as ex:
                        print("  NFC power-down error: %s" % str(ex))
                    leds.off()
                    pled.asleep(last_soc)

                time.sleep_ms(_pair_ctl.idle_sleep_ms if held else 200)
                continue

            # ─────────────────────────────────────
            # TAG DETECTED — reset activity timer
            # ─────────────────────────────────────
            last_activity_ms = time.ticks_ms()
            idle_frame = 0

            if uid_peek == last_uid:
                time.sleep_ms(200); continue

            cmd, uid = read_with_feedback(reader)
            last_uid = uid
            if cmd is None:
                # A start card for a game this wand does not have.
                if is_valid_slug(reader.last_text):
                    _game_load_failed(reader.last_text, OSError("not installed"))
                time.sleep_ms(200); continue

            # ── SPLAT CARD / UNPAIR (idle loop only) ──
            if parse_splat_card(cmd):
                _splat_join(enow, parse_splat_card(cmd))
                buz.confirm()
                show_idle(last_soc, 0); continue
            if cmd == "unpair":
                _pair_card(cmd, enow)
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                show_idle(last_soc, 0); continue

            # ── BROADCAST BOX PULL ──
            # getcode:<slug>[@<host>] pulls over the ESP-NOW link already up.
            head, wanted, wanted_host = split_prefixed(cmd) if cmd else ("", "", "")
            if head == "getcode":
                _clear_rules_state(enow)
                rules = {}; editing = None; pending_combinator = None
                buz.stop()
                if enow.is_active:
                    _espnow_pull_and_launch(enow, wanted, wanted_host, nfc, accel, i2c, batt)
                else:
                    _pull_fail(SHAPE_WIFI_2, RED)
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                show_idle(last_soc, 0)
                last_uid = None
                continue

            # ── UTILITY ──
            if head == "claim" and wanted_host:
                import device_cfg
                device_cfg.claim(wanted_host)
                enow.cls = wanted_host
                print("  Claimed by controller %s" % wanted_host)
                leds.show_shape(SHAPE_CHECK, GREEN)
                buz.success()
                time.sleep_ms(600)
                show_idle(last_soc, 0); continue
            if cmd in ("splathost", "player"):
                import splat_host
                splat_host.set_role("splat_host" if cmd == "splathost" else "player")
                show_idle(last_soc, 0); continue
            if cmd == "battery":
                show_battery(batt, leds, buz)
                # Refresh SOC after battery display
                if batt:
                    try:
                        _, s = batt.read_all()
                        last_soc = max(0, min(100, int(s)))
                    except Exception:
                        pass
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                show_idle(last_soc, 0); continue

            # ── GAME DISPATCH ──
            if is_game(cmd):
                leds.off()
                _launch_game(cmd, nfc, leds, buz, accel, i2c, enow, batt)
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                show_idle(last_soc, 0); last_uid = None; continue

            # ── STOP ──
            if cmd == "stop":
                _clear_rules_state(enow)
                rules = {}; editing = None; pending_combinator = None
                buz.stop()
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                show_idle(last_soc, 0)
                print("  STOP — rules cleared")
                print_rules(rules, editing); continue

            # ── START (run mode) ──
            if cmd == "start":
                if not rules or all(len(v) == 0 for v in rules.values()):
                    buz.reject()
                    print("  Nothing to run")
                    show_idle(last_soc, 0); continue
                print("  ── RUNNING ──")
                leds.show_running(rules)
                buz.confirm()
                start_game_name = run_event_loop(reader, rules, runner, accel, enow, batt)
                print("  ── STOPPED ──")
                rules = {}; editing = None; pending_combinator = None
                last_activity_ms = time.ticks_ms()
                idle_frame = 0
                if start_game_name:
                    _clear_rules_state(enow)
                    buz.stop()
                    leds.off()
                    _launch_game(start_game_name, nfc, leds, buz, accel, i2c, enow, batt)
                    last_uid = None
                show_idle(last_soc, 0)
                print_rules(rules, editing); continue

            # ── COMBINATOR ──
            if cmd in COMBINATORS:
                if editing is None:
                    buz.reject()
                    print("  Combinator '%s' ignored — no active trigger" % cmd)
                else:
                    pending_combinator = cmd
                    print("  Combinator: %s (next action will %s)" % (cmd, "add to group" if cmd == "and" else "start new step"))
                    buz.tick()
                show_idle(last_soc, 0); continue

            # ── TRIGGER ──
            if cmd in FIXED_TRIGGERS:
                if cmd not in rules:
                    rules[cmd] = []
                editing = cmd
                pending_combinator = None
                print("  Editing trigger: %s" % cmd)
                leds.show_programming(rules, editing)
                print_rules(rules, editing); continue

            # ── ACTION ──
            # Chain shape contract: list[list[str]] — outer list is THEN-groups,
            # inner list is AND-group of simultaneous actions.
            # ActionRunner.run_chain expects: [["turnred", "note_a"], ["playnote"]]
            if cmd in ACTIONS or cmd in ANIMAL_SOUNDS:
                if editing is None:
                    editing = "buttondown"
                    if editing not in rules:
                        rules[editing] = []
                    print("  Auto-selected trigger: buttondown")

                chain = rules[editing]

                if pending_combinator == "and" and len(chain) > 0:
                    # Add to current AND group
                    last_group = chain[-1]
                    if isinstance(last_group, list):
                        last_group.append(cmd)
                    else:
                        # Defensive: fix up legacy bare-string entries
                        chain[-1] = [last_group, cmd]
                elif pending_combinator == "then" and len(chain) > 0:
                    chain.append([cmd])
                else:
                    rules[editing] = [[cmd]]

                pending_combinator = None

                # Preview the action
                runner.run_chain([[cmd]])

                leds.show_programming(rules, editing)
                print_rules(rules, editing); continue

            # Also where a game tag lands when this wand does not have that
            # game installed: game_module() returns None for it, so it is
            # simply a tag this wand does not know.
            if cmd in GAME_TAGS:
                _game_load_failed(cmd, OSError("not installed"))
                continue
            print("  Unknown command: %s" % cmd)
            buz.reject()
            time.sleep_ms(200)

        except KeyboardInterrupt:
            leds.off()
            print("\n  Exiting.")
            return
        except Exception as e:
            print("  [ERR] Main loop:"); sys.print_exception(e)
            _forget_boot_ok()   # next boot runs the full boot animation
            time.sleep_ms(500)
        time.sleep_ms(1)


main()

