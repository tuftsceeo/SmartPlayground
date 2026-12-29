"""
bench.py -- the bring-up tests, for the first time on real parts.

Copy this file to the board next to main.py. Press Ctrl-C at the serial prompt
to stop main.py, then:

    import bench
    bench.run(1)          one test. Each ends with PASS or FAIL
    bench.report()        all results so far

Do them in order, before closing the case. Lights start at 24 of 255, and
every test goes through the same current limit as the station.

BEFORE PLUGGING IN USB: battery switch off.
Tests 8, 9 and 11 need the battery, so no USB: run(8) sets up the next start,
then says what to do. Afterward plug USB back in and call run(8) again.
"""

import json
import time

import tl_config as cfg
from lights import Lights, SIDES, PLACES

LOG = "/bench.json"
MAIN = "/main.py"
KEPT = "/main_kept.py"

# The radio must start before any other import (AGENTS.md).
RADIO_FIRST = """try:
    import network, espnow
    network.WLAN(network.STA_IF).active(True)
    espnow.ESPNow().active(True)
except Exception as e:
    print("radio:", e)
"""

STEPS = (24, 60, 100, 150, 200, 255)     # power for test 8
SHOW_MS = 60000                          # test 9
HEAT_MS = 30 * 60000                     # test 11
USB_POWER = 24

_leds = None
_reader = None


# ---- helpers ---------------------------------------------------------------
def _lights(power=USB_POWER):
    global _leds
    from buttons import Buttons
    if _leds is None or _leds.bench_power != power:
        _leds = Lights(Buttons(), power=power)
        _leds.bench_power = power
    _leds.reset()
    _leds.presses()
    return _leds


def _nfc():
    """The card reader, or None."""
    global _reader
    if _reader is None:
        import machine
        from nfc_detect import detect
        bus = machine.SoftI2C(sda=machine.Pin(cfg.I2C_SDA), scl=machine.Pin(cfg.I2C_SCL),
                              freq=cfg.I2C_FREQ)
        nfc, kind, info = detect(bus)
        if nfc is None:
            print("  I2C holds %s, no card reader." % ([hex(a) for a in info] or "nothing"))
            return None
        print("  Found %s at %s" % (kind, hex(nfc.addr)))
        _reader = nfc
    return _reader


def _radio():
    from espnow_manager import ESPNowManager
    enow = ESPNowManager()
    try:
        enow.init()
    except Exception as e:
        print("  Radio error: %s" % e)
    return enow


def _read(nfc, timeout=300):
    from nfc_reader import read_ndef_text
    return read_ndef_text(nfc, timeout=timeout)


def _ask(question):
    return input("  " + question + " ").strip().lower()


def _yes(question):
    while True:
        a = _ask(question + " (y/n)")
        if a[:1] in ("y", "n"):
            return a[0] == "y"


def _number(question):
    while True:
        try:
            return float(_ask(question))
        except ValueError:
            print("  A number, please.")


def _load():
    try:
        with open(LOG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(key, value):
    d = _load()
    d[key] = value
    with open(LOG, "w") as f:
        json.dump(d, f)


# ---- 1 to 7 and 10: on USB -------------------------------------------------
def _color_names():
    leds = _lights()
    side = "a" if 0 in cfg.CHAIN["a"] else "b"
    place = PLACES[cfg.CHAIN[side].index(0)]
    seen = ""
    for c in ("RED", "GREEN", "BLUE"):
        leds.set(side, place, c)
        seen += (_ask("One light is on. Its color? r, g, b, or n for nothing:") or "n")[0]
    print("  Asked for r, g, b. You saw %s." % ", ".join(seen))
    if seen == "rgb":
        return True, ""
    if seen == "grb":
        other = "GRB" if cfg.LED_ORDER == "RGB" else "RGB"
        return False, 'in tl_config.py set LED_ORDER = "%s", then run test 1 again' % other
    if seen == "nnn":
        return False, ("check the switch inside the driver board, 5 V, and that data goes to DI, "
                       "not DO. Then try LED_TIMING = 0 in tl_config.py")
    return False, "write down what you saw: this order is not in ORDERS in tl_config.py"


def _chain_order():
    leds = _lights()
    found = {}
    bad = 0
    print("  Side A is the side of the first light in the chain.")
    for n in range(cfg.LED_COUNT):
        for side in SIDES:
            if n in cfg.CHAIN[side]:
                want = side + PLACES[cfg.CHAIN[side].index(n)][0]
                leds.clear()
                leds.set(side, PLACES[cfg.CHAIN[side].index(n)], "WHITE")
        got = _ask("Light %d of 6. Where? side a or b, then t, m or b (like at, bm):" % (n + 1))
        found[got] = n
        if got != want:
            bad += 1
            print("  Expected %s." % want)
    if not bad:
        return True, ""
    try:
        t = [tuple([found[s + p[0]] for p in PLACES]) for s in SIDES]
        return False, 'in tl_config.py set CHAIN = {"a": %s, "b": %s}, then run test 2 again' % (t[0], t[1])
    except KeyError:
        return False, "some places were named twice or not at all: run test 2 again"


def _buttons():
    leds = _lights()
    bad = []
    for name, _gpio in cfg.BUTTONS:
        for part in ("at its left end", "in the middle", "at its right end"):
            print("  Press the %s bar once, %s." % (name.upper(), part))
            leds.presses()
            got = []
            start = time.ticks_ms()
            while not got and time.ticks_diff(time.ticks_ms(), start) < 15000:
                got += leds.presses()
                time.sleep_ms(5)
            start = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), start) < 700:
                got += leds.presses()
                time.sleep_ms(5)
            print("    got: %s" % (", ".join(got) or "nothing"))
            if got != [name]:
                bad.append("%s %s: %s" % (name, part, ", ".join(got) or "nothing"))
    return not bad, "; ".join(bad) + ". Counted twice: raise DEBOUNCE_MS. Nothing: check that end's switch"


def _card():
    nfc = _nfc()
    if nfc is None:
        return False, "check the reader's switches (I2C) and its 3V3"
    print("  Hold a card on the reader.")
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < 20000:
        text, uid = _read(nfc)
        if uid:
            print("  Card text: %r" % text)
            return text is not None, "the card was found but has no text: try another card"
        time.sleep_ms(50)
    return False, "no card seen in 20 s"


def _cap():
    nfc = _nfc()
    if nfc is None:
        return False, "no card reader: do test 4 first"
    leds = _lights()
    good = 0
    print("  Put the printed cap on. Tap a card flat on top 10 times.")
    print("  Lift it when the lights turn green, or after 5 s.")
    for n in range(10):
        start = time.ticks_ms()
        ok = False
        while not ok and time.ticks_diff(time.ticks_ms(), start) < 5000:
            ok = _read(nfc)[0] is not None
        good += ok
        print("    tap %d: %s" % (n + 1, "read" if ok else "NOT read"))
        leds.set_all("GREEN" if ok else "OFF")
        if ok:
            while _read(nfc)[1] is not None:
                time.sleep_ms(50)
        leds.clear()
    _save("range_mm", _number("How far above the cap does a card still read, in mm?"))
    return good == 10, "%d of 10 read. The cap may need to be thinner" % good


def _presses_in_reads():
    nfc = _nfc()
    if nfc is None:
        return False, "no card reader: do test 4 first"
    leds = _lights()
    print("  Leave a card on the reader. For 20 s press the bars quickly, one at a")
    print("  time, and COUNT your presses. Starts when the green light is on.")
    time.sleep_ms(3000)
    leds.presses()
    leds.set("both", "bottom", "GREEN")
    got = in_read = longest = 0
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < 20000:
        t0 = time.ticks_ms()
        _read(nfc)
        longest = max(longest, time.ticks_diff(time.ticks_ms(), t0))
        n = len(leds.presses())
        got += n
        in_read += n
        time.sleep_ms(5)
        got += len(leds.presses())
    leds.clear()
    mine = int(_number("Time is up. How many presses did you count?"))
    print("  Station: %d, %d of them during a card read. You: %d. Longest read %d ms."
          % (got, in_read, mine, longest))
    if in_read == 0:
        return False, "no press fell in a card read: run it again and press faster"
    return got == mine, "%d lost or extra. Extra: raise DEBOUNCE_MS" % (mine - got)


def _messages():
    enow = _radio()
    if not enow.is_active:
        return False, "the radio did not start: power off and on, and make this the first test you run"
    leds = _lights()
    nfc = _nfc()
    print("  From a wand or controller send a stop, then start any game. 90 s.")
    need = ["stop", "start_game"]
    start = time.ticks_ms()
    step = next_read = 0
    while need and time.ticks_diff(time.ticks_ms(), start) < 90000:
        kind, _data, _mac = enow.poll()
        if kind in need:
            need.remove(kind)
            print("    %s arrived" % kind)
        ms = time.ticks_diff(time.ticks_ms(), start)
        if ms // 1000 != step:
            step = ms // 1000
            leds.set_all(("RED", "GREEN", "BLUE")[step % 3], 500)
        leds.tick()
        if nfc is not None and ms >= next_read:
            _read(nfc, 100)
            next_read = ms + 1000
        time.sleep_ms(5)
    leds.reset()
    if nfc is None:
        return False, "no card reader: this test needs it running"
    return not need, "missing: %s. The radio must start first" % ", ".join(need)


def _colors():
    leds = _lights()
    leds.set_side("a", ["RED", "YELLOW", "GREEN"])
    leds.set_side("b", ["AMBER", "ORANGE", "WHITE"])
    print("  Side A: RED, YELLOW, GREEN. Side B: AMBER, ORANGE, WHITE, top to bottom.")
    print("  To change one, type a name and three numbers, like: yellow 255 110 0")
    changed = {}
    while True:
        a = _ask("Change, or Enter when done:").split()
        if not a:
            break
        try:
            name = a[0].upper()
            rgb = tuple([max(0, min(255, int(v))) for v in a[1:]])
            if name not in cfg.COLORS or len(rgb) != 3:
                raise ValueError
        except ValueError:
            print("  Not understood.")
            continue
        cfg.COLORS[name] = changed[name] = rgb
        leds.set_sides(["RED", "YELLOW", "GREEN"], ["AMBER", "ORANGE", "WHITE"])
    for name in changed:
        print('    "%s": %s,' % (name, changed[name]))
    if changed:
        print("  Put these lines in COLORS in tl_config.py.")
    inside = _yes("Indoors: are red, yellow, green and amber easy to tell apart?")
    sun = _yes("And in sunlight?")
    return inside and sun, "hard to tell apart %s" % ("indoors" if not inside else "in sunlight")


# ---- 8, 9 and 11: on battery -----------------------------------------------
_HOW = {
    8: ("All six lights white, brighter with each press. You need a meter in the 5 V line.",
        "GREEN bar: next step (%s of 255). Read the meter at each. RED bar: stop." % ", ".join([str(p) for p in STEPS])),
    9: ("Full brightness, moving colors, radio and card reader running, for 1 minute.",
        "Watch for flicker. RED bar: stop."),
    11: ("The brightest scene the config allows, for 30 minutes. Stay with it.",
         "Measure the case and one heat sink every few minutes. RED bar: stop at once\n"
         "  when it reaches your limit."),
}


def _rename(a, b):
    import os
    try:
        os.stat(a)
        os.rename(a, b)
        return True
    except OSError:
        return False


def _set_up_battery(n):
    print("  " + _HOW[n][0])
    entry = {"at": 0, "done": False}
    if n == 11:
        entry["limit"] = _number("Highest case temperature you allow, in C (agree on this first)?")
        print("  tl_config.POWER is %d. The test means most at the brightness you will use." % cfg.POWER)
    if not _yes("Ready to run this at the next start?"):
        return
    if not _rename(MAIN, KEPT):
        print("  main.py is not on the board, so this cannot be set up.")
        return
    with open(MAIN, "w") as f:
        f.write(RADIO_FIRST + "import bench\nbench.on_battery(%d)\n" % n)
    _save("run%d" % n, entry)
    print("  1. Unplug USB.  2. Turn the battery on.")
    print("  " + _HOW[n][1])
    print("  A restart shows as the normal start up: lights fill from the bottom, then red.")
    print("  3. Battery off, USB in, then bench.run(%d) again." % n)


def on_battery(n):
    """Runs from the temporary main.py. Puts the real one back first, so any
    restart starts the station as normal."""
    _rename(KEPT, MAIN)
    enow = _radio()
    entry = _load().get("run%d" % n) or {}

    def reached(at, done=False):
        entry["at"] = at
        entry["done"] = done
        _save("run%d" % n, entry)
    try:
        {8: _white_steps, 9: _full_show, 11: _heat}[n](enow, reached)
    finally:
        _leds.reset()


def _until(ms, step=None):
    """Waits; False if the red bar was pressed. ms None: until the green bar."""
    start = time.ticks_ms()
    while ms is None or time.ticks_diff(time.ticks_ms(), start) < ms:
        for name in _leds.presses():
            if name == "red":
                return False
            if name == "green" and ms is None:
                return True
        if step:
            step(time.ticks_diff(time.ticks_ms(), start))
        time.sleep_ms(10)
    return True


def _white_steps(enow, reached):
    leds = _lights()
    leds.set("both", "bottom", "GREEN")
    for p in STEPS:
        if not _until(None):
            return
        leds = _lights(p)
        reached(p)
        leds.set_all((255, 255, 255))
    if _until(None):
        reached(STEPS[-1], True)


def _full_show(enow, reached):
    nfc = _nfc()
    leds = _lights(255)
    names = ("RED", "WHITE", "GREEN", "YELLOW", "BLUE", "PINK")
    state = [-1, 0]

    def step(ms):
        if ms // 1000 != state[0]:
            state[0] = ms // 1000
            leds.set_all(names[state[0] % 6], 600)
            enow.broadcast({"type": "light_btn", "b": "bench"})
            if state[0] % 5 == 0:
                reached(state[0])
        enow.poll()
        if nfc is not None and ms >= state[1]:
            _read(nfc, 100)
            state[1] = ms + 1000
    if _until(SHOW_MS, step):
        reached(SHOW_MS // 1000, True)


def _heat(enow, reached):
    leds = _lights(cfg.POWER)
    leds.set_all((255, 255, 255))
    state = [-1]

    def step(ms):
        if ms // 60000 != state[0]:
            state[0] = ms // 60000
            reached(state[0])
    if _until(HEAT_MS, step):
        reached(HEAT_MS // 60000, True)


def _battery_result(n, r):
    unit = {8: "power %d of 255", 9: "%d s", 11: "%d minutes"}[n] % r["at"]
    print("  It got to %s and %s." % (unit, "finished" if r["done"] else "stopped early"))
    restarted = _yes("Did the station restart by itself?")
    if n == 8:
        amps = _number("Highest current on the meter, in A?")
        _save("amps", amps)
        return r["done"] and not restarted and amps < 2.4, \
            "%.2f A at %s. Lower MAX_SUM in tl_config.py" % (amps, unit)
    if n == 9:
        flicker = _yes("Any flicker?")
        return r["done"] and not restarted and not flicker, "lower MAX_SUM or POWER in tl_config.py"
    case = _number("Highest case temperature, in C?")
    sink = _number("Highest heat sink temperature, in C?")
    _save("case_c", case)
    _save("sink_c", sink)
    return r["done"] and not restarted and case <= r["limit"], \
        "case %.0f C, your limit %.0f C, after %s. Lower POWER" % (case, r["limit"], unit)


# ---- 12 to 14 --------------------------------------------------------------
def _again():
    a = run(5)
    b = run(7)
    return a and b, "compare with the results before closing"


def _ten_loads():
    print("  With the station's normal program: load a game from a controller, play it,")
    print("  stop it, load another. 10 times. The restart after each load is normal.")
    ok = _number("How many of the 10 worked?") >= 10
    dark = _yes("After every stop, did only the traffic light stay on?")
    other = _yes("Any other restart?")
    return ok and dark and not other, "write down which step went wrong"


def _hours():
    print("  Leave it in traffic light mode on a full battery until it is empty.")
    h = _number("Hours it ran?")
    _save("battery_hours", h)
    return h > 0, "no result"


TESTS = {
    1: ("Color names", _color_names),
    2: ("Order of the lights", _chain_order),
    3: ("Buttons", _buttons),
    4: ("Card reader", _card),
    5: ("Card through the cap", _cap),
    6: ("Presses during card reads", _presses_in_reads),
    7: ("Radio with lights and reader", _messages),
    8: ("Current at full white (battery)", None),
    9: ("Full brightness (battery)", None),
    10: ("Colors through the windows", _colors),
    11: ("Heat, 30 minutes, case closed (battery)", None),
    12: ("Tests 5 and 7 again, case closed", _again),
    13: ("Ten loads", _ten_loads),
    14: ("Battery hours", _hours),
}


def run(n):
    """One test. True for PASS."""
    if n not in TESTS:
        print("  Tests are 1 to 14.")
        return None
    name, fn = TESTS[n]
    print("\nTEST %d: %s" % (n, name))
    if fn is None:
        r = _load().get("run%d" % n)
        if not r:
            _set_up_battery(n)
            return None
    try:
        ok, fix = fn() if fn else _battery_result(n, r)
    except Exception as e:
        ok, fix = False, "error: %s" % e
    if _leds is not None:
        _leds.reset()
    if fn is None:
        _save("run%d" % n, None)
    _save("test%d" % n, "PASS" if ok else "FAIL")
    print("TEST %d: %s" % (n, "PASS" if ok else "FAIL -- " + fix))
    return bool(ok)


def report():
    d = _load()
    for n in sorted(TESTS):
        print("  %2d  %-42s %s" % (n, TESTS[n][0], d.get("test%d" % n, "-")))
    for key in ("range_mm", "amps", "case_c", "sink_c", "battery_hours"):
        if key in d:
            print("  %s: %s" % (key, d[key]))


print("Bench tests: bench.run(1) to bench.run(14), bench.report()")
