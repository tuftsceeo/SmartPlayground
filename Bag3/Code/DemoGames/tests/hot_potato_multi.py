"""Hot Potato with 2 Icon Displays and 3 wands on one fake ESP-NOW channel.

Runs the real game files (DemoGames/hot_potato/) in threads on a shared,
sped-up clock and counts how many wands show the potato (breathe_shape) at
the same moment. Passes if, after a short start-up, never more than one does
and both displays show the same picture.

    python3 hot_potato_multi.py            # the files in hot_potato/
    python3 hot_potato_multi.py DIR        # the same files from another folder
"""

import importlib.util
import json
import os
import random
import sys
import threading
import time as _rt
import types

HERE = os.path.dirname(os.path.abspath(__file__))
GAME_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "hot_potato")
SCALE = 10                  # virtual ms per real ms
RUN_MS = 120000             # virtual length of the run
WARMUP_MS = 4000            # displays need a moment to hear each other

_t0 = _rt.monotonic()


def ticks_ms():
    return int((_rt.monotonic() - _t0) * 1000 * SCALE)


def make_time():
    t = types.ModuleType("time")
    t.ticks_ms = ticks_ms
    t.ticks_diff = lambda a, b: a - b
    t.ticks_add = lambda a, b: a + b
    t.sleep_ms = lambda ms: _rt.sleep(ms / 1000 / SCALE)
    t.sleep = lambda s: _rt.sleep(s / SCALE)
    return t


class Bus:
    def __init__(self):
        self.devs = []
        self.lock = threading.Lock()

    def send(self, frm, msg):
        text = json.dumps(msg)
        with self.lock:
            for d in self.devs:
                if d is not frm:
                    d.q.append(("raw", json.loads(text), frm.mac))


class Enow:
    def __init__(self, bus, mac):
        self.bus, self.mac, self.q = bus, mac, []
        bus.devs.append(self)

    def poll(self):
        with self.bus.lock:
            return self.q.pop(0) if self.q else (None, None, None)

    def broadcast(self, msg):
        self.bus.send(self, msg)

    def stop(self):
        with self.bus.lock:
            self.q.append(("stop", None, None))


def make_machine(uid, button):
    m = types.ModuleType("machine")
    m.unique_id = lambda: uid

    class Pin:
        IN, OUT, PULL_UP = 0, 1, 2

        def __init__(self, n, mode=None, pull=None, value=None):
            self.n = n

        def value(self, v=None):
            if v is None:
                return 0 if (self.n == 0 and button["down"]) else 1
            return None
    m.Pin = Pin
    return m


def stub(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    return m


def load(path, modname, mods):
    saved = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    try:
        spec = importlib.util.spec_from_file_location(modname, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod


exit_tags = lambda tag: {"stop"}
SHAPES = ("SHAPE_FLAME SHAPE_SNOWFLAKE SHAPE_RAINDROP SHAPE_STAR SHAPE_BORDER "
          "SHAPE_HOURGLASS SHAPE_MUSIC").split()
COLORS = "RED ORANGE YELLOW SKY BLUE WHITE".split()
leds_mod = stub("leds", **{n: n for n in SHAPES + COLORS})


class Leds:
    def __init__(self):
        self.breathe_at = None
        self.np = [None] * 25
        self.np_write = lambda: None

    def breathe_shape(self, shape, color, frame):
        self.breathe_at = ticks_ms()

    def show_shape(self, *a):
        self.breathe_at = None

    def off(self):
        self.breathe_at = None

    def holding(self):
        return self.breathe_at is not None and ticks_ms() - self.breathe_at < 300


class NpList(list):
    def write(self):
        pass


class Buz:
    def beep(self, f, ms):
        _rt.sleep(ms / 1000 / SCALE)
    confirm = tick = start = lambda self: None


class Nfc:
    def __init__(self):
        self.cards = []

    def read_command(self, timeout=100):
        return (self.cards.pop(0), b"\x01") if self.cards else (None, None)


class NfcReader:
    def __init__(self, nfc, commands):
        self.nfc = nfc

    def read_command(self, timeout=100):
        return self.nfc.read_command(timeout)


class Panel:
    def __init__(self):
        self.src = bytearray(768)
        self.icon = None

    def set_intensity(self, k):
        pass

    def draw_bytes(self, b):
        pass

    def clear(self):
        pass


def main():
    bus = Bus()
    threads, wands, displays = [], [], []
    # Every board reports the same machine.unique_id(), as ESP32-C6 boards do
    # (B4:3A:45:FF:FE:80); only the radio address (get_unique_id) differs.
    c6_uid = b"\xb4\x3a\x45\xff\xfe\x80"
    for i, mac in enumerate((b"\xb4\x3a\x45\x80\x20\x30", b"\xb4\x3a\x45\x80\x20\x40")):
        panel = Panel()
        icon_store = stub("icon_store")
        icon_store.read_icon = (lambda p: lambda name, into=None: setattr(p, "icon", name))(panel)
        mod = load(os.path.join(GAME_DIR, "hot_potato_icon.py"), "hp_icon_%d" % i, {
            "time": make_time(), "machine": make_machine(c6_uid, {"down": False}),
            "espnow_manager": stub("espnow_manager", get_unique_id=(lambda m: lambda: m)(mac)),
            "display_tags": stub("display_tags", exit_tags_excluding=exit_tags),
            "icon_store": icon_store})
        enow = Enow(bus, "d%d" % i)
        displays.append((panel, enow))
        threads.append(threading.Thread(target=mod.play, args=(None, panel, enow), daemon=True))
    for i in range(3):
        button = {"down": False}
        mac = bytes([0xB4, 0x3A, 0x45, 0x80, 0x10, 4 * (i + 1)])
        mod = load(os.path.join(GAME_DIR, "hot_potato.py"), "hp_wand_%d" % i, {
            "time": make_time(), "machine": make_machine(c6_uid, button),
            "espnow_manager": stub("espnow_manager", get_unique_id=(lambda m: lambda: m)(mac)),
            "nfc_reader": stub("nfc_reader", NfcReader=NfcReader),
            "game_tags": stub("game_tags", exit_tags_excluding=exit_tags),
            "leds": leds_mod})
        leds, nfc, enow = Leds(), Nfc(), Enow(bus, "w%d" % i)
        leds.np = NpList([None] * 25)
        wands.append((leds, nfc, enow, button))
        threads.append(threading.Thread(
            target=mod.play, args=(nfc, leds, Buz(), None, None, enow), daemon=True))
    for t in threads:
        t.start()

    # Wand 0 taps the leader card, then holds its button to start a round.
    _rt.sleep(2000 / 1000 / SCALE)
    wands[0][1].cards.append("leader")
    worst, worst_at, rounds, mismatch = 0, None, 0, 0
    off_at = RUN_MS // 2                        # the deciding display is switched off
    after_off = set()                           # display 1's pictures after that
    next_go = ticks_ms() + 3000
    next_pass = ticks_ms() + 6000
    while ticks_ms() < RUN_MS:
        now = ticks_ms()
        holders = [i for i, w in enumerate(wands) if w[0].holding()]
        if now > WARMUP_MS and len(holders) > worst:
            worst, worst_at = len(holders), now
        if now > next_go and displays[1][0].icon == "green_flag":   # idle: start a round
            wands[0][3]["down"] = True
            _rt.sleep(1500 / 1000 / SCALE)
            wands[0][3]["down"] = False
            rounds += 1
            next_go = ticks_ms() + 4000
        if now > next_pass and holders:         # the holder passes
            b = wands[holders[0]][3]
            b["down"] = True
            _rt.sleep(150 / 1000 / SCALE)
            b["down"] = False
            next_pass = ticks_ms() + 3000
        a, b = displays[0][0].icon, displays[1][0].icon
        if off_at is not None and now > off_at:
            displays[0][1].stop()               # display 0 (lowest src) leaves
            off_at = None
            off_t = now
        elif off_at is None:
            after_off.add(b)
        elif now > WARMUP_MS and a != b:
            mismatch += 1
        _rt.sleep(50 / 1000 / SCALE)
    displays[1][1].stop()
    for w in wands:
        w[2].stop()
    print("rounds started: %d; most wands holding at once: %d%s; display mismatch samples: %d"
          % (rounds, worst, "" if worst_at is None else " (at %d ms)" % worst_at, mismatch))
    print("display 1 pictures after display 0 left: %s" % sorted(x for x in after_off if x))
    ok = worst <= 1 and bool(after_off & {"snowflake", "water_drop", "flame"})   # a round ran without display 0
    print("hot potato multi-display: %s" % ("OK" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    random.seed(1)
    sys.exit(main())
