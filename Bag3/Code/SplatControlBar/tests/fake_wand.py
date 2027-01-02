"""fake_wand.py -- a wand whose game borrows Splats, with the real wand/splat_bar.py. Import after fakes."""
import sys
import fakes
from fake_air import WLAN, device
sys.path.insert(0, fakes.HERE + "/../wand")
from splat_bar import SplatBar


class Wand:
    def __init__(self, air, n, count, game="memory", group=None, cls=None, every=10):
        self.mgr = device(air, n, cls)
        self.me = "".join(["%02x" % b for b in self.mgr.enow.mac])
        self.want = (count, game, group)
        self.every = every       # ms between two passes of its game
        self.phase = n % every
        self.start()

    def start(self, *want):
        """Its game starts (again), as after a restart: nothing is remembered."""
        self.want = want or self.want
        WLAN.mac = self.mgr.enow.mac
        self.bar = SplatBar(self.mgr, *self.want)
        self.got = []

    def step(self, now):
        if self.mgr.enow.on and now % self.every == self.phase:
            self.got += self.bar.tick(*self.mgr.poll())

    def off(self):
        return [e[1] for e in self.got if e[0] == "off"]

    def ready(self):
        return ("ready", None) in self.got

    def presses(self, i=None):
        return [e for e in self.got if e[0] == "press" and i in (None, e[1])]

    def moves(self, i):
        return [e[0] for e in self.got if e[0] in ("press", "release") and e[1] == i]
