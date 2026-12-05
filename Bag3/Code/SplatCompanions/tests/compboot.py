"""Boot harness for the Splat companion tests (CPython, off-device).

Copies SplatCompanions/ to a temp "flash", loads main.py under the shared
stubs on wandsim's virtual clock, and runs main.main() in a simulated thread
with a fake ESP-NOW radio and fake BLE Splats (tools/devtests/wandsim.py,
imported, not edited). Modelled on tools/devtests/wandboot.py, which is
wand-specific.

boot() returns a Boot with: m (the main module), comp (the companion's
wandsim.Wand: radio + BLE), ctl (a controller on the same bus), sim, bus,
order (every module imported from the start of main.py, in order) and
run(ms) / out() / emitted(type) helpers.
"""
import importlib.abc
import importlib.machinery
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
COMP_DIR = os.path.dirname(HERE)
DEVTESTS = os.path.join(os.path.dirname(COMP_DIR), "tools", "devtests")
sys.path.insert(0, DEVTESTS)
import wandsim  # noqa: E402

TMP = tempfile.mkdtemp(prefix="compboot-")
FLASH = os.path.join(TMP, "flash")
shutil.copytree(COMP_DIR, FLASH, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.md"))
os.chdir(FLASH)
for p in list(sys.path):
    if p in (wandsim.WAND_DIR, wandsim.WAND_LIB, wandsim.STUBS):
        sys.path.remove(p)
sys.path.insert(0, FLASH)
sys.path.insert(0, os.path.join(FLASH, "lib"))
sys.path.insert(0, wandsim.STUBS)

import traceback  # noqa: E402
sys.print_exception = lambda e, *a: traceback.print_exception(type(e), e, e.__traceback__)

import gc as _gc  # noqa: E402  (MicroPython-only gc calls, as wandboot.py)
_gc.mem_alloc = lambda: 0
_gc.mem_free = lambda: 100_000
_gc.threshold = lambda *a: 0



class _Poll:
    def register(self, *a):
        pass

    def ipoll(self, t=0):
        return iter(())


class _Select:
    """stdin_drain's select: CPython's own select is already loaded, so the
    stub cannot shadow it. Nothing is ever waiting on stdin."""
    POLLIN = 1
    poll = _Poll

GAMES_DIR = os.path.join(FLASH, "games")
MAC_PATH = os.path.join(FLASH, "splat_mac.txt")
CFG_PATH = os.path.join(FLASH, "device.json")

COMP_MAC = "AA:00:00:12:34:58"
CTL_MAC = "CC:00:00:00:7A:3F"
SPLAT_A = "AB:42:00:00:7E:B6"
SPLAT_B = "AB:42:00:00:20:60"

ORDER = []
_WATCH = (FLASH, wandsim.STUBS)
_PATHS = {
    "game_store": {"GAMES_DIR": GAMES_DIR, "LAST_PULLED": GAMES_DIR + "/last_pulled.txt"},
    "game_slots": {"GAMES_DIR": GAMES_DIR, "SLOTS": GAMES_DIR + "/slots.json"},
    # CONNECT_JITTER_MS 0: boots connect as before; the pairing tests set it.
    "mini_splat": {"MAC_PATH": MAC_PATH, "CONNECT_JITTER_MS": 0},
    "device_cfg": {"PATH": CFG_PATH},
    "stdin_drain": {"select": _Select},
}


class _Hook(importlib.abc.MetaPathFinder):
    """Logs every import of a flash or stub module, and points the modules
    that use absolute device paths at the temp flash."""

    def find_spec(self, name, path, target=None):
        spec = importlib.machinery.PathFinder.find_spec(name, path)
        if spec is None or not (spec.origin or "").startswith(_WATCH):
            return None
        ORDER.append(name)
        if name in _PATHS:
            real_exec = spec.loader.exec_module

            def exec_module(module):
                real_exec(module)
                for k, v in _PATHS[name].items():
                    setattr(module, k, v)
            spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, _Hook())


def _purge():
    for name, mod in list(sys.modules.items()):
        f = getattr(mod, "__file__", None) or ""
        if f.startswith(_WATCH):
            del sys.modules[name]


class FakeBatt:
    def __init__(self, soc=80):
        self.soc = soc

    def read_all(self):
        return 3.9, float(self.soc)


class Boot:
    def _cap(self, fn, *a):
        old = sys.stdout
        sys.stdout = self.buf
        try:
            return fn(*a)
        finally:
            sys.stdout = old

    def run(self, ms):
        """Advance virtual time by ms with stdout captured."""
        self._cap(self.sim.run, self.sim.now + ms)

    def out(self):
        return self.buf.getvalue()

    def emitted(self, typ):
        found = []
        for line in self.out().splitlines():
            if line.startswith("{"):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") == typ:
                    found.append(d)
        return found

    def reports(self):
        return [o for _, s, d, o, _ in self.bus.sent(src=COMP_MAC, typ="status_report")]

    def bcast(self, d):
        """Controller broadcast (find_device, status_poll, splat_join ...)."""
        self._cap(self.ctl.enow.broadcast, d)

    def send(self, d):
        """Controller unicast to the companion (set_config, start_game ...)."""
        self._cap(self.ctl.enow.send_to, COMP_MAC, d)

    def splat(self, mac=SPLAT_A):
        return self.comp.ble.periph(mac)


def boot(splats=(SPLAT_A,), pin=None, cfg=None, games=None, batt=80, settle_ms=3000,
         hubtype="splat_mini"):
    """Start main.main() and run settle_ms of virtual time.

    splats: fake Splats in BLE range. pin: text for /splat_mac.txt.
    cfg: dict written to /device.json. games: {slug: source} in /games.
    hubtype: text for /hubtype.txt (splat_mini = XIAO, splat_capsule).
    """
    _purge()
    import ubluetooth
    ubluetooth.reset_fake()
    for f in (MAC_PATH, CFG_PATH, CFG_PATH + ".tmp"):
        if os.path.exists(f):
            os.remove(f)
    shutil.rmtree(GAMES_DIR, ignore_errors=True)
    os.makedirs(GAMES_DIR)
    for slug, text in (games or {}).items():
        with open(os.path.join(GAMES_DIR, slug + ".py"), "w") as f:
            f.write(text)
    with open(os.path.join(FLASH, "hubtype.txt"), "w") as f:
        f.write(hubtype + "\n")
    if pin is not None:
        with open(MAC_PATH, "w") as f:
            f.write(pin)
    if cfg is not None:
        with open(CFG_PATH, "w") as f:
            json.dump(cfg, f)

    sim, bus = wandsim.new_sim()
    comp = wandsim.Wand(sim, bus, COMP_MAC, "companion")
    for mac in splats:
        comp.splat(mac)
    ctl = wandsim.Wand(sim, bus, CTL_MAC, "controller")
    ctl.enow.add_peer(COMP_MAC)
    sim.default_wand = comp
    # The Wand objects imported espnow_manager; forget it so main.py's own
    # import is logged in order.
    _purge()
    del ORDER[:]

    b = Boot()
    b.buf = io.StringIO()
    b.sim, b.bus, b.comp, b.ctl, b.order = sim, bus, comp, ctl, ORDER

    src = open(os.path.join(FLASH, "main.py")).read()
    assert src.rstrip().endswith("\nmain()"), "main.py no longer ends with main()"
    src = src.rstrip()[:-len("main()")]
    m = type(sys)("main")
    m.__file__ = os.path.join(FLASH, "main.py")
    sys.modules["main"] = m
    old = sys.stdout
    sys.stdout = b.buf
    try:
        exec(compile(src, m.__file__, "exec"), m.__dict__)
    finally:
        sys.stdout = old
    sys.modules["network"].WLAN.mac = wandsim.mac_bytes(COMP_MAC)   # get_own_mac()
    m.ESPNowManager = lambda: comp.enow
    comp.enow.init = lambda: ORDER.append("<enow.init>")
    m.MAX17048 = (lambda i2c: FakeBatt(batt)) if batt is not None else _no_batt
    b.m = m
    b.thread = sim.spawn("companion", m.main, comp)
    b.run(settle_ms)
    return b


def _no_batt(i2c):
    raise OSError("no MAX17048")


def read_cfg():
    if not os.path.exists(CFG_PATH):
        return None
    with open(CFG_PATH) as f:
        return json.load(f)


def read_pin():
    if not os.path.exists(MAC_PATH):
        return None
    with open(MAC_PATH) as f:
        return f.read().strip()
