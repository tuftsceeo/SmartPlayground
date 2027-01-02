"""
bar_far.py -- the main board's side of the Splats: what they do and what they show
==================================================================================
NOT VERIFIED ON HARDWARE. The Splats hang on the Bluetooth board; this is its picture
of them, over bar_link.

- Presses are counted over there, so a lost EVENT is made up for by the next STATE and
  a copy is not counted twice. After the link was down the count starts anew: presses
  made meanwhile are dropped, not handed out late.
- do() remembers the last color of every spot, and sends it again when the Splat is back.
- While the link is down every Splat counts as lost. When it returns they come back one
  by one, so a restart of the Bluetooth board needs nothing more than that.
"""

import time

import bar_config as cfg
import bar_link as L
from splat_api import COLOR_RGB


class FarSplats:
    """on_press(spot, down), on_up(spot, up), on_addrs(addresses)."""

    def __init__(self, link, on_press, on_up, on_addrs):
        self.link = link
        self._on_press, self._on_up, self._on_addrs = on_press, on_up, on_addrs
        self.up = set()                  # spots whose Splat is connected
        self.down = set()                # and pressed
        self.state = ["free"] * cfg.SPOTS
        self.leds = [bytes(42)] * cfg.SPOTS
        self.marked = None               # the last mark() that came back
        self._mark = 0
        self._looks = [{None: "turnoff"} for _ in range(cfg.SPOTS)]    # part -> color
        self._at = [None] * cfg.SPOTS    # presses and releases so far, modulo 512
        self._out = []                   # [(key, CMD)] for the link, oldest first
        self._pointed = None
        self._white = False
        self._blink_at = 0

    # ─── Orders ───────────────────────────────

    def do(self, spot, name, option=None):
        """Color, sound, note or "note_off"; the name is known to be good."""
        if name in COLOR_RGB:
            if option is None:
                self._looks[spot] = {}
            self._looks[spot][option] = name
            if spot != self._pointed:
                self._color(spot, name, option)
        elif spot in self.up:
            self._queue((spot, "note" if name.startswith("note") or name == "playnote" else "sound"),
                        spot, name, option)

    def dark(self, spot):
        self.do(spot, "note_off")
        self.do(spot, "turnoff")

    def known(self):
        """Has every spot reported since the link came up?"""
        return self.link.up and None not in self._at[:self.link.peer_limit]

    def order(self, spot, name, option=None):
        """"disconnect", "reset"; with bar_link.ALL "pairing"."""
        self._queue((spot, name), spot, name, option)

    def mark(self):
        """`marked` has this number once everything that happened before is here."""
        self._mark = (self._mark + 1) & 255
        self._queue((L.ALL, "mark"), L.ALL, "mark", self._mark)
        return self._mark

    def point(self, spot):
        """This Splat blinks white, for the knob. None: no longer."""
        old, self._pointed = self._pointed, spot
        self._white = False
        self._blink_at = time.ticks_ms()
        if old is not None and old != spot:
            self._show(old)

    def _color(self, spot, name, option):
        if spot not in self.up:
            return
        if option is None:               # it covers the parts
            self._out = [x for x in self._out if x[0][0] != spot or x[0][1] != "part"]
        self._queue((spot, "part" if option else "all", option), spot, name, option)

    def _show(self, spot):
        look = self._looks[spot]
        for part in sorted(look, key=lambda p: p or ""):     # the whole Splat first
            self._color(spot, look[part], part)

    def _queue(self, key, *cmd):
        self._out = [x for x in self._out if x[0] != key]
        self._out.append((key, L.pack_cmd(*cmd)))

    # ─── Every loop ───────────────────────────

    def poll(self):
        """Blink, and hand the orders to the link."""
        now = time.ticks_ms()
        if self._pointed is not None and time.ticks_diff(now, self._blink_at) >= 0:
            self._blink_at = time.ticks_add(now, cfg.POINTER_BLINK_MS)
            self._white = not self._white
            self._color(self._pointed, "turnwhite" if self._white else "turnoff", None)
        while self._out and self.link.send(L.CMD, self._out[0][1], self._out[0][0]):
            self._out.pop(0)

    def lost_link(self):
        """The link is down, or just came up again."""
        for spot in list(self.up):
            self._set(spot, False)
        self._at = [None] * cfg.SPOTS
        self._out = []
        self.state = ["looking" if s != "free" else s for s in self.state]
        self.leds = [bytes(42)] * cfg.SPOTS

    def take(self, kind, d):
        """A message of the link."""
        if kind == L.EVENT:
            spot, down, count = L.unpack_event(d)
            if spot == L.ALL:
                self.marked = count
            else:
                self._count(spot, down, count)
        elif kind == L.STATE:
            spot, state, down, count, leds = L.unpack_state(d)
            if self._at[spot] is None:
                self._at[spot] = self._step(down, count)     # from here on
            self._count(spot, down, count)
            self.state[spot] = state
            self.leds[spot] = leds
            self._set(spot, state == "ready")
        elif kind == L.SPOTS:
            addrs = L.unpack_spots(d)
            self._on_addrs(addrs)

    def _set(self, spot, up):
        if up == (spot in self.up):
            return
        if up:
            self.up.add(spot)
            self._show(spot)
        else:
            if spot in self.down:
                self.down.discard(spot)
                self._on_press(spot, False)
            self.up.discard(spot)
        self._on_up(spot, up)

    def _step(self, down, count):
        """Press number n is step 2n-1, its release 2n."""
        return (2 * count - (1 if down else 0)) & 511

    def _count(self, spot, down, count):
        to, at = self._step(down, count), self._at[spot]
        if at is None:
            return                       # it waited for the link: too old
        missed = (to - at) & 511
        if missed >= 256:
            return                       # an old message, overtaken by a newer one
        self._at[spot] = to
        for k in range(1, missed + 1):
            press = bool((at + k) & 1)
            if press:
                self._set(spot, True)
                self.down.add(spot)
                self._on_press(spot, True)
            elif spot in self.down:
                self.down.discard(spot)
                self._on_press(spot, False)
