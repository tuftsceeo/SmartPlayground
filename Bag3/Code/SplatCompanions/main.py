"""
Mini Splat Companion: one Splat <-> the playground. XIAO ESP32-C6, 3 NeoPixels.
Forked from Wand Module/main.py (see README.md); hubtype.txt = splat_mini.
hubtype.txt = splat_capsule: M5Stack Capsule, one LED (README "Capsule companion").
"""

# Radio prewarm, before any other import (AGENTS.md: nothing may allocate
# before the radio claims its memory). ESP-NOW first, then BLE: BLE first
# fails with "WiFi Out of Memory". ONBOARD antenna: GPIO14 = 0 (the Wand
# prewarm uses 1 = external). Same rxbuf as lib/espnow_manager.py.
try:
    import network, espnow
    from machine import Pin
    Pin(3, Pin.OUT).value(0)
    import time
    time.sleep_ms(100)
    Pin(14, Pin.OUT).value(0)
    network.WLAN(network.STA_IF).active(True)
    _e = espnow.ESPNow()
    _e.config(rxbuf=4096)
    _e.active(True)
    del _e
except Exception as _err:
    print("  [WARN] radio prewarm failed; ESPNowManager.init() will retry:", _err)
try:
    import ubluetooth
    ubluetooth.BLE().active(True)
except Exception as _err:
    print("  [WARN] BLE prewarm failed:", _err)

import machine
import time
import sys
import json
import gc
import os

from hubtype import HUB_TYPE, HUB_CONFIG
from max17048 import MAX17048
from leds import Leds, OFF, RED, AMBER, BLUE, CYAN, GREEN, WHITE
from espnow_manager import ESPNowManager
from stubs import NullBuzzer, NullNfc, NullAccel, NullLeds
import game_store

game_store.ensure_dir()
if game_store.GAMES_DIR not in sys.path:
    sys.path.append(game_store.GAMES_DIR)

MINI_VERSION = "0.2.0"
# Pulls are keyed by hub type: the Box/Dial (code_sender.py ROLE_FILES) serve
# "splat_companion" the game's <slug>_splat.py (README "Pull hub and status kind").
PULL_HUB = "splat_companion"
STATUS_KIND = "splat_companion"
FIND_MS = 5000          # Find Me: show the ID colour this long
FIND_SOUND = "cat"      # the user's pick (2026-12-02); notes droned on hardware
# No light sensor: a fixed brightness.MULTIPLIER stands in for the wand's
# OPT3002 calibration. The leds wrapper applies it to every pixel write.
FIXED_BRIGHTNESS = 0.1   # user 2026-12-02: 0.5 was far too bright
# ID code: 8 colours, not the 12 ID_COLORS. Set by eye against a wand
# 2026-12-03 (two companions, a gap between lights): each value is the tuned
# peak pixel x 17, so 0.6 (BREATH_HI) x 0.1 (FIXED_BRIGHTNESS) brings it back to
# that pixel (red 7, 0, 0; purple 5, 0, 8). Dimmer than before by design.
ID_CODE_COLORS = ("RED", "YELLOW", "GREEN", "CYAN", "BLUE", "PURPLE", "WHITE", "PINK")
ID_RGB = {"RED": (119, 0, 0), "YELLOW": (119, 85, 0), "GREEN": (0, 119, 0),
          "CYAN": (0, 119, 102), "BLUE": (0, 0, 136), "PURPLE": (85, 0, 136),
          "WHITE": (119, 136, 102), "PINK": (136, 17, 51)}
JOIN_REPEAT_MS = 2000   # splat_join copies (the wand sends 3) ignored this long
HEARTBEAT_MS = 5000
SOC_REFRESH_MS = 60_000

BUILTIN_GAMES = ("jumpin", "splat_piano")


def _emit(obj):
    print(json.dumps(obj))


def _on_flash(mod):
    for ext in (".py", ".mpy"):
        try:
            os.stat(mod + ext)
            return True
        except OSError:
            pass
    return False


def game_module(name):
    """Module name for a game tag this mini can run, else None."""
    if not name:
        return None
    if name in BUILTIN_GAMES and _on_flash(name):
        return name
    if game_store.exists(name):
        return name
    return None


def is_game(name):
    return game_module(name) is not None


# ── Hardware ──
leds = Leds()
i2c = machine.SoftI2C(sda=machine.Pin(HUB_CONFIG["i2c_sda"]),
                      scl=machine.Pin(HUB_CONFIG["i2c_scl"]),
                      freq=HUB_CONFIG["i2c_freq"])
nfc_stub = NullNfc()
buz_stub = NullBuzzer()
leds_stub = NullLeds()   # games never drive the 3 status lights
accel_stub = NullAccel()
splat = None            # mini_splat.MiniSplat, built in _boot() after the radio
_pending_push = None    # (slug, host, replace) from a Dial/Box code_push
cfg = {}                # /device.json (device_cfg), loaded in _boot()
_running = None         # slug of the game running now (status "r")
_join_at = None         # ((cls, name), ticks_ms) of the last splat_join acted on
_claim_until = None     # ticks_ms end of the green "claimed" hold, or None


_last_status = None     # cache for _status_tick; cleared by anything that draws


def _invalidate():
    global _last_status
    _last_status = None


def _flash(color, times=3):
    _invalidate()
    leds.flash_color(color, times=times, on_ms=150, off_ms=100)


def _queue_push(data):
    global _pending_push
    _pending_push = (data.get("slug") or "", data.get("host") or "",
                     data.get("replace") or "")


# ── Game launch ──
class _StartGameCapture:
    """Wrap enow so an in-game start_game poll captures the next game name and
    a code_push ends the game (the idle loop then pulls)."""

    def __init__(self, enow):
        self._enow = enow
        self.pending_name = None
        self._found = None

    def poll(self, timeout_ms=0):
        _status_tick(time.ticks_ms())   # the ID code keeps running in games
        mt, data, mac = self._enow.poll(timeout_ms)
        if mt == "start_game" and isinstance(data, dict) and data.get("name") == "finddevice":
            # Find Me during a game: Splat sound, keep the game (copies within 3 s ignored).
            now = time.ticks_ms()
            if self._found is None or time.ticks_diff(now, self._found) > 3000:
                self._found = now
                print(f"findme: kept {_running}")
                u = splat.group.unit(0)
                if u.connected:
                    u.sound(FIND_SOUND)
            return None, None, None
        if mt == "set_config":
            _apply_config(self._enow, data, mac)
            return None, None, None
        if mt == "splat_join":
            name = _take_join(self._enow, data)
            if not name or name == _running:
                return None, None, None
            self.pending_name = name
            return "start_game", {"type": "start_game", "name": name}, mac
        if mt == "start_game":
            self.pending_name = data.get("name") if isinstance(data, dict) else None
        elif mt == "code_push":
            _queue_push(data)
            return "stop", data, mac
        return mt, data, mac

    def __getattr__(self, attr):
        return getattr(self._enow, attr)


def _unload_game(name):
    mod = game_module(name)
    if mod and mod in sys.modules:
        del sys.modules[mod]
    gc.collect()


def _game_fail(name, exc, why="game_load"):
    print("  [FAIL] %s: %s" % (why, name))
    if exc is not None:
        sys.print_exception(exc)
    _emit({"type": "error", "where": why, "slug": name, "err": str(exc)})
    _flash(RED)
    _unload_game(name)


def _is_arity_error(e):
    msg = str(e)
    return "positional argument" in msg or ("argument" in msg and "given" in msg)


def _start_play(play_func, name, enow, batt, net):
    """Call play(nfc, leds, buz, accel, i2c, enow, batt, net), tolerating the
    older six- and seven-parameter games (same rule as the Wand's)."""
    args = (nfc_stub, leds_stub, buz_stub, accel_stub, i2c, enow, batt, net)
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


def _splat_decls(mod):
    """(local, lobby): SPLATS_LOCAL or None; True for a lobby/host game.
    Raises ValueError for an invalid SPLATS_LOCAL."""
    lobby = (getattr(mod, "SPLAT_HOST", False) is True
             or getattr(mod, "SPLATS_MIN", None) is not None
             or getattr(mod, "PLAYERS_MIN", None) is not None)
    n = getattr(mod, "SPLATS_LOCAL", None)
    if n is not None and (not isinstance(n, int) or isinstance(n, bool)
                          or n < 1 or n > 2 or lobby):
        raise ValueError("%s: SPLATS_LOCAL=%r (int 1..2, alone)" % (mod.__name__, n))
    return n, lobby


def _run_games(name, enow, batt):
    """Run a game and chain start_game force-switches without going idle.
    Find Me ends the game, shows the ID, then relaunches it from its start."""
    global _running
    while is_game(name):
        try:
            mod = __import__(game_module(name))
            play_func = getattr(mod, "play")
            local, lobby = _splat_decls(mod)
        except Exception as e:
            _game_fail(name, e)
            return
        if lobby:
            # Lobby and host games need pairing/lobby machinery the mini lacks.
            print("  [REFUSED] %s is a lobby/host game; the mini has no lobby" % name)
            _emit({"type": "error", "where": "game_load", "slug": name,
                   "err": "lobby/host game unsupported on splat_mini"})
            _flash(AMBER)
            _unload_game(name)
            return
        wrapper = _StartGameCapture(enow)
        net = None
        if local is not None:
            if local > 1:   # the mini drives one Splat: refuse games needing more
                print("  [FAIL] %s needs %d Splats, the mini has 1" % (name, local))
                _emit({"type": "error", "where": "game_load", "slug": name,
                       "err": "needs %d Splats, the mini has 1" % local})
                _flash(AMBER)
                _unload_game(name)
                return
            net = splat.game_handle()
        _emit({"type": "game_start", "slug": name})
        enow.class_only = getattr(mod, "CLASS_ONLY", False) is True
        _running = name
        try:
            try:
                _start_play(play_func, name, wrapper, batt, net)
            except TypeError as e:
                if not _is_arity_error(e):
                    raise
                _game_fail(name, e)
                return
        finally:
            enow.class_only = False
            _running = None
            if net is not None:
                net.close()
        _emit({"type": "game_end", "slug": name})
        next_name = wrapper.pending_name
        play_func = None
        wrapper = None
        _unload_game(name)
        if next_name == "finddevice":
            _find_me(enow)
            if _pending_push is not None:
                break
            next_name = name
        if not next_name or not is_game(next_name):
            break
        name = next_name


def _launch_game(name, enow, batt):
    _invalidate()
    leds.off()
    try:
        _run_games(name, enow, batt)
    except Exception as e:
        _game_fail(name, e, "game_run")
    finally:
        splat.after_game()


# ── Code pull (ESP-NOW, radio already up) ──
PULL_REST = 0.5   # not-yet-received pixels: BLUE at half, for contrast with CYAN

def _pull_progress(received, total):
    lit = max(1, int((received / total) * leds.num)) if total else 1
    for i in range(leds.num):
        leds.np[i] = CYAN if i < lit else _scale(BLUE, PULL_REST)
    leds.np.write()


def _pull_and_launch(enow, slug, host_id, batt, replace=""):
    import espnow_code
    print("# getcode (slug=%r host=%r) via espnow" % (slug, host_id))
    if slug:
        _unload_game(slug)
    gc.collect()
    leds.fill(_scale(BLUE, PULL_REST))
    ok = espnow_code.receive(enow, slug=slug, hubtype=PULL_HUB,
                             on_progress=_pull_progress, verbose=True,
                             host_id=host_id)
    stats = espnow_code.LAST_STATS or {}
    _emit({"type": "pull", "slug": slug or "", "host": host_id or "",
           "result": str(ok), "why": stats.get("why"),
           "bytes": stats.get("bytes"), "total_ms": stats.get("total_ms")})
    if ok is not True:
        # no host / no such game / busy / broken transfer: red flashes
        _flash(RED)
        leds.off()
        return
    _flash(GREEN, 2)
    name = stats.get("name") or slug
    import game_slots
    for old in game_slots.record(name, replace):
        _unload_game(old)
    _unload_game(name)
    _launch_game(name, enow, batt)


# ── Broadcast check (idle loop) ──
def _check_broadcast(enow, batt):
    """Returns "stop", ("start_game", name), "battery" or None."""
    mt, data, mac = enow.poll()
    if mt == "stop":
        return "stop"
    if mt == "battery":
        _show_battery(batt)
        return "battery"
    if mt == "set_config":
        _apply_config(enow, data, mac)
        return None
    if mt == "splat_join":
        name = _take_join(enow, data)
        return ("start_game", name) if name else None
    if mt == "start_game":
        name = data.get("name") if isinstance(data, dict) else None
        if name == "finddevice":
            _find_me(enow)
            return None
        if is_game(name):
            return ("start_game", name)
        print("  ESP-NOW: ignoring unknown start_game name: %r" % name)
    if mt == "code_push" and isinstance(data, dict):
        _queue_push(data)
        return "stop"
    return None


def _read_soc(batt, last_soc):
    if batt is not None:
        try:
            _, s = batt.read_all()
            return max(0, min(100, int(s)))
        except Exception:
            pass
    return last_soc


def _show_battery(batt):
    if batt is None:
        print("  [WARN] Battery sensor not available")
        _flash(AMBER, 2)
        return
    _invalidate()
    from battery import show_battery
    show_battery(batt, leds, None)


# ── Device settings, Find Me, splat_join (message-format note) ──
def _status_extra():
    import game_slots
    d = game_slots.report("")
    d.update(cfg)
    if _running:
        d["r"] = _running
    d["v"] = MINI_VERSION
    return d


def _apply_config(enow, data, mac):
    """set_config: applied only when the stored cls matches; then one reply."""
    global cfg
    import device_cfg
    try:
        new = device_cfg.set_config(cfg, data)
    except OSError as e:
        print("  [WARN] set_config not saved: %s" % e)
        return
    if new is None:
        print("  set_config refused: cls %r, stored %r" % (data.get("cls"), cfg.get("cls")))
        return
    cfg = new
    enow.broadcast_status_report(enow._read_battery_for_report(), enow.get_rssi(mac))


def _take_join(enow, data):
    """splat_join for this companion's Splat: take the wand's cls. Returns
    the game to start, or None (not mine, a repeat, no name, not installed)."""
    global cfg, _join_at
    s = data.get("s")
    mine = splat.address()
    if not isinstance(s, str) or not mine or s.upper() != mine.upper():
        return None
    now = time.ticks_ms()
    key = (data.get("cls"), data.get("name"))
    if (_join_at is not None and _join_at[0] == key
            and time.ticks_diff(now, _join_at[1]) < JOIN_REPEAT_MS):
        return None
    _join_at = (key, now)
    import device_cfg
    old = cfg.get("cls")
    try:
        cfg = device_cfg.set_cls(cfg, data.get("cls"))
    except OSError as e:
        print("  [WARN] splat_join cls not saved: %s" % e)
    enow.cls = cfg.get("cls")
    if cfg.get("cls") and cfg.get("cls") != old:
        _claimed(now)
    name = data.get("name")
    if not name:
        return None
    if is_game(name):
        return name
    print("  splat_join: %r is not installed" % name)
    _emit({"type": "error", "where": "splat_join", "slug": name, "err": "not installed"})
    _flash(RED)
    return None


def _id_code_names(b):
    """The companion ID code from address bytes b (message-format.md, "Splat
    companion ID code"): the last 3 bytes as one number, read as 3 base-8
    digits (lowest first) over ID_CODE_COLORS. All of a batch share b[-3], so
    the old per-byte rule gave every companion the same light 1 (2026-12-02)."""
    n = len(ID_CODE_COLORS)
    v = ((b[-3] << 16) | (b[-2] << 8) | b[-1]) >> 2   # ESP32 MACs end in a multiple of 4
    i1 = v % n
    v //= n
    i2 = v % n
    v //= n
    i3 = v % n
    if i2 == i1:
        i2 = (i2 + 1) % n
    if i3 == i2:
        i3 = (i3 + 1) % n
    return ID_CODE_COLORS[i1], ID_CODE_COLORS[i2], ID_CODE_COLORS[i3]


def _id_code():
    """This companion's ID code as 3 leds.py colours (c1, c2, c3)."""
    from espnow_manager import get_own_mac
    b = [int(x, 16) for x in get_own_mac().split(":")]
    return tuple(ID_RGB[name] for name in _id_code_names(b))


def _splat_id_code():
    """The ID code in the Splat's calibrated colours, always taken from the
    library (splat_api.COLOR_RGB, tuned against the wand); ID_RGB is tuned
    for the companion's 3 lights."""
    from espnow_manager import get_own_mac
    from splat_api import COLOR_RGB
    b = [int(x, 16) for x in get_own_mac().split(":")]
    return tuple(COLOR_RGB["turn" + name.lower()]
                 for name in _id_code_names(b))


def _find_me(enow):
    """Flash the ID code brightly on the 3 lights, show it on the Splat and play
    a Splat sound for FIND_MS. Repeat find_device copies are ignored meanwhile;
    a code_push is kept."""
    print("  Find Me")
    _invalidate()
    code = splat.code
    u = splat.group.unit(0)
    splat.glow()
    if u.connected:
        u.sound(FIND_SOUND)
    end = time.ticks_add(time.ticks_ms(), FIND_MS)
    k = 0
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        for i in range(leds.num):
            c = code[i] if leds.num == 3 else code[(k // 2) % 3]   # 1 light: in turn
            leds.np[i] = c if k % 2 == 0 else OFF
        leds.np.write()
        k += 1
        t = time.ticks_add(time.ticks_ms(), 250)
        while time.ticks_diff(t, time.ticks_ms()) > 0:
            mt, data, mac = enow.poll()
            if mt == "code_push":
                _queue_push(data)
            splat.poll()
            time.sleep_ms(1)
    _invalidate()


# ── Status on the 3 pixels: always the ID code, idle and in games ──
# Light 1..3 = c1..c3 (_id_code), regular colours under the 0.5 library scalar.
# Splat not paired: steady at BREATH_HI. Paired: breathes BREATH_LO..BREATH_HI, a
# sine of BREATH_MS (as Bag2 leds.breathe, time-based). Battery at or below
# LOW_SOC: all 3 blink red 3 times every LOW_EVERY_MS, over the code. Redrawn
# at most every BREATH_STEP_MS, from the idle loop and from a game's enow.poll().
BREATH_LO = 0.45   # was 0.30: colours washed out at the dim end (2026-12-02)
BREATH_HI = 0.60
BREATH_MS = 3000
BREATH_STEP_MS = 40
LOW_SOC = 10
LOW_EVERY_MS = 10000
LOW_BLINK_MS = 150          # 3 x (150 on, 150 off) at the start of each period
CYCLE_MS = 700              # one light (Capsule): c1, c2, c3, dark, this long each
_breath_at = 0
_batt = None
_soc = 100
_soc_ms = 0


def _breath_level(now_ms):
    import math
    s = (math.sin(2 * math.pi * (now_ms % BREATH_MS) / BREATH_MS) + 1) / 2
    return BREATH_LO + (BREATH_HI - BREATH_LO) * s


def _scale(c, k):
    # leds.py has no per-colour scale helper (Leds.breathe fills one colour).
    return (int(c[0] * k), int(c[1] * k), int(c[2] * k))


def _status_pixels(code, linked, soc, now_ms):
    if soc <= LOW_SOC:
        ph = now_ms % LOW_EVERY_MS
        if ph < 6 * LOW_BLINK_MS and (ph // LOW_BLINK_MS) % 2 == 0:
            return (RED,) * leds.num
    k = _breath_level(now_ms) if linked else BREATH_HI
    if leds.num == 1:   # the dark 4th slot marks where c1 starts
        slot = (now_ms // CYCLE_MS) % 4
        return (_scale(code[slot], k) if slot < 3 else OFF,)
    return tuple(_scale(c, k) for c in code)


def _claimed(now_ms):
    """New cls taken: hold the lights green ~600 ms (the wand's claim check),
    drawn by _status_tick so nothing blocks; status resumes after."""
    global _claim_until
    _claim_until = time.ticks_add(now_ms, 600)
    _invalidate()


def _status_tick(now_ms):
    global _last_status, _breath_at, _soc, _soc_ms, _claim_until
    if _claim_until is not None:
        if time.ticks_diff(_claim_until, now_ms) > 0:
            if _last_status != "claim":
                _last_status = "claim"
                leds.fill(GREEN)
            return
        _claim_until = None
        _invalidate()
    if (_last_status is not None
            and time.ticks_diff(now_ms, _breath_at) < BREATH_STEP_MS):
        return
    _breath_at = now_ms
    if time.ticks_diff(now_ms, _soc_ms) > SOC_REFRESH_MS:
        _soc_ms = now_ms
        _soc = _read_soc(_batt, _soc)
    state = _status_pixels(splat.code, splat.connected, _soc, now_ms)
    if state == _last_status:
        return
    _last_status = state
    for i in range(len(state)):
        leds.np[i] = state[i]
    leds.np.write()


# ── Boot ──
def _boot():
    print("\n" + "=" * 50)
    print("  Mini Splat Companion %s  (hub type %s)" % (MINI_VERSION, HUB_TYPE))
    print("=" * 50)
    leds.fill(_scale(WHITE, FIXED_BRIGHTNESS))   # MULTIPLIER is set after the radio
    # Radio first (the prewarm above already claimed it; init() keeps it).
    enow = ESPNowManager()
    try:
        enow.init()
    except Exception as e:
        print("  [WARN] ESP-NOW:")
        sys.print_exception(e)
    import device_cfg    # after the radio claim
    import brightness
    brightness.set_multiplier(FIXED_BRIGHTNESS)   # where the wand calibrates
    global cfg
    cfg = device_cfg.load()
    enow.cls = cfg.get("cls")
    enow.status_extra = _status_extra

    batt = None
    last_soc = 100
    if not HUB_CONFIG["has_battery"]:
        print("  Battery: none on %s (no level, no low-battery blinks)" % HUB_TYPE)
    else:
        try:
            batt = MAX17048(i2c)
            v, s = batt.read_all()
            last_soc = max(0, min(100, int(s)))
            print("  Battery: %.2fV, %.1f%%" % (v, s))
        except Exception as e:
            print("  [WARN] Battery (no MAX17048 answered at 0x36):")
            sys.print_exception(e)
            batt = None
    if batt is not None:
        enow.set_status_provider(lambda b=batt: int(b.soc), kind=STATUS_KIND)
    else:
        enow.set_status_provider(lambda: None, kind=STATUS_KIND)

    global splat
    import mini_splat
    splat = mini_splat.MiniSplat()
    splat.code = _id_code()
    splat.splat_code = _splat_id_code()
    print("  Splat: first Splat found by name (no pairing kept)")
    _emit({"type": "identity", "device": "splat_mini", "version": MINI_VERSION,
           "hub": HUB_TYPE, "games": sorted(list(BUILTIN_GAMES) + game_store.slugs())})
    leds.off()
    return enow, batt, last_soc


GRACE_S = 2     # as the Wand: a Ctrl-C window before main() takes the board


def _boot_grace(drain):
    print("# booting -- Ctrl-C within %ds to stay at the REPL" % GRACE_S)
    for _s in range(GRACE_S * 4):
        drain.drain()
        time.sleep_ms(250)


def main():
    global _pending_push
    import stdin_drain
    drain = stdin_drain.Drainer()
    _boot_grace(drain)
    global _batt, _soc, _soc_ms
    enow, _batt, _soc = _boot()
    batt = _batt
    last_hb = time.ticks_ms()
    _soc_ms = last_hb

    # A game pushed over USB (ChatBroadcast) soft-resets and is named here.
    just = game_store.take_last_pulled()
    if just:
        print("  Launching just-pulled game: %s" % just)
        _launch_game(just, enow, batt)

    print("\n  Waiting: Splat link, start_game / code_push over ESP-NOW\n")
    try:
        while True:
            now = time.ticks_ms()
            if time.ticks_diff(now, last_hb) >= HEARTBEAT_MS:
                last_hb = now
                _emit({"type": "heartbeat", "up": now})
            drain.tick()
            time.sleep_ms(1)    # every iteration, ahead of the `continue` below

            if _pending_push is not None:
                slug, host, replace = _pending_push
                _pending_push = None
                if enow.is_active:
                    _pull_and_launch(enow, slug, host, batt, replace)
                else:
                    _flash(RED)
                continue

            if splat.take_connect():
                print("  Splat connected")
                _flash(BLUE, 2)
            if splat.take_settled():     # ID code on the Splat once the link holds
                splat.glow()
            for i, ev in splat.poll():
                if ev == "press":
                    _invalidate()
                    leds.fill(WHITE)
                    time.sleep_ms(120)
                    leds.off()

            result = _check_broadcast(enow, batt)
            if result == "stop":
                if enow.is_active:
                    enow.send_stop_all_peers()
                    enow.clear_peers()
                print("  Reset via broadcast")
            elif isinstance(result, tuple) and result[0] == "start_game":
                if enow.is_active:
                    enow.send_stop_all_peers()
                    enow.clear_peers()
                _launch_game(result[1], enow, batt)

            _status_tick(now)
    finally:
        splat.close()
        leds.off()


main()
