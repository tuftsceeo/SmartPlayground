"""
Traffic light station, hardware r22
===================================
Board: Seeed XIAO ESP32-C6 on a Seeed LED driver board.
Needs hubtype.txt holding: traffic_light

FIRST DRAFT. Tested only in simulation, never on a real board.

Laid out like the icon display's main.py (Stations/IconDisplay/main.py): the
same boot order, function names and game contract. It differs in the hardware:
six lights and three buttons instead of a panel, and no USB editor.

Cards:    getcode:<game>[@<controller>], <game>, stop, claim@<controller>
Messages: stop, start_game, code_push, status_poll, find_device, set_config, light
Sends:    status_report, light_btn (lib/light_msg.py)
"""

# Radio first, before any other import (AGENTS.md: nothing may allocate before
# the radio claims its memory). ESPNowManager.init() in _boot() finds it active
# and keeps it. Onboard antenna, as in lib/espnow_manager.py.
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

from hubtype import HUB_TYPE
from espnow_manager import ESPNowManager
from nfc_reader import NfcReader, split_prefixed
import game_store
import tl_config as cfg
import traffic

# Games live in /games/<slug>.py and are imported by their bare name.
game_store.ensure_dir()
if game_store.GAMES_DIR not in sys.path:
    sys.path.append(game_store.GAMES_DIR)

# ADDING A GAME: copy it to /games/<slug>.py, or load it from a controller.
#
#   def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):
#
#   nfc    the raw card reader, or None. cards.wants_out(nfc, slug) checks for
#          a stop card
#   leds   the six lights and the buttons (lib/lights.py)
#   enow   the radio. Poll it every loop; return at once on "stop" and
#          "start_game". Polling also moves running fades on
#   buz, accel, batt, net   None: not fitted
#
# play() gets as many of these as it declares. All lights are turned off when
# it ends, also after an error.

leds = None                       # made in _boot(), after the radio
light = None                      # traffic.TrafficLight
i2c = None

_pending_push = None              # (slug, host, replace) from a code_push
_RUNNING = None                   # game running now, for status_report "r"
_reading_idle = False             # a card check with no game running


def is_game(name):
    return bool(name) and game_store.exists(name)


# ---- Running games ---------------------------------------------------------
class _GameRadio:
    """The radio as a game sees it: remembers which game a start_game asked
    for, takes set_config and code_push off its hands, and moves fades on."""

    def __init__(self, enow):
        self._enow = enow
        self.pending_name = None

    def poll(self, timeout_ms=0):
        leds.tick()
        mt, data, mac = self._enow.poll(timeout_ms)
        if mt == "start_game":
            self.pending_name = data.get("name") if isinstance(data, dict) else None
        elif mt == "code_push":
            _queue_push(data)
            return "stop", data, mac            # end the game; main() loads
        elif mt == "set_config":
            _set_config(self._enow, data, mac)
            return None, None, None
        return mt, data, mac

    def recv_blocking(self, timeout_ms=1000):
        return self.poll(timeout_ms)

    def __getattr__(self, attr):
        return getattr(self._enow, attr)


def _is_arity_error(e):
    """True for "wrong number of arguments", not a fault inside the game."""
    msg = str(e)
    return ("positional argument" in msg
            or ("argument" in msg and "given" in msg))


def _start_play(play_func, nfc, radio):
    args = (nfc, leds, None, None, i2c, radio, None, None)
    code = getattr(play_func, "__code__", None)
    n = getattr(code, "co_argcount", None) if code is not None else None
    if n is not None:
        return play_func(*args[:n])
    for k in (8, 7):
        try:
            return play_func(*args[:k])
        except TypeError as e:
            if not _is_arity_error(e):
                raise
    return play_func(*args[:6])


def _unload_game(name):
    if name in sys.modules:
        del sys.modules[name]
    gc.collect()


def _run_games(name, nfc, enow):
    """Run a game, and any game a start_game asks for while it runs. Find Me
    restarts the game it interrupted."""
    global _RUNNING
    light.touch()
    light.release()
    while is_game(name):
        radio = _GameRadio(enow)
        play_func = None
        broke = False
        try:
            gc.collect()
            leds.reset()
            leds.presses()                      # drop presses from before
            play_func = getattr(__import__(name), "play")
            enow.class_only = getattr(sys.modules[name], "CLASS_ONLY", False) is True
            _RUNNING = name
            print("  Game: %s" % name)
            _start_play(play_func, nfc, radio)
        except Exception as e:
            # A game is often freshly written by a chatbot, so an error in one
            # is expected: show it and carry on.
            broke = True
            print("  [FAIL] game %s:" % name)
            sys.print_exception(e)
        finally:
            enow.class_only = False
            _RUNNING = None
            leds.reset()                        # all off, whatever happened
        next_name = radio.pending_name
        play_func = None
        radio = None
        _unload_game(name)
        if broke:
            light.draw()
            traffic.failed(leds)
        if next_name == "finddevice":
            next_name = _find(enow)
            if next_name is None and not broke:
                next_name = name
        name = next_name
    leds.presses()                              # drop presses meant for the game
    light.touch()
    light.draw()


# ---- Messages --------------------------------------------------------------
def _queue_push(data):
    global _pending_push
    _pending_push = (data.get("slug") or "", data.get("host") or "",
                     data.get("replace") or "")


def _status_extra():
    """status_report fields beyond battery, rssi and kind."""
    import game_slots
    import device_cfg
    d = game_slots.report(HUB_TYPE)
    d.update(device_cfg.status())
    if _RUNNING:
        d["r"] = _RUNNING
    d["v"] = cfg.VERSION
    return d


def _set_config(enow, data, mac):
    """Nickname and ID color from our own controller, then one status_report.
    No shape is ever stored: six lights cannot show one."""
    import device_cfg
    if device_cfg.set_config(data, lambda v: False):
        enow.broadcast_status_report(None, enow.get_rssi(mac))
    else:
        print("  set_config refused: %r" % (data,))


def check_messages(enow):
    """One radio message. Returns "stop", ("start_game", name) or None."""
    mt, data, mac = enow.poll()
    if mt == "stop":
        return "stop"
    if mt == "start_game":
        name = data.get("name")
        if name == "finddevice" or is_game(name):
            return ("start_game", name)
        # Usually a game for the wands: not a failure here.
        print("  no game %r on this station" % name)
    elif mt == "code_push":
        _queue_push(data)
    elif mt == "set_config":
        _set_config(enow, data, mac)
    elif mt == "raw" and isinstance(data, dict) and data.get("type") == "light":
        import light_msg
        light_msg.on_message(enow, light, data)
    return None


def _find(enow):
    """Find Me: all six in this station's ID color for FIND_MS. Polls, so the
    controller's repeat copies are used up here. Returns None when it ran its
    course, "" on stop or code_push, or the game a start_game named."""
    import device_cfg
    from espnow_manager import get_own_mac
    _names, co = device_cfg.id_parts(get_own_mac())
    light.touch()
    traffic.find(leds, co if co in cfg.COLORS else "WHITE")
    start = time.ticks_ms()
    nxt = None
    while time.ticks_diff(time.ticks_ms(), start) < cfg.FIND_MS:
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
        time.sleep_ms(cfg.LOOP_MS)
    leds.clear()
    return nxt


# ---- Loading games ---------------------------------------------------------
def _load_game(enow, slug, host_id, replace=""):
    """Get a game from a controller over the radio (lib/espnow_code.py). On
    success the board restarts, which gives the game a clean heap, and main()
    starts it. Otherwise two pulses, then back to the traffic light: amber when
    the controller is busy or has no such game, red for everything else."""
    light.touch()
    light.release()
    ok = False
    if enow.is_active:
        import espnow_code
        import game_slots
        print("  Loading %r from controller %r" % (slug, host_id))
        gc.collect()
        traffic.loading(leds, 0, 1)
        try:
            ok = espnow_code.receive(enow, slug=slug, hubtype=HUB_TYPE,
                                     on_progress=lambda got, total: traffic.loading(leds, got, total),
                                     verbose=True, host_id=host_id)
        except Exception as e:
            print("  [FAIL] loading:")
            sys.print_exception(e)
    if ok is True:
        name = (espnow_code.LAST_STATS or {}).get("name") or slug
        game_store.set_last_pulled(name)
        game_slots.record(name, replace)
        traffic.worked(leds)
        leds.clear()
        machine.reset()
    print("  Loading did not work: %s" % ok)
    light.draw()
    if ok in ("norequest", "busy"):
        traffic.busy(leds)
    else:
        traffic.failed(leds)


# ---- Start up --------------------------------------------------------------
def _stay_awake_in_card_checks(nfc, enow):
    """The PN532 driver waits in _wait_ready(). Give it the same wait, but
    answer the buttons in between, so a press shows at once while the station
    looks for a card, and keep fades moving. In a game the presses are left for
    the game."""
    addr = nfc.addr
    bus = nfc.i2c

    def wait_ready(timeout=1000):
        start = time.ticks_ms()
        while True:
            try:
                if bus.readfrom(addr, 1)[0] == 0x01:
                    return True
            except OSError:
                pass
            if time.ticks_diff(time.ticks_ms(), start) > timeout:
                return False
            if _reading_idle:
                _answer_buttons(enow)
            leds.tick()
            time.sleep_ms(10)
    nfc._wait_ready = wait_ready


def _find_reader(enow):
    """The PN532, or None. A missing reader costs only the cards."""
    global i2c
    try:
        from nfc_detect import detect
        i2c = machine.SoftI2C(sda=machine.Pin(cfg.I2C_SDA), scl=machine.Pin(cfg.I2C_SCL),
                              freq=cfg.I2C_FREQ)
        nfc, kind, info = detect(i2c)
    except Exception as e:
        print("  [ERR] card reader: %s" % e)
        return None
    if nfc is None:
        print("  [ERR] no card reader; I2C holds %s. Everything else still runs."
              % ([hex(a) for a in info] or "nothing"))
        return None
    print("  Card reader: %s %s" % (kind, info))
    if kind == "pn532":
        _stay_awake_in_card_checks(nfc, enow)
    return nfc


def _boot(quick):
    """Radio, lights, buttons, card reader. quick: no fill, a game starts next.
    Returns (enow, nfc)."""
    global leds, light
    print("\n  Traffic light station, version %s, type %s" % (cfg.VERSION, HUB_TYPE))
    enow = ESPNowManager()
    try:
        enow.init()
        enow.set_status_provider(lambda: None, kind=HUB_TYPE)    # no battery reading
        import game_slots      # after the radio; used by _status_extra
        import device_cfg
        enow.cls = device_cfg.get("cls")
        enow.status_extra = _status_extra
    except Exception as e:
        print("  [WARN] radio:")
        sys.print_exception(e)
    import fsinfo
    fsinfo.report()

    from lights import Lights
    from buttons import Buttons
    leds = Lights(Buttons())
    light = traffic.TrafficLight(leds)
    if not quick:
        traffic.power_on(leds)
    nfc = _find_reader(enow)
    traffic.warn(leds, enow.is_active, nfc is not None)
    return enow, nfc


# ---- No game running -------------------------------------------------------
def _answer_buttons(enow):
    for name in leds.presses():
        light.press(name)
        import light_msg
        light_msg.send_press(enow, name)


def _read_card(reader):
    global _reading_idle
    _reading_idle = True
    try:
        return reader.read_command(timeout=cfg.CARD_WAIT_MS)
    finally:
        _reading_idle = False


def _card(cmd, nfc, enow):
    """Act on a new card. cmd is None for a card this station does not know."""
    light.touch()
    traffic.card_read(leds)
    head, slug, host = split_prefixed(cmd or "")
    if cmd == "stop":
        light.release()
        light.draw()
    elif head == "getcode":
        _load_game(enow, slug, host)
    elif head == "claim" and host:
        import device_cfg
        device_cfg.claim(host)
        enow.cls = host
        print("  Claimed by controller %s" % host)
        traffic.worked(leds)
        light.draw()
    elif is_game(cmd):
        _run_games(cmd, nfc, enow)
    else:
        print("  Card not known here: %r" % cmd)
        traffic.failed(leds)


def main():
    global _pending_push
    just_loaded = game_store.take_last_pulled()
    enow, nfc = _boot(just_loaded is not None)
    reader = None
    if nfc is not None:
        # A load restarts the board, so this list of games cannot go stale.
        reader = NfcReader(nfc, {"stop", "getcode"} | set(game_store.slugs()),
                           prefixes={"getcode", "claim"})
    light.draw()
    last_uid = None
    last_uid_ms = 0
    next_card = time.ticks_ms()

    if just_loaded:
        print("  Starting the game just loaded: %s" % just_loaded)
        _run_games(just_loaded, nfc, enow)

    while True:
        try:
            if _pending_push is not None:
                slug, host, replace = _pending_push
                _pending_push = None
                _load_game(enow, slug, host, replace)

            result = check_messages(enow)
            if result == "stop":
                light.touch()
                light.release()
                light.draw()
            elif result:
                name = result[1]
                if name == "finddevice":
                    name = _find(enow)
                if is_game(name):
                    _run_games(name, nfc, enow)
                    last_uid = None
                else:
                    light.draw()

            _answer_buttons(enow)
            light.tick()
            leds.tick()

            now = time.ticks_ms()
            if reader is not None and time.ticks_diff(now, next_card) >= 0:
                cmd, uid = _read_card(reader)
                now = time.ticks_ms()
                next_card = time.ticks_add(now, cfg.CARD_EVERY_MS)
                if uid is not None:
                    new = uid != last_uid or \
                        time.ticks_diff(now, last_uid_ms) >= cfg.SAME_CARD_MS
                    last_uid = uid
                    last_uid_ms = now
                    if new:
                        _card(cmd, nfc, enow)
                        last_uid_ms = time.ticks_ms()
        except KeyboardInterrupt:
            leds.reset()
            print("\n  Stopped from the keyboard.")
            return
        except Exception as e:
            print("  [ERR] main loop:")
            sys.print_exception(e)
            leds.reset()
            light.draw()
            time.sleep_ms(500)
        time.sleep_ms(cfg.LOOP_MS)


if __name__ == "__main__":
    main()
