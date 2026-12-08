"""
Icon Display — Broadcast 16x16 icon display
============================================
Board: Seeed XIAO ESP32-C6
Requires hubtype.txt containing: icon_display

Laid out like the wand's main.py (Wand Module/main.py) -- same sections, same
function names, same boot order and the same game contract -- so a fix or a
game moves between the two without translation. What differs is hardware:
a 16x16 panel instead of the 5x5 matrix, a WS1850S or PN532 reader, no buzzer, button,
accelerometer or battery, and a USB link for the icon editor.

Controls: stop, getcode:<slug>[@<host>], plus game tags (lib/display_tags.py);
          start_game may also be received over ESP-NOW
Station mode (lib/display_station.py): with no game running, obeys `show` and
          `dance` messages from any wand
"""

# Radio prewarm, before any other import (AGENTS.md: nothing may allocate
# before the radio claims its memory). ESPNowManager.init() in _boot() finds
# the radio active and keeps it. Same antenna as lib/espnow_manager.py
# (EXTERNAL_ANTENNA = False: onboard, GPIO14 = 0).
try:
    import network, espnow
    from machine import Pin
    Pin(3, Pin.OUT).value(0)
    import time
    time.sleep_ms(100)
    Pin(14, Pin.OUT).value(0)
    network.WLAN(network.STA_IF).active(True)
    _e = espnow.ESPNow()
    _e.active(True)
    del _e
except Exception as _err:
    print("  [WARN] radio prewarm failed; ESPNowManager.init() will retry:", _err)

import machine
import time
import sys
import gc
import os

from hubtype import HUB_TYPE, HUB_CONFIG
from espnow_manager import ESPNowManager
from nfc_reader import NfcReader, split_prefixed, is_valid_slug
from display_tags import GAME_TAGS, CONTROL_TAGS
import game_store
import memprobe  # BENCH: see lib/memprobe.py docstring

# Pulled games live in /games/<slug>.py, on sys.path so _load_play() imports
# them with the same bare __import__(name) as a built-in.
game_store.ensure_dir()
if game_store.GAMES_DIR not in sys.path:
    sys.path.append(game_store.GAMES_DIR)

# ─────────────────────────────────────────────
# GAME MODULES (lazy import on tap)
# ─────────────────────────────────────────────
# tag name -> module basename, compiled only when its tag is tapped or an
# ESP-NOW start_game names it. A game held resident at boot is heap the radio
# cannot have.
GAME_MODULES = {
    "goalrace": "goalrace",
    "scoreboard": "scoreboard",
}

if set(GAME_MODULES.keys()) != GAME_TAGS:
    print("  [ERR] GAME_MODULES keys do not match GAME_TAGS in display_tags.py")
    print("        modules:  %s" % sorted(GAME_MODULES.keys()))
    print("        expected: %s" % sorted(GAME_TAGS))


def _module_on_flash(mod):
    """True if <mod>.py (or .mpy) is in the flash root."""
    for ext in (".py", ".mpy"):
        try:
            os.stat(mod + ext)
            return True
        except OSError:
            continue
    return False


def game_module(name):
    """Module basename for a game tag, or None if this display cannot play it.

    A built-in is playable only if its file is on flash; otherwise the name
    falls through to /games, so a missing built-in never hides a pulled game
    of the same name (goalrace is both). Built-ins win over pulled games.
    """
    if name in GAME_MODULES:
        mod = GAME_MODULES[name]
        if _module_on_flash(mod):
            return mod
    if game_store.exists(name):
        return name          # /games is on sys.path; slug == module name
    return None


def is_game(name):
    return game_module(name) is not None


memprobe.probe("after-imports")  # BENCH

# ─────────────────────────────────────────────
# PINS FROM HUBTYPE
# ─────────────────────────────────────────────
LED_PIN  = HUB_CONFIG["led_pin"]
I2C_PINS = HUB_CONFIG["i2c_pins"]   # (sda, scl) pairs: v2 build, then v1

# ─────────────────────────────────────────────
# TAG COMMANDS
# ─────────────────────────────────────────────
CONTROLS      = GAME_TAGS | CONTROL_TAGS
BROADCAST     = {"getcode", "claim"}
DISPLAY_VERSION = "0.2.0"         # status_report "v"
# Pulled games answer to their own slug. Computed once: the display resets
# after every successful pull, so this cannot go stale.
ALL_COMMANDS  = CONTROLS | set(game_store.slugs())

# ─────────────────────────────────────────────
# ADDING A NEW GAME
# ─────────────────────────────────────────────
# Same contract as the wand (Wand Module/main.py, "ADDING A NEW GAME"):
#
#   def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
#
#   nfc   -- the raw reader (PN532, or Ws1850sReader with the same calls), or None when no
#            reader answered; build NfcReader(nfc, COMMANDS) as a wand game does
#   leds  -- the panel (icon_matrix.Matrix): set_pixels, draw_bytes, clear,
#            set_intensity, redraw, and .src as a scratch frame
#   buz, accel, batt -- None: this device has no buzzer, accelerometer or battery
#   i2c   -- the reader's bus
#   enow  -- ESPNowManager; poll it every loop, return on "stop"/"start_game"
#   net   -- None (no lobby games here yet)
#
# play() takes as many leading parameters as it declares. The older
# play(nfc, panel, enow) shape (exactly 3 parameters) is still called the old
# way, with a ready-built NfcReader. Same rules as the wand: no persistent
# callbacks, no references kept past return.
#
# A built-in goes in GAME_MODULES here and GAME_TAGS in lib/display_tags.py;
# a game copied to /games/<slug>.py needs neither.

# ─────────────────────────────────────────────
# HARDWARE
# ─────────────────────────────────────────────
# The panel and the reader's bus are built in _boot(), after the radio:
# Matrix() takes about 2.3 KB of buffers before a pixel lights.
panel = None
leds = None     # the panel, under the wand's name for it
i2c = None

IDLE_INTENSITY = 0.15
ALERT_INTENSITY = 0.15
IDLE_FRAME_MS = 80
NFC_POLL_FRAMES = 12      # idle frames between card reads (a read is 200-500 ms)
UID_REPEAT_MS = 1200      # ignore the same uid until it has been away this long
IDLE_REPAINT_FRAMES = 12  # ~1 s at IDLE_FRAME_MS
BOOT_SCREEN_HOLD_MS = 1200

# Clean-boot flag, as on the wand (Wand Module/main.py): with /boot_ok on
# flash the boot is fast -- no boot screen, no hold, no memory dump. A debug
# boot (no /boot_ok) that finishes clean writes it; any warning removes it so
# the next boot shows the boot screen again. Delete /boot_ok to force one.
BOOT_OK_PATH = "/boot_ok"
try:
    os.stat(BOOT_OK_PATH)
    DEBUG_BOOT = False
except OSError:
    DEBUG_BOOT = True
# How long a silent USB link may hold the panel before idle takes it back.
USB_QUIET_MS = 300000     # 5 minutes

RED = (120, 0, 0)
GREEN = (0, 120, 0)
BLUE = (0, 20, 160)
AMBER = (120, 60, 0)
CYAN = (0, 180, 240)
BLUE_DIM = (0, 20, 127)
IDLE_GREEN = (0, 120, 0)


def fill(rgb):
    r, g, b = rgb
    src = panel.src
    for i in range(0, len(src), 3):
        src[i] = r
        src[i + 1] = g
        src[i + 2] = b
    panel.draw_bytes(src)


def flash_glyph(shape, rgb, hold_ms=900):
    """One 5x5 glyph (lib/shapes.py, the wand's SHAPE_* set) held, then dark.
    The display's stand-in for the wand's shape-plus-sound feedback."""
    import shapes
    panel.set_intensity(ALERT_INTENSITY)
    shapes.draw_shape(panel, shape, rgb)
    time.sleep_ms(hold_ms)
    panel.clear()
    panel.set_intensity(IDLE_INTENSITY)


# ─────────────────────────────────────────────
# GAME LOADING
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
        return mt, data, mac

    def __getattr__(self, attr):
        return getattr(self._enow, attr)


def _load_play(name):
    """Compile a game's module on demand and return its play(). Raises on
    failure -- the caller turns that into the loud failure path."""
    mod_name = game_module(name)
    panel.set_intensity(IDLE_INTENSITY)
    fill(GREEN)
    memprobe.probe("pre-import:%s" % name)   # BENCH
    tok = memprobe.mark()                    # BENCH
    mod = __import__(mod_name)
    memprobe.span("import:%s" % name, tok)   # BENCH
    return getattr(mod, "play")


def _unload_game(name):
    """Drop a finished game's module so the next one starts from a cleaner
    heap. Interned strings stay; safe only because no game keeps a callback
    or reference into itself."""
    mod_name = game_module(name)
    if mod_name and mod_name in sys.modules:
        del sys.modules[mod_name]
    gc.collect()


UNLOAD_AFTER_GAME = True


def _game_load_failed(name, exc):
    """Loud, unmissable, non-fatal: a red X, then back to idle. A pulled game
    is code an LLM just wrote, so a module that will not load is expected
    input, not a device fault."""
    print("  [FAIL] game load: %s (module %s)" % (name, game_module(name)))
    sys.print_exception(exc)
    memprobe.probe("load-fail:%s" % name)   # BENCH
    import shapes
    flash_glyph(shapes.SHAPE_X, RED)
    _unload_game(name)


def _is_arity_error(e):
    """True if this TypeError is "wrong number of arguments", not a fault
    from inside the game. MicroPython words it distinctively."""
    msg = str(e)
    return ("positional argument" in msg
            or ("argument" in msg and "given" in msg))


def _start_play(play_func, name, nfc, reader, wrapper):
    """Call play() with the wand's arguments, as many as it declares. A
    3-parameter play() is the older display shape (nfc, panel, enow) and gets
    a ready-built NfcReader. Without co_argcount: try 8, 7 and 6 (the wand
    shape up to net, batt or enow), then 3."""
    args = (nfc, leds, None, None, i2c, wrapper, None, None)
    code = getattr(play_func, "__code__", None)
    n = getattr(code, "co_argcount", None) if code is not None else None
    if n == 3:
        return play_func(reader, panel, wrapper)
    if n is not None:
        return play_func(*args[:n])
    for k in (8, 7, 6):
        try:
            return play_func(*args[:k])
        except TypeError as e:
            if not _is_arity_error(e):
                raise
    print("  %s does not take 6-8 arguments; trying the 3-argument display call" % name)
    return play_func(reader, panel, wrapper)


def _launch_game(name, nfc, reader, enow):
    _run_games(name, nfc, reader, enow)


def _run_games(name, nfc, reader, enow):
    """Run a game and chain force-switches without returning to idle.
    Find Me interrupting a game relaunches that game after it."""
    global _RUNNING
    while is_game(name):
        try:
            play_func = _load_play(name)
        except Exception as e:
            _game_load_failed(name, e)
            return
        wrapper = _StartGameCapture(enow)
        enow.class_only = getattr(sys.modules[game_module(name)], "CLASS_ONLY", False) is True
        _RUNNING = name
        try:
            _start_play(play_func, name, nfc, reader, wrapper)
        except TypeError as e:
            # A game that cannot even be called is a load failure; anything
            # raised from inside a running game still propagates.
            if not _is_arity_error(e):
                raise
            _game_load_failed(name, e)
            return
        finally:
            enow.class_only = False
            _RUNNING = None
        next_name = wrapper.pending_name
        # Drop the reference before unloading: play_func pins the module.
        play_func = None
        wrapper = None
        panel.clear()
        memprobe.probe("post-game:%s" % name)      # BENCH
        if UNLOAD_AFTER_GAME:
            _unload_game(name)
        memprobe.probe("post-unload:%s" % name)    # BENCH
        if next_name == "finddevice":
            next_name = _find(enow)
            if next_name is None:
                next_name = name              # relaunch the interrupted game
        if not next_name or not is_game(next_name):
            break
        name = next_name


# ─────────────────────────────────────────────
# CHECK BROADCAST
# ─────────────────────────────────────────────
_station = None                   # display_station.Station, made on the first "raw" message


def check_broadcast(enow):
    """
    Poll ESP-NOW. Returns "stop", ("start_game", name), "station", or None.
    Same shape as the wand's check_broadcast(); a "raw" payload goes to
    station mode, imported on first use (after the radio is up).
    """
    global _station
    msg_type, data, _mac = enow.poll()
    if msg_type == "stop":
        return "stop"
    if msg_type == "start_game":
        name = data.get("name") if isinstance(data, dict) else None
        if name == "finddevice" or is_game(name):
            return ("start_game", name)
        print("  no game %r on this display" % name)
    if msg_type == "code_push":
        _queue_push(data)
        return "stop"                           # idle loop runs the pull
    if msg_type == "set_config":
        _set_config(enow, data, _mac)
    if msg_type == "raw":
        if _station is None:
            from display_station import Station
            _station = Station(enow)
        if _station.handle(data, panel):
            return "station"
    return None


# ─────────────────────────────────────────────
# IDLE DISPLAY HELPER
# ─────────────────────────────────────────────
def show_idle(idle_frame):
    """Station mode while it shows something, else the wand's waiting
    display: a breathing green square (no battery here, so always green),
    repainted every IDLE_REPAINT_FRAMES."""
    if _station is not None and _station.tick(panel):
        return
    import idle_fx
    if idle_fx.need_repaint or not idle_frame % IDLE_REPAINT_FRAMES:
        import shapes
        idle_fx.need_repaint = False
        shapes.idle_default(panel, IDLE_GREEN)
    idle_fx.breathe(panel, IDLE_INTENSITY)


def _end_station():
    """A stop, a tap, a pull or a game ends whatever station mode shows."""
    global _station
    _station = None


# ID colours (device_cfg.ID_COLORS) as the wand's leds.py draws them.
_ID_RGB = {"RED": (130, 0, 0), "ORANGE": (120, 40, 0), "YELLOW": (110, 120, 0),
           "LIME": (50, 210, 0), "GREEN": (0, 230, 0), "TEAL": (0, 180, 100),
           "CYAN": (0, 180, 240), "BLUE": (0, 20, 255), "PURPLE": (50, 0, 250),
           "MAGENTA": (120, 0, 160), "PINK": (200, 80, 120), "WHITE": (140, 150, 150)}
FIND_MS = 5000
GLYPH_ON_MS = 500       # each ID character, then dark for GLYPH_OFF_MS
GLYPH_OFF_MS = 120


def _find(enow):
    """Find Me: show this display's ID for FIND_MS -- the nickname, or the
    last 6 MAC digits, in its colour, then its shape (device_cfg.id_parts) --
    polling the radio so the Dial's repeat copies are swallowed. Returns None
    when it ran its course, "" on stop or code_push, or the game a start_game
    named meanwhile."""
    import shapes
    import device_cfg
    from espnow_manager import get_own_mac
    names, co = device_cfg.id_parts(get_own_mac())
    glyphs = [getattr(shapes, n) for n in names if hasattr(shapes, n)]
    rgb = _ID_RGB.get(co, _ID_RGB["WHITE"])
    panel.set_intensity(ALERT_INTENSITY)
    start = time.ticks_ms()
    shown = None
    nxt = None
    while time.ticks_diff(time.ticks_ms(), start) < FIND_MS:
        mt, data, mac = enow.poll()
        if mt == "stop":
            nxt = ""
            break
        if mt == "code_push":
            _queue_push(data)
            nxt = ""
            break
        if mt == "set_config":
            _set_config(enow, data, mac)
        if mt == "start_game" and data.get("name") != "finddevice":
            nxt = data.get("name")
            break
        k, t = divmod(time.ticks_diff(time.ticks_ms(), start), GLYPH_ON_MS + GLYPH_OFF_MS)
        cur = k if t < GLYPH_ON_MS and glyphs else -1
        if cur != shown:
            shown = cur
            if cur < 0:
                panel.clear()
            else:
                shapes.draw_shape(panel, glyphs[k % len(glyphs)], rgb)
        time.sleep_ms(20)
    panel.clear()
    panel.set_intensity(IDLE_INTENSITY)
    return nxt


# ─────────────────────────────────────────────
# CODE PULL DISPLAY
# ─────────────────────────────────────────────
PROGRESS_ROWS = 16        # one panel row per sixteenth of a file
_progress_row = -1


def _pull_fail(shape, color):
    """red wifi bars = no host answered, amber = host has no such game or is
    busy, red X = transfer itself broke."""
    flash_glyph(shape, color)


def _pull_progress(received, total):
    """Fill the panel a row at a time as bytes land. Redraws only when the
    row changes: the callback fires per 512-byte chunk."""
    global _progress_row
    pct = (received / total) if total else 0
    row = int(pct * PROGRESS_ROWS)
    if row > PROGRESS_ROWS:
        row = PROGRESS_ROWS
    if row == _progress_row:
        return
    _progress_row = row
    src = panel.src
    n = len(src) // 3
    lit = row * (n // PROGRESS_ROWS)
    for i in range(n):
        o = i * 3
        if i < lit:
            src[o], src[o + 1], src[o + 2] = CYAN
        else:
            src[o], src[o + 1], src[o + 2] = BLUE_DIM
    panel.draw_bytes(src)


def _espnow_pull_and_launch(enow, slug, host_id, replace=""):
    """Receive this display's game file and its icons from the Box/Dial over
    ESP-NOW (lib/espnow_code.py). Unlike the wand, success resets and main()
    launches the game after the reset has handed the heap back clean."""
    global _progress_row
    import shapes
    import espnow_code
    import icon_store
    print("# getcode (slug=%r host=%r) via espnow" % (slug, host_id))
    gc.collect()
    _progress_row = -1
    panel.set_intensity(IDLE_INTENSITY)
    fill(BLUE)
    ok = espnow_code.receive(enow, slug=slug, hubtype=HUB_TYPE,
                             on_progress=_pull_progress,
                             verbose=True, host_id=host_id, icon_dir=icon_store.DIR)
    if ok is True:
        panel.set_intensity(ALERT_INTENSITY)
        shapes.draw_shape(panel, shapes.SHAPE_CHECK, GREEN)
        stats = espnow_code.LAST_STATS or {}
        game_store.set_last_pulled(stats.get("name") or slug)
        import game_slots
        game_slots.record(stats.get("name") or slug, replace)
        print("# pull OK -- resetting into the new game")
        time.sleep_ms(600)
        machine.reset()
    if ok == 'nohost':
        _pull_fail(shapes.SHAPE_WIFI_2, RED)
    elif ok in ('norequest', 'busy'):
        _pull_fail(shapes.SHAPE_WIFI_2, AMBER)
    else:
        _pull_fail(shapes.SHAPE_X, RED)


_pending_push = None              # (slug, host, replace) from a Dial code_push
_RUNNING = None                   # slug of the game running now, for status_report "r"


def _status_extra():
    """status_report fields beyond battery/rssi/kind (message-format.md)."""
    import game_slots
    import device_cfg
    d = game_slots.report(HUB_TYPE)
    d.update(device_cfg.status())
    if _RUNNING:
        d["r"] = _RUNNING
    d["v"] = DISPLAY_VERSION
    return d


def _set_config(enow, data, mac):
    """set_config from the claiming controller: applied only if its cls is
    ours (device_cfg), then one status_report so the app sees the change."""
    import device_cfg
    import shapes
    if device_cfg.set_config(data, lambda v: hasattr(shapes, "SHAPE_" + v)):
        enow.broadcast_status_report(enow._read_battery_for_report(), enow.get_rssi(mac))
    else:
        print("  set_config refused: %r" % (data,))


def _queue_push(data):
    """Record a Dial code_push; the idle loop runs it as a getcode pull."""
    global _pending_push
    _pending_push = (data.get("slug") or "", data.get("host") or "",
                     data.get("replace") or "")


class _QuietBoot:
    """Stands in for shapes.BootScreen on a fast boot: nothing is drawn."""

    def stage_ok(self, stage, row_colors=None):
        pass

    stage_warn = stage_ok


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def _boot():
    """Bring up every device. Returns (enow, nfc, reader, server); nfc and
    reader are None when no reader answered. Radio first, then the panel
    (stage 1), the game library (2), the USB editor link (3), NFC (4)."""
    global panel, leds, i2c
    print("\n" + "=" * 50)
    print("  Icon display")
    print("  Hub type: %s" % HUB_TYPE)
    print("  Boot: %s" % ("debug" if DEBUG_BOOT else "fast"))
    print("=" * 50)
    t0 = time.ticks_ms()

    # ── ESP-NOW init — radio-first, ahead of every other boot stage ──
    enow = ESPNowManager()
    if DEBUG_BOOT:
        memprobe.probe("pre-enow")   # BENCH
        memprobe.frag("pre-enow")    # BENCH
    radio_ok = False
    try:
        enow.init()
        radio_ok = True
        enow.set_status_provider(lambda: None, kind=HUB_TYPE)
        import game_slots    # after the radio claim; adds slots to status_report
        import device_cfg    # after the radio claim: classroom and ID (/device.json)
        enow.cls = device_cfg.get("cls")
        enow.status_extra = _status_extra
    except Exception as e:
        print("  [WARN] ESP-NOW:")
        sys.print_exception(e)

    import fsinfo        # after the radio claim; one free-space line
    fsinfo.report()

    # ── Stage 1: panel ── the boot screen can only start once it exists.
    import icon_matrix
    import icon_store
    icon_store.ensure_dir()
    panel = icon_matrix.Matrix(pin=LED_PIN, intensity=IDLE_INTENSITY)
    leds = panel
    if DEBUG_BOOT:
        memprobe.probe("post-panel")  # BENCH
    import shapes
    boot = shapes.BootScreen(panel) if DEBUG_BOOT else _QuietBoot()
    panel.set_intensity(IDLE_INTENSITY)
    boot.stage_ok(0, [None, None, None,
                      shapes.STAGE_OK if radio_ok else shapes.STAGE_WARN])
    boot.stage_ok(1)

    # ── Stage 2: game library ──
    n_games = len(game_store.slugs())
    boot.stage_ok(2, [shapes.STAGE_OK if i < n_games else None for i in range(4)])

    # ── Stage 3: USB link for the icon editor web app ──
    # Given the panel already built: two NeoPixel objects on one pin fight.
    from icon_server import IconServer
    server = IconServer(panel, debug=False, is_game=is_game)
    server.start()
    boot.stage_ok(3)
    if DEBUG_BOOT:
        memprobe.probe("post-server")  # BENCH

    # ── Stage 4: NFC, when one is fitted ── v1 has a WS1850S on SDA 22,
    # v2 a PN532 on SDA 16 (lib/hubtype.py). Try each pin pair; nfc_detect
    # scans and starts whichever chip answers, and returns the scan otherwise,
    # so a missing reader is reported rather than looking like one that never
    # reads a card.
    nfc = None
    reader = None
    if HUB_CONFIG.get("has_nfc"):
        from nfc_detect import detect
        for sda, scl in I2C_PINS:
            bus = machine.SoftI2C(sda=machine.Pin(sda), scl=machine.Pin(scl),
                                  freq=HUB_CONFIG["i2c_freq"])
            if i2c is None:
                i2c = bus
            try:
                nfc, kind, info = detect(bus)
            except Exception as e:
                nfc, kind, info = None, None, []
                print("  [ERR] NFC detect failed on sda=%d scl=%d: %s" % (sda, scl, e))
            if nfc is not None:
                i2c = bus
                reader = NfcReader(nfc, ALL_COMMANDS, prefixes=BROADCAST)
                print("  NFC reader ready: %s %s on sda=%d scl=%d (%d commands)"
                      % (kind, info, sda, scl, len(ALL_COMMANDS)))
                break
            print("  [NFC] no reader on sda=%d scl=%d -- I2C holds %s"
                  % (sda, scl, [hex(a) for a in info] or "nothing"))
        if nfc is None:
            print("  [ERR] no card reader found; card taps will not work this boot,")
            print("        everything else still runs")
            boot.stage_warn(4)
        else:
            boot.stage_ok(4)
    else:
        sda, scl = I2C_PINS[0]
        i2c = machine.SoftI2C(sda=machine.Pin(sda), scl=machine.Pin(scl),
                              freq=HUB_CONFIG["i2c_freq"])
        print("  No card reader fitted (hubtype has_nfc is False)")
        boot.stage_warn(4)

    ms = time.ticks_diff(time.ticks_ms(), t0)
    if radio_ok and (nfc is not None or not HUB_CONFIG.get("has_nfc")):
        print("  Boot complete -- all systems OK (%d ms)" % ms)
        if DEBUG_BOOT:
            try:
                with open(BOOT_OK_PATH, "w") as f:
                    f.write("1")
            except OSError:
                pass
    else:
        print("  Boot complete with warnings (%d ms); next boot is a debug boot" % ms)
        try:
            os.remove(BOOT_OK_PATH)
        except OSError:
            pass
    if DEBUG_BOOT:
        time.sleep_ms(BOOT_SCREEN_HOLD_MS)
        boot.clear()
    print("  Icon display idle. %d built-in, %d pulled." % (len(GAME_MODULES), n_games))
    return enow, nfc, reader, server


def main():
    global _pending_push
    enow, nfc, reader, server = _boot()

    # No JSON identity/heartbeat lines here, unlike the wand: this USB port
    # carries the icon editor's own JSON protocol (icon_server.py).

    # ── State ──
    idle_frame = 0
    last_uid = None
    last_uid_ms = 0

    # ── Auto-launch a just-pulled game ── (_espnow_pull_and_launch resets)
    just_pulled = game_store.take_last_pulled()
    if just_pulled and is_game(just_pulled):
        print("  Launching just-pulled game: %s" % just_pulled)
        _launch_game(just_pulled, nfc, reader, enow)
    elif just_pulled:
        print("  [WARN] just-pulled %r is not a game here" % just_pulled)

    while True:
        try:
            idle_frame += 1

            # ── USB editor link ── a running game owns the loop instead, so
            # authoring pauses while one runs.
            if not server.step():
                # "repl": get out of the way without resetting (the browser
                # holds the port); "reboot": finish() resets.
                print("  USB asked for %s -- exiting main()" % server.exit_reason)
                server.finish()
                return

            # ── DIAL CODE PUSH ── same path as a getcode card tap.
            if _pending_push is not None:
                wanted, wanted_host, wanted_replace = _pending_push
                _pending_push = None
                server.release_panel()
                _end_station()
                _espnow_pull_and_launch(enow, wanted, wanted_host, wanted_replace)
                idle_frame = 0
                last_uid = None
                continue

            # ── Bench start_game over USB (icon_server.do_start_game) ──
            if server.pending_start_game:
                name = server.pending_start_game
                server.pending_start_game = None
                if is_game(name):
                    _end_station()
                    panel.clear()
                    _launch_game(name, nfc, reader, enow)
                    last_uid = None
                    idle_frame = 0
                else:
                    import shapes
                    print("  [WARN] bench start_game %r is no longer a game here" % (name,))
                    flash_glyph(shapes.SHAPE_QUESTION, AMBER, hold_ms=400)

            # ── Check broadcast ── every pass: a wand starting a game must
            # not wait on a card read.
            result = check_broadcast(enow)
            if result == "stop":
                server.release_panel()
                _end_station()
                panel.clear()
                idle_frame = 0
            elif isinstance(result, tuple) and result[0] == "start_game":
                server.release_panel()
                _end_station()
                if result[1] == "finddevice":
                    nxt = _find(enow)
                    if nxt and is_game(nxt):
                        panel.clear()
                        _launch_game(nxt, nfc, reader, enow)
                else:
                    panel.clear()
                    _launch_game(result[1], nfc, reader, enow)
                last_uid = None
                idle_frame = 0
            elif result == "station":
                server.release_panel()

            # ── Idle display ── yields to the editor once it has drawn.
            if not server.owns_panel(time.ticks_ms(), USB_QUIET_MS):
                show_idle(idle_frame)
            else:
                import idle_fx
                idle_fx.stop(panel, IDLE_INTENSITY)

            # ── NFC every NFC_POLL_FRAMES ── a read is 200-500 ms.
            if reader is None or idle_frame % NFC_POLL_FRAMES:
                time.sleep_ms(IDLE_FRAME_MS)
                continue
            import idle_fx
            cmd, uid = reader.read_command(
                on_detect=lambda u, k: idle_fx.detect(u, last_uid, last_uid_ms, UID_REPEAT_MS),
                on_progress=lambda f: idle_fx.scan(panel, f, ALERT_INTENSITY),
                on_complete=lambda c: idle_fx.done(
                    panel, c is not None or is_valid_slug(reader.last_text), ALERT_INTENSITY))
            now = time.ticks_ms()
            if uid is not None and uid == last_uid and \
                    time.ticks_diff(now, last_uid_ms) < UID_REPEAT_MS:
                cmd = None             # same card still on the reader
            elif cmd is None and is_valid_slug(reader.last_text):
                # A start card for a game this display does not have.
                _game_load_failed(reader.last_text, OSError("not installed"))
            if uid is not None:
                last_uid = uid
                last_uid_ms = now
            if cmd is None:
                time.sleep_ms(IDLE_FRAME_MS)
                continue
            server.release_panel()
            _end_station()

            # ── BROADCAST BOX PULL ──
            head, wanted, wanted_host = split_prefixed(cmd)
            if head == "getcode":
                if enow.is_active:
                    _espnow_pull_and_launch(enow, wanted, wanted_host)
                else:
                    import shapes
                    _pull_fail(shapes.SHAPE_WIFI_2, RED)
                last_uid = None
                idle_frame = 0
                continue

            # ── CLAIM ── this display's controller (joint plan section 1)
            if head == "claim" and wanted_host:
                import device_cfg
                import shapes
                device_cfg.claim(wanted_host)
                enow.cls = wanted_host
                print("  Claimed by controller %s" % wanted_host)
                flash_glyph(shapes.SHAPE_CHECK, GREEN, hold_ms=600)
                idle_frame = 0
                continue

            # ── GAME DISPATCH ──
            if is_game(cmd):
                panel.clear()
                _launch_game(cmd, nfc, reader, enow)
                last_uid = None
                idle_frame = 0
                continue

            # ── STOP ──
            if cmd == "stop":
                panel.clear()
                idle_frame = 0
                continue

            # Also where a game tag lands when this display does not have it.
            if cmd in GAME_TAGS:
                _game_load_failed(cmd, OSError("not installed"))
                continue
            print("  Unknown command: %s" % cmd)
            import shapes
            flash_glyph(shapes.SHAPE_QUESTION, AMBER, hold_ms=400)

        except KeyboardInterrupt:
            panel.clear()
            print("\n  Exiting.")
            return
        except Exception as e:
            print("  [ERR] Main loop:")
            sys.print_exception(e)
            time.sleep_ms(500)
        time.sleep_ms(1)


if __name__ == "__main__":
    main()
