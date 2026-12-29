"""Boots the real main.py from a temp copy, on virtual time, with a fake radio
bus, a fake PN532 on a fake I2C bus, and fake lights and buttons.

    s = Station(games={"mygame": SOURCE}, claimed="7a3f")
    s.controller(script)       a function run as a second radio
    s.sim.at(ms, fn)           press buttons, show cards ...
    s.run(ms)
"""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback

import tlsim
from tlsim import Chain, Pin, wandsim

TMP = tempfile.mkdtemp(prefix="trafficlight-")
FLASH = os.path.join(TMP, "flash")
shutil.copytree(tlsim.SRC, FLASH, ignore=shutil.ignore_patterns("pictures", "tests", "__pycache__"))
GAMES = os.path.join(TMP, "games")
DEVICE = os.path.join(TMP, "device.json")
sys.path[:] = [p for p in sys.path if p != os.path.join(tlsim.SRC, "lib")]
sys.path.insert(0, FLASH)
sys.path.insert(0, os.path.join(FLASH, "lib"))
sys.path.insert(0, wandsim.STUBS)
os.chdir(FLASH)

import gc  # noqa: E402
import machine  # noqa: E402
sys.print_exception = lambda e, *a: traceback.print_exception(type(e), e, e.__traceback__, file=sys.stdout)
gc.mem_free = lambda: 100_000
gc.mem_alloc = lambda: 0

ME = "02:00:00:00:00:AA"           # made-up addresses
CTL = "02:00:00:00:00:BB"
BUTTON = {"red": 1, "yellow": 2, "green": 18}


def ndef(text):
    rec = b"\xD1\x01" + bytes([len(text) + 3]) + b"T\x02en" + text.encode()
    d = b"\x03" + bytes([len(rec)]) + rec + b"\xFE"
    return d + bytes(64 - len(d))


class FakePn532:
    """I2C bus holding a PN532 and, when s.card is set, an NTAG card."""

    def __init__(self, station):
        self.s = station
        self.out = []            # frames waiting to be read
        self.search = False

    def scan(self):
        return [0x24] if self.s.reader_fitted else []

    def writeto(self, addr, frame):
        time.sleep_ms(2)
        if not self.s.reader_fitted:
            raise OSError(19)
        cmd, p = frame[6], bytes(frame[7:-2])
        self.search = False
        self.out = [b"\x01\x00\x00\xFF\x00\xFF\x00"]
        if cmd == 0x02:
            self._reply(cmd, b"\x32\x01\x06\x07")
        elif cmd == 0x14:
            self._reply(cmd, b"")
        elif cmd == 0x4A:
            self.search = True
        elif cmd == 0x40:
            d = ndef(self.s.card or "")
            at = (p[2] - 4) * 4
            self._reply(cmd, b"\x00" + (d + bytes(16))[at:at + 16])

    def _reply(self, cmd, data):
        body = bytes([0xD5, cmd + 1]) + data
        n = len(body)
        f = b"\x01\x00\x00\xFF" + bytes([n, (-n) & 255]) + body + bytes([(-sum(body)) & 255, 0])
        self.out.append(f)

    def readfrom(self, addr, n):
        if not self.s.reader_fitted:
            raise OSError(19)
        if self.search and len(self.out) == 0 and self.s.card is not None:
            self.search = False
            uid = bytes([4]) + ("%-6s" % self.s.card)[:6].encode()
            self._reply(0x4A, b"\x01\x01\x00\x44\x00\x07" + uid)
        if n == 1:
            return b"\x01" if self.out else b"\x00"
        time.sleep_ms(6)
        f = self.out.pop(0)
        return f + bytes(max(0, n - len(f)))


class Restarted(SystemExit):
    pass


class Station:
    def __init__(self, games=None, claimed=None, reader=True, radio=True, keep=False, boot=True):
        for name, mod in list(sys.modules.items()):
            if (getattr(mod, "__file__", None) or "").startswith(TMP):
                del sys.modules[name]
        self.sim, self.bus = tlsim.fresh()
        self.card = None
        self.reader_fitted = reader
        self.restarted = False
        if not keep:
            shutil.rmtree(GAMES, ignore_errors=True)
            os.makedirs(GAMES)
            if os.path.exists(DEVICE):
                os.remove(DEVICE)
        for slug, src in (games or {}).items():
            with open(os.path.join(GAMES, slug + ".py"), "w") as f:
                f.write(src)
        if claimed:
            with open(DEVICE, "w") as f:
                json.dump({"cls": claimed}, f)
        import device_cfg
        import game_slots
        import game_store
        device_cfg.PATH = DEVICE
        game_store.GAMES_DIR = game_slots.GAMES_DIR = GAMES
        game_store.LAST_PULLED = GAMES + "/last_pulled.txt"
        game_slots.SLOTS = GAMES + "/slots.json"
        import espnow
        import network
        network.WLAN.mac = wandsim.mac_bytes(ME)

        def make_radio():
            if not radio:
                raise OSError("WiFi Out of Memory")
            mine = self.bus.radios.get(wandsim.mac_bytes(ME))
            return mine or wandsim.FakeRadio(self.bus, wandsim.mac_bytes(ME))
        espnow.ESPNow = make_radio
        machine.SoftI2C = lambda **k: FakePn532(self)

        def reset():
            self.restarted = True
            raise Restarted()
        machine.reset = reset
        self.shown = []

        def go():
            try:
                import main
                self.main = main
                main.main()
            except Restarted:
                pass
        if boot:
            self.sim.spawn("station", go)

    def controller(self, script, start_ms=0, mac=CTL):
        w = wandsim.FakeRadio(self.bus, wandsim.mac_bytes(mac))
        w.active(True)
        w.add_peer(wandsim.BROADCAST)
        w.add_peer(wandsim.mac_bytes(ME))
        self.ctl = w
        return self.sim.spawn("controller", lambda: script(w), start_ms=start_ms)

    def tell(self, at_ms, msg, times=1):
        """A broadcast at at_ms from a radio nobody else uses."""
        w = self.bus.radios.get(wandsim.mac_bytes(CTL))
        if w is None:
            w = wandsim.FakeRadio(self.bus, wandsim.mac_bytes(CTL))
            w.add_peer(wandsim.BROADCAST)
        for i in range(times):
            self.sim.at(at_ms + i * 60, lambda: w.send(wandsim.BROADCAST, json.dumps(msg), False))

    def press(self, at_ms, name, ms=80):
        self.sim.at(at_ms, lambda: Pin.drive(BUTTON[name], 0))
        self.sim.at(at_ms + ms, lambda: Pin.drive(BUTTON[name], 1))

    def show_card(self, at_ms, text, ms=700):
        self.sim.at(at_ms, lambda: setattr(self, "card", text))
        if ms:
            self.sim.at(at_ms + ms, lambda: setattr(self, "card", None))

    def run(self, until_ms):
        self.sim.run(until_ms)
        return self

    def sent(self, typ):
        return [e[3] for e in self.bus.sent(src=ME, typ=typ)]

    def frames(self, start=0, end=10 ** 9):
        """Distinct light patterns in a time span, e.g. ["100", "111", "100"]."""
        out = []
        for ms, raw in Chain.log:
            p = tlsim.lit(raw)[2:5]
            if start <= ms <= end and (not out or out[-1] != p):
                out.append(p)
        return out


def device_file():
    if not os.path.exists(DEVICE):
        return None
    with open(DEVICE) as f:
        return json.load(f)
