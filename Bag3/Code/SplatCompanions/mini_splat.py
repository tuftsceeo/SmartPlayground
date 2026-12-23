"""
mini_splat.py -- the mini's one Splat link, and the `splats` game argument
===========================================================================
Replaces the Wand's card-based pairing (lib/splatpair.py): there is no NFC
here, so the mini connects to the first Splat it sees advertising by name,
after a random wait of up to CONNECT_JITTER_MS so that companions switched on
together do not all try the same Splat at once. Nothing is kept: every boot
starts unpaired, and a failed attempt or a dropped link forgets the Splat and
searches again (user 2026-12-03: a battery swap must just work). A connected
Splat stops advertising (splat_hub.close_all), so another companion cannot
find it. Older builds pinned the Splat in /splat_mac.txt; it is deleted at
boot.

Import only after the radio is up (main.py's prewarm and ESPNowManager.init).
"""

import os
import random
import time

from splat_hub import SplatHub
from splat_api import SplatGroup

MAC_PATH = "/splat_mac.txt"     # older builds' pin; deleted at boot, never read
CONNECT_JITTER_MS = 1500       # random wait before each connect attempt
PAIR_SETTLE_MS = 5000          # link up this long before the ID code is shown
UNIT_DRAIN = 8                 # events taken per poll(), as splatpair.UNIT_DRAIN
GLOW = (0, 12, 24)             # dim blue on the Splat when no ID code is set
# The Splat's 14 LEDs in 3 segments for the companion's ID code (c1, c2, c3).
# Left / middle / right bands, 4/3/3 LEDs, chosen on hardware 2026-12-03 so
# neighbouring colours do not blend in the diffuser (bottom and lower-right
# tips, upper-right and top tips left dark). splatmap on hardware: indexes run clockwise from the lower-left
# arm, each arm an inner (even) + outer (odd) pair: 0-1 lower-left, 2-3 left,
# 4-5 top, 6-7 upper-right, 8-9 right, 10-11 lower-right, 12-13 bottom.
SEGMENTS = ((0, 1, 2, 3), (4, 6, 12), (8, 9, 10))


def _forget_pin():
    try:
        os.remove(MAC_PATH)
        print("  Splat: removed old pairing %s" % MAC_PATH)
    except OSError:
        pass


class MiniSplat:
    def __init__(self):
        _forget_pin()
        self.hub = SplatHub(count=1)
        self.group = SplatGroup(self.hub)
        self._connects = 0
        self._linked_at = None         # ticks of the last connect, until it settles
        self._tried = None             # address of the attempt now running
        self._go_at = None             # ticks when the next attempt may start
        self._in_game = False          # pause_search .. resume_search
        self.code = None               # ID code, 3 RGB tuples (main.py)
        self.splat_code = None         # the same 3 colours in splat_api.COLOR_RGB
        self._base_gate = self.hub._may_scan
        for link in self.hub.links:
            link.scan_gate = self._gate

    def _jitter(self):
        return random.getrandbits(16) % (CONNECT_JITTER_MS + 1)

    def _gate(self, link):
        """scan_gate: called before every new attempt. A Splat already tried
        (the attempt failed or the link dropped) is forgotten, so the hub
        searches again; a newly found one is tried after a random wait.
        During a game there is no search (pause_search), so a dropped link
        retries its own Splat until the game ends."""
        if link.direct:
            if link.mac_address == self._tried and self._in_game:
                return self._base_gate(link)
            if link.mac_address == self._tried:
                print("  Splat: forgetting %s, searching again" % link.mac_address)
                link.direct = False
                link.mac_address = None
                link.addr = None
                self._tried = None
                self._go_at = None
            else:
                now = time.ticks_ms()
                if self._go_at is None:
                    self._go_at = time.ticks_add(now, self._jitter())
                if time.ticks_diff(now, self._go_at) < 0:
                    return False
                if not self._base_gate(link):
                    return False
                self._tried = link.mac_address
                self._go_at = None
                return True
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
        """True once per connect. Nothing is saved: the pairing lasts until
        the link drops or the companion restarts."""
        n = self.hub.links[0].connects
        if n != self._connects:
            self._connects = n
            self._linked_at = time.ticks_ms()
            return True
        return False

    def take_settled(self):
        """True once, PAIR_SETTLE_MS after a connect (take_connect) if the
        link stayed up meanwhile; a drop before then cancels it."""
        if self._linked_at is None:
            return False
        link = self.hub.links[0]
        if not link.ready or link.connects != self._connects:
            self._linked_at = None
            return False
        if time.ticks_diff(time.ticks_ms(), self._linked_at) < PAIR_SETTLE_MS:
            return False
        self._linked_at = None
        return True

    def address(self):
        """This companion's Splat ("AA:BB:..") or None before one is found."""
        return self.hub.links[0].mac_address

    def glow(self):
        """Show the ID code (self.code, 3 RGB) steady in SEGMENTS: one write per
        segment, PAIR_SETTLE_MS after a connect, after a game and after Find Me."""
        u = self.group.unit(0)
        if not u.connected:
            return
        if not self.code:
            u._check(u.link.setLEDsON(GLOW), "glow")
            return
        for seg, c in zip(SEGMENTS, self.splat_code or self.code):
            u._check(u.link.setLEDs(seg, c[0], c[1], c[2]), "glow")

    def after_game(self):
        """A game may leave any Splat state behind: clear it, restore the glow."""
        self.clear()
        self.glow()

    def clear(self):
        """Stop a note still playing, then lights out (this also ends waiting()).
        A noteOff that cannot go out now is sent by a later poll()."""
        self.group.note_off()
        self.group.color("turnoff")

    def pause_search(self):
        """No discovery scan while a game runs: at 100% duty it starved
        ESP-NOW on the C6 (splatpair.pause_search). A Splat with a known
        address still reconnects."""
        h = self.hub
        if h.discovering:
            h.links[0]._stop_scan()
            h.discovering = False
        self._base_gate = lambda link: link.direct and h._may_scan(link)
        self._in_game = True

    def resume_search(self):
        self._base_gate = self.hub._may_scan
        self._in_game = False

    def close(self):
        self.hub.close_all()

    def game_handle(self):
        return GameSplats(self)


class GameSplats:
    """The 'splats' play() argument of a SPLATS_LOCAL game (same shape as
    Wand Module/lib/splatpair.py GameSplats).

    count    1
    unit(i)  the Splat: color / note / note_off / sound / play / waiting
    poll()   ("press", i), ("release", i) or None; call every loop
    """

    def __init__(self, ctl):
        self._ctl = ctl
        self._pending = []
        ctl.clear()                    # no leftover ID code or note in the game
        self._paused = False
        self._pause()

    def _pause(self):
        # The game runs with no Splat yet: search until one connects.
        if not self._paused and self._ctl.connected:
            self._ctl.pause_search()
            self._paused = True

    @property
    def count(self):
        return 1

    def unit(self, i):
        return self._ctl.group.unit(i)

    def poll(self):
        if not self._pending:
            self._pause()
            for i, ev in self._ctl.poll():
                self._pending.append((ev, i))
        if self._pending:
            return self._pending.pop(0)
        return None

    def close(self):
        self._ctl.resume_search()
