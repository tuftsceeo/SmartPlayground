"""
mini_splat.py -- the mini's one Splat link, and the `splats` game argument
===========================================================================
Replaces the Wand's card-based pairing (lib/splatpair.py): there is no NFC
here, so the mini discovers the first Splat advertising by name, or the one
named in /splat_mac.txt ("AB:42:00:00:7E:B6", optional), and reconnects to
it by address if it drops (lib/splat_hub.py).

Import only after the radio is up (main.py's prewarm and ESPNowManager.init).
"""

import time

from splat_hub import SplatHub
from splat_api import SplatGroup

MAC_PATH = "/splat_mac.txt"
UNIT_DRAIN = 8                 # events taken per poll(), as splatpair.UNIT_DRAIN
GLOW = (0, 12, 24)             # dim blue on the Splat when no ID code is set
# The Splat's 14 LEDs in 3 segments for the companion's ID code (c1, c2, c3).
# Left / middle / right bands of about equal area, per the user's marked photo
# (2026-12-02). splatmap on hardware: indexes run clockwise from the lower-left
# arm, each arm an inner (even) + outer (odd) pair: 0-1 lower-left, 2-3 left,
# 4-5 top, 6-7 upper-right, 8-9 right, 10-11 lower-right, 12-13 bottom.
SEGMENTS = ((0, 1, 2, 3, 13), (4, 5, 6, 11, 12), (7, 8, 9, 10))


def _read_mac():
    try:
        with open(MAC_PATH) as f:
            mac = f.read().strip().upper()
    except OSError:
        return None
    return mac or None


class MiniSplat:
    def __init__(self):
        mac = _read_mac()
        self.hub = SplatHub(count=1, macs=[mac] if mac else None)
        self.group = SplatGroup(self.hub)
        self._connects = 0
        self.code = None               # ID code, 3 RGB tuples (main.py)
        self._base_gate = self.hub._may_scan
        for link in self.hub.links:
            link.scan_gate = self._gate

    def _gate(self, link):
        return self._base_gate(link)

    @property
    def count(self):
        return 1

    @property
    def connected(self):
        return self.group.connected_count > 0

    def poll(self):
        """Service the link. Returns [(0, "press"/"release"), ...]."""
        events = []
        for _ in range(UNIT_DRAIN):
            ev = self.group.poll()
            if ev is None:
                break
            events.append((self.group.last_index, ev))
        return events

    def take_connect(self):
        """True once per (re)connect. The first Splat found is saved to
        MAC_PATH so this companion stays tied to it (delete it to re-pair)."""
        n = self.hub.links[0].connects
        if n != self._connects:
            self._connects = n
            addr = self.address()
            if addr and not _read_mac():
                try:
                    with open(MAC_PATH, "w") as f:
                        f.write(addr)
                    self.hub.pinned[0] = addr
                    self.hub.links[0].pinned = True
                except OSError as e:
                    print("  [WARN] could not save %s: %s" % (MAC_PATH, e))
            return True
        return False

    def address(self):
        """This companion's Splat ("AA:BB:..") or None before one is found."""
        return self.hub.links[0].mac_address or self.hub.pinned[0]

    def glow(self):
        """Show the ID code (self.code, 3 RGB) steady in SEGMENTS: one write per
        segment, only on connect, after a game and after Find Me."""
        u = self.group.unit(0)
        if not u.connected:
            return
        if not self.code:
            u._check(u.link.setLEDsON(GLOW), "glow")
            return
        for seg, c in zip(SEGMENTS, self.code):
            u._check(u.link.setLEDs(seg, c[0], c[1], c[2]), "glow")

    def after_game(self):
        """A game may leave any Splat state behind: clear it, restore the glow."""
        self.group.off()
        self.glow()

    def pause_search(self):
        """No discovery scan while a game runs: at 100% duty it starved
        ESP-NOW on the C6 (splatpair.pause_search). A Splat with a known
        address still reconnects."""
        h = self.hub
        if h.discovering:
            h.links[0]._stop_scan()
            h.discovering = False
        self._base_gate = lambda link: link.direct and h._may_scan(link)

    def resume_search(self):
        self._base_gate = self.hub._may_scan

    def close(self):
        self.hub.close_all()

    def game_handle(self):
        return GameSplats(self)


class GameSplats:
    """The 'splats' play() argument of a SPLATS_LOCAL game (same shape as
    Wand Module/lib/splatpair.py GameSplats).

    count    1
    unit(i)  the Splat: color / note / sound / play / off
    poll()   ("press", i), ("release", i) or None; call every loop
    """

    def __init__(self, ctl):
        self._ctl = ctl
        self._pending = []
        ctl.pause_search()

    @property
    def count(self):
        return 1

    def unit(self, i):
        return self._ctl.group.unit(i)

    def poll(self):
        if not self._pending:
            for i, ev in self._ctl.poll():
                self._pending.append((ev, i))
        if self._pending:
            return self._pending.pop(0)
        return None

    def close(self):
        self._ctl.resume_search()
