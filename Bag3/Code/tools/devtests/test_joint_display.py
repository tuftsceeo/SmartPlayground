"""Joint plan phase 1, IconDisplay side, booted under the stubs.

Plan: docs_and_design/2026-12-01-joint-plan.md sections 1-6; messages:
docs_and_design/2026-12-joint/message-format.md. Runs the real
Stations/IconDisplay main.main() (and _boot()) from a temp copy, on wandsim's
virtual clock and fake radio, with the display's own espnow_manager.py.
Replaced: the USB editor server, the NFC reader (a script of card texts) and
the I2C bus. The panel is the real icon_matrix over the neopixel stub;
shapes.draw_shape is wrapped to record what Find Me draws.

Covers: claim tag; set_config with and without a matching cls; status_report
fields; Find Me relaunching the interrupted game, once for 3 copies, ignored
from another controller, drawing the default ID; CLASS_ONLY labelling; start
card for a game not installed; device_cfg imported only after the radio.

Run: python3 test_joint_display.py
"""
import importlib.abc
import importlib.machinery
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wandsim  # noqa: E402

SRC = os.path.join(wandsim.BB, "Stations", "IconDisplay")
TMP = tempfile.mkdtemp(prefix="display-joint-")
FLASH = os.path.join(TMP, "flash")
shutil.copytree(SRC, FLASH)
os.chdir(FLASH)
for p in list(sys.path):
    if p in (wandsim.WAND_DIR, wandsim.WAND_LIB, wandsim.STUBS):
        sys.path.remove(p)
sys.path.insert(0, FLASH)
sys.path.insert(0, os.path.join(FLASH, "lib"))
sys.path.insert(0, wandsim.STUBS)

import traceback  # noqa: E402
sys.print_exception = lambda e, *a: traceback.print_exception(type(e), e, e.__traceback__)
import gc as _gc  # noqa: E402
_gc.mem_alloc = lambda: 0
_gc.mem_free = lambda: 100_000
_gc.threshold = lambda *a: 0

DEVICE = os.path.join(FLASH, "device.json")
GAMES = os.path.join(FLASH, "games")
MY_MAC = "B4:3A:45:8A:8F:D8"
CTL = "DC:DA:0C:00:7A:3F"
ORDER = []


class _CfgPath(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name != "device_cfg":
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path)
        real = spec.loader.exec_module

        def exec_module(module):
            real(module)
            module.PATH = DEVICE
            ORDER.append("import:device_cfg")
        spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, _CfgPath())


class FakeServer:
    pending_start_game = None
    exit_reason = None

    def __init__(self, *a, **k):
        pass

    def start(self):
        pass

    def step(self):
        return True

    def release_panel(self):
        pass

    def owns_panel(self, *a):
        return False

    def finish(self):
        pass


class FakeReader:
    """steps: one entry per read_command(); None = no card, else the card
    text, matched as NfcReader matches it. Out of steps: KeyboardInterrupt."""
    steps = []

    def __init__(self, nfc, commands, prefixes=()):
        import nfc_reader
        self.real = nfc_reader.NfcReader(None, commands, prefixes)
        self.commands = commands
        self.n = 0
        self.last_text = None

    def read_command(self, **kw):
        if not FakeReader.steps:
            raise KeyboardInterrupt
        t = FakeReader.steps.pop(0)
        self.last_text = t
        if t is None:
            return None, None
        self.n += 1
        ok = t in self.commands or self.real._match_prefixed(t)
        return (t if ok else None), "UID%d" % self.n


class FakeNfc:
    def __init__(self, *a, **k):
        pass

    def begin(self):
        return 0x92


class FakeI2C:
    def __init__(self, *a, **k):
        pass

    def scan(self):
        import hubtype
        return [hubtype.HUB_CONFIG["nfc_addr"]]


class Run:
    pass


def run(cards, device=None, games=None, ctl_script=None, until_ms=60000):
    """Boot main.main() once on a fresh sim. Returns a Run."""
    for name, mod in list(sys.modules.items()):
        if (getattr(mod, "__file__", None) or "").startswith(FLASH):
            del sys.modules[name]
    if os.path.exists(DEVICE):
        os.remove(DEVICE)
    if device is not None:
        with open(DEVICE, "w") as f:
            json.dump(device, f)
    shutil.rmtree(GAMES, ignore_errors=True)
    os.makedirs(GAMES)
    for slug, text in (games or {}).items():
        with open(os.path.join(GAMES, slug + ".py"), "w") as f:
            f.write(text)
    del ORDER[:]
    import game_store
    game_store.GAMES_DIR = GAMES
    game_store.LAST_PULLED = GAMES + "/last_pulled.txt"
    import network
    network.WLAN.mac = wandsim.mac_bytes(MY_MAC)
    sim, bus = wandsim.new_sim()
    sim.max_ms = 10 ** 7
    import main
    import espnow_manager
    radio = wandsim.FakeRadio(bus, wandsim.mac_bytes(MY_MAC))
    radio.active(True)
    radio.add_peer(wandsim.BROADCAST)
    em = espnow_manager.ESPNowManager()

    def init():
        em.enow, em._active, em._own_mac_str = radio, True, MY_MAC
        ORDER.append("enow.init")
    em.init = init
    main.ESPNowManager = lambda: em
    main.HUB_CONFIG["has_nfc"] = True
    main.machine.SoftI2C = FakeI2C
    import nfc_ws1850s
    nfc_ws1850s.Ws1850sReader = FakeNfc
    import icon_server
    icon_server.IconServer = FakeServer
    main.NfcReader = FakeReader
    main.NFC_POLL_FRAMES = 1
    FakeReader.steps = list(cards)
    import shapes
    drawn = []
    real_draw = shapes.draw_shape
    shapes.draw_shape = lambda panel, shape, rgb: (drawn.append((shape, rgb)), real_draw(panel, shape, rgb))[1]
    r = Run()
    r.m, r.em, r.sim, r.bus, r.drawn, r.shapes = main, em, sim, bus, drawn, shapes
    r.done = False
    r.finds = 0
    real_find = main._find

    def find(enow):
        r.finds += 1
        return real_find(enow)
    main._find = find

    def go():
        try:
            main.main()
        finally:
            r.done = True
    t = sim.spawn("display", go)
    if ctl_script:
        w = wandsim.FakeRadio(bus, wandsim.mac_bytes(CTL))
        w.active(True)
        w.add_peer(wandsim.BROADCAST)
        w.add_peer(wandsim.mac_bytes(MY_MAC))
        sim.spawn("ctl", lambda: ctl_script(w))
    sim.join(t, until_ms)
    return r


def send(w, msg, dst=None):
    w.send(wandsim.mac_bytes(dst) if dst else wandsim.BROADCAST, json.dumps(msg), False)


def three(w, msg):
    for i in range(3):
        if i:
            time.sleep_ms(60)
        send(w, msg)


def mine(r, typ):
    return [x[3] for x in r.bus.sent(src=MY_MAC, typ=typ) if x[2] == "*"]


def device_file():
    if not os.path.exists(DEVICE):
        return None
    with open(DEVICE) as f:
        return json.load(f)


LOG = []
LOOP = '''
import time, test_joint_display as T
def play(nfc, panel, enow):
    T.LOG.append("loop:start")
    end = time.ticks_add(time.ticks_ms(), 8000)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        mt, d, m = enow.poll()
        if mt in ("stop", "start_game"):
            T.LOG.append("loop:exit:" + mt)
            return
        time.sleep_ms(20)
    T.LOG.append("loop:end")
'''
CLASSGAME = '''
CLASS_ONLY = True
def play(nfc, panel, enow):
    enow.broadcast({"type": "gmsg"})
'''
sys.modules.setdefault("test_joint_display", sys.modules[__name__])


def wait(cond):
    while not cond():
        time.sleep_ms(20)


def main_test():
    check = wandsim.Checker()
    idle = [None] * 4

    # claim
    r = run(idle + ["claim@7a3f"] + idle)
    check("claim tag: /device.json holds cls", device_file() == {"cls": "7a3f"}, str(device_file()))
    check("...the radio filter uses it at once", r.em.cls == "7a3f")
    check("...a check glyph", (r.shapes.SHAPE_CHECK, r.m.GREEN) in r.drawn)
    check("...device_cfg imported only after the radio",
          "import:device_cfg" in ORDER and ORDER.index("enow.init") < ORDER.index("import:device_cfg"), str(ORDER))

    # set_config
    SET = {"type": "set_config", "mac": MY_MAC, "cls": "7a3f", "nk": "D1", "sh": "STAR", "co": "TEAL"}
    r = run(idle * 6, device={"cls": "7a3f"},
            ctl_script=lambda w: (time.sleep_ms(3000), send(w, SET, MY_MAC)))
    check("set_config with our cls: applied",
          device_file() == {"cls": "7a3f", "nk": "D1", "sh": "STAR", "co": "TEAL"}, str(device_file()))
    rep = mine(r, "status_report")
    check("...then one status_report with the new fields and v",
          len(rep) == 1 and rep[0].get("nk") == "D1" and rep[0].get("v") == r.m.DISPLAY_VERSION
          and rep[0].get("kind") == "icon_display", str(rep))
    for label, dev, msg in (("from another controller", {"cls": "7a3f"}, dict(SET, cls="bbbb")),
                            ("on an unassigned device", None, SET)):
        r = run(idle * 6, device=dev, ctl_script=lambda w, m=msg: (time.sleep_ms(3000), send(w, m, MY_MAC)))
        check("set_config %s: refused" % label,
              device_file() == dev and not mine(r, "status_report"), str(device_file()))
    # A shape the wand has but shapes.py lacks: sh skipped, the rest applied.
    r = run(idle * 6, device={"cls": "7a3f"},
            ctl_script=lambda w: (time.sleep_ms(3000), send(w, dict(SET, sh="SNOWFLAKE"), MY_MAC)))
    check("set_config with a shape shapes.py lacks (SNOWFLAKE): sh skipped, rest applied, one reply",
          device_file() == {"cls": "7a3f", "nk": "D1", "co": "TEAL"} and len(mine(r, "status_report")) == 1,
          str(device_file()))

    # status in a game, Find Me relaunch
    del LOG[:]
    FIND = {"type": "find_device", "mac": MY_MAC}
    r = run(idle + ["loopgame"] + idle * 3, device={"cls": "7a3f"}, games={"loopgame": LOOP},
            ctl_script=lambda w: (wait(lambda: "loop:start" in LOG), send(w, {"type": "status_poll"}),
                                  time.sleep_ms(4000), three(w, dict(FIND, cls="7a3f"))))
    rep = mine(r, "status_report")
    check("status_report in a game: cls, v and r = running slug",
          rep and rep[0].get("cls") == "7a3f" and rep[0].get("r") == "loopgame"
          and rep[0].get("v") == r.m.DISPLAY_VERSION, str(rep[:1]))
    check("Find Me mid-game: the game exits, restarts from its start and finishes",
          LOG == ["loop:start", "loop:exit:start_game", "loop:start", "loop:end"], str(LOG))
    import device_cfg
    names, co = device_cfg.id_parts(MY_MAC)
    want = [getattr(r.shapes, n) for n in names]
    seq = []
    for shape, rgb in r.drawn:
        if rgb == r.m._ID_RGB[co] and (not seq or seq[-1] != shape):
            seq.append(shape)
    check("...it drew the default ID once through: last 6 digits in the ID colour (%s)" % co,
          seq[:len(want)] == want and len(seq) <= len(want) + 2, "%d glyphs, want %s" % (len(seq), names))
    del LOG[:]
    r = run(idle * 3 + [None] * 80, ctl_script=lambda w: (time.sleep_ms(3000), three(w, FIND)))
    check("Find Me in idle: shown once for 3 copies (no 15 s repeat)", r.finds == 1, str(r.finds))
    r = run(idle * 3 + [None] * 40, device={"cls": "7a3f"},
            ctl_script=lambda w: (time.sleep_ms(3000), three(w, dict(FIND, cls="bbbb"))))
    check("Find Me from another controller: ignored",
          not [d for d in r.drawn if d[0] == want[0]], str(len(r.drawn)))

    # CLASS_ONLY
    r = run(idle + ["classgame"] + idle, device={"cls": "7a3f"}, games={"classgame": CLASSGAME})
    g = mine(r, "gmsg")
    check("CLASS_ONLY game: its broadcasts carry cls; off after",
          g == [{"type": "gmsg", "cls": "7a3f"}] and r.em.class_only is False, str(g))

    # not installed
    r = run(idle + ["nosuchgame"] + idle)
    check("start card, game not installed: red X", (r.shapes.SHAPE_X, r.m.RED) in r.drawn)
    r = run(idle + ["hello there"] + idle)
    check("unknown text that is not a slug: no red X", (r.shapes.SHAPE_X, r.m.RED) not in r.drawn)

    check.finish("joint plan display: OK")


if __name__ == "__main__":
    main_test()
