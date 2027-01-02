"""
splat_bar.py -- a wand's or icon display's side of the Splat control bar
========================================================================
DRAFT, NOT VERIFIED ON HARDWARE, and not on any wand yet. For the device's /lib.
Import it only in a game that uses the bar, so after the radio is up.

    from splat_bar import SplatBar
    bar = SplatBar(espnow_mgr, 4, "memory", group="red")     # group: the team tag, or None
    while True:
        kind, data, mac = espnow_mgr.poll()
        for what, n in bar.tick(kind, data, mac):    # every loop, also with no message
            if what == "press":
                bar.color(n, "turnred")
        time.sleep_ms(1)
    bar.close()                                      # always, also when the game is stopped

Events: ("ready", None) the Splats are ours, numbered 0, 1, 2...; all start dark
        ("press", n), ("release", n)
        ("lost", n), ("back", n)     a Splat dropped out, was taken away, or came. Both at
                        once: another Splat has this number now
        ("away", None), ("here", None)     no contact with the bar, and again
        ("off", why)    no Splats, for good: "none" no bar answered, "full" too few
                        are free (bar.free; a bar game may have them), "knob" or
                        "stop" the teacher took them. To ask again: a new SplatBar,
                        and only when a child does something, never by itself.

Colors, sounds and notes have the names of splat_api.py. Everything is repeated until
the bar has it. A color not sent yet is replaced by a newer one, a sound too.
"""

import binascii
import json
import os
import time

BROADCAST = b"\xff\xff\xff\xff\xff\xff"
ASK_MS = 300            # between requests, plus up to 100 so that wands don't collide
LOOK_MS = 300           # bars may answer this long, then one is chosen
BAR_MS = 3000           # the chosen bar does not answer: look again
GIVE_UP_MS = 6000
ALIVE_MS = 5000         # sign of life
AWAY_MS = 3000          # nothing from the bar, or a command not confirmed
CMD_MS = 100            # between repeats of a command
ROOM = 170              # bytes for the actions in one message


def key_number(cls, group, game):
    """16 bits that name a group. bar_relay.py has the same function."""
    n = 5381
    for b in f"{cls or ''}|{group}|{game}".encode():
        n = (n * 33 + b) & 0xFFFF
    return n


def _random(n):
    return int.from_bytes(os.urandom(2), "little") % n


class SplatBar:
    def __init__(self, mgr, count, game, group=None):
        self._mgr = mgr
        if not mgr.is_active:
            mgr.init()
        from espnow_manager import get_own_mac
        self.me = get_own_mac().replace(":", "").lower()
        self.count = count
        self.game = game
        self.group = group
        self.free = None         # with ("off", "full"): how many were free
        self.why = None          # why it is off
        self._key = key_number(mgr.cls, group, game) if group else None
        self._r = 1 + _random(65535)     # this request
        self._bar = None         # the chosen bar's address, 12 hex digits
        self._other = None       # a bar our group should move to
        self._left = None        # the bar it left, until that has answered
        self._offers = {}        # bar -> (serves us already, signal)
        self._a = 0              # share number, 0 = nothing yet
        self._m = 0              # our place in "w"
        now = time.ticks_ms()
        self._began = self._look_at = self._heard = now
        self._ask_at = now
        self._other_at = self._other_end = now
        self._left_at = self._left_end = now
        self._away = False
        self._q = 0              # number of the last bar_state used
        self._sp = ""
        self._there = 0          # bit per Splat: ours and connected
        self._down = 0
        self._n = b""
        self._acts = []          # [Splat, name, option], not sent yet
        self._seq = 0
        self._out = None         # the message that waits for its confirmation
        self._out_at = self._out_since = now
        self._looks = {}         # Splat -> {part or None: color}
        self._events = []

    # ─── For the game ─────────────────────────

    def tick(self, kind=None, data=None, mac=None):
        """Pass on what ESPNowManager.poll() returned. A list of (event, Splat)."""
        now = time.ticks_ms()
        if self.why is None:
            if kind == "raw" and isinstance(data, dict):
                self._take(data, mac.replace(":", "").lower(), now)
            if self.why is None:
                self._work(now)
        out, self._events = self._events, []
        return out

    def splats(self):
        """The Splats that are ours and connected."""
        return [i for i in range(len(self._sp)) if self._there >> i & 1]

    def pressed(self, n):
        return bool(self._down >> n & 1)

    def color(self, splats, name, part=None):
        """splats: a number, a list, or None for all. Kept: a Splat that comes back
        gets its last color again."""
        for i in self._each(splats):
            if part is None:
                self._looks[i] = {}
            self._looks.setdefault(i, {})[part] = name
            self._add(i, name, part, True)

    def sound(self, splats, name):
        for i in self._each(splats):
            self._add(i, name, None, False)

    def note(self, splats, name, hold=False):
        """hold: for as long as that Splat is pressed."""
        for i in self._each(splats):
            self._add(i, name, "hold" if hold else None, False)

    def note_off(self, splats=None):
        self.sound(splats, "note_off")

    def close(self):
        """Give the Splats back. Takes a few ms; without it the bar waits 60 s."""
        if self._bar and self.why is None:
            self._say_bye(self._bar)
        if self._left and self.why is None:
            self._say_bye(self._left)
        for bar in (self._bar, self._other, self._left):
            if bar:
                self._peer(bar, False)
        self.why = self.why or "closed"

    # ─── Sending ──────────────────────────────

    def _each(self, splats):
        if splats is None:
            return range(len(self._sp))
        return [splats] if isinstance(splats, int) else splats

    def _add(self, i, name, option, is_color):
        if not self._a or not 0 <= i < len(self._sp):
            return
        self._acts = [x for x in self._acts if x[0] != i or x[3] != is_color
                      or (is_color and option is not None and x[2] != option)]
        self._acts.append((i, name, option, is_color))

    def _peer(self, bar, on):
        e, mac = self._mgr.enow, binascii.unhexlify(bar)
        try:
            e.add_peer(mac) if on else e.del_peer(mac)
        except Exception:
            pass                 # it was there already, or is not

    def _send(self, bar, sure=False, **d):
        """bar None: to all. sure: wait for the radio's confirmation."""
        if self._mgr.cls:
            d["cls"] = self._mgr.cls
        try:
            return self._mgr.enow.send(binascii.unhexlify(bar) if bar else BROADCAST,
                                       json.dumps(d, separators=(",", ":")), sure)
        except OSError:
            if bar:
                self._peer(bar, True)    # the radio was restarted. If it was only busy: no harm
            return False

    def _request(self, bar):
        d = dict(type="bar_ask", r=self._r, n=self.count, game=self.game, a=self._a)
        if bar:
            d["b"] = bar
        if self.group:
            d["g"] = self.group
        self._send(bar, **d)

    def _ask(self, bar, now):
        self._request(bar)
        self._ask_at = time.ticks_add(now, ASK_MS + _random(100))

    def _say_bye(self, bar):
        for _ in range(3):
            if self._send(bar, True, type="bar_free", b=bar, r=self._r):
                break

    def _next_command(self, now):
        """As many waiting actions as fit in one message, in order."""
        do, size = [], 0
        while self._acts:
            i, name, option, _ = self._acts[0]
            digit = "0123456789ab"[i]
            for x in reversed(do):
                if x[0] == name and (x[2:] or [None])[0] == option:
                    x[1] += digit
                    size += 1
                    break
                if digit in x[1]:
                    x = None             # not past another action of the same Splat
                    break
            else:
                x = None
            if x is None:
                size += len(name) + len(option or "") + 11
                if size > ROOM:
                    break
                do.append([name, digit] + ([option] if option else []))
            self._acts.pop(0)
        self._seq = self._seq % 255 + 1
        self._out = dict(type="bar_cmd", r=self._r, q=self._seq, do=do)
        self._out_since = now
        self._out_at = time.ticks_add(now, -CMD_MS)

    def _work(self, now):
        due = time.ticks_diff(now, self._ask_at) >= 0
        if not self._a and time.ticks_diff(now, self._began) >= GIVE_UP_MS:
            self._stop("none")
        elif self._bar is None:
            if self._offers and time.ticks_diff(now, self._look_at) >= LOOK_MS:
                self._choose(now)
            elif due:
                if not self._offers:
                    self._look_at = now
                self._ask(None, now)
        elif not self._a:
            if time.ticks_diff(now, self._look_at) >= BAR_MS:
                self._peer(self._bar, False)
                self._bar = None
                self._offers = {}
            elif due:
                self._ask(self._bar, now)
        else:
            away = (time.ticks_diff(now, self._heard) >= AWAY_MS
                    or bool(self._out) and time.ticks_diff(now, self._out_since) >= AWAY_MS)
            if away != self._away:
                self._away = away
                self._events.append(("away" if away else "here", None))
                self._ask_at = now
            if due:
                self._ask(self._bar, now)
                if not away:
                    self._ask_at = time.ticks_add(now, ALIVE_MS + _random(500))
            if self._other:
                self._try_other(now)
            if self._left and time.ticks_diff(now, self._left_at) >= 0:
                self._left_at = time.ticks_add(now, ASK_MS)
                self._send(self._left, type="bar_free", b=self._left, r=self._r)
                if time.ticks_diff(now, self._left_end) >= 0:    # it is far away, or off
                    self._peer(self._left, False)
                    self._left = None
            if self._out is None and self._acts:
                self._next_command(now)
            if self._out and time.ticks_diff(now, self._out_at) >= CMD_MS:
                self._out_at = now
                self._send(self._bar, **self._out)

    def _try_other(self, now):
        if time.ticks_diff(now, self._other_end) >= 0:
            self._no_other(now, ASK_MS)
        elif time.ticks_diff(now, self._other_at) >= 0:
            self._other_at = time.ticks_add(now, ASK_MS)
            self._request(self._other)

    def _no_other(self, now, wait):
        self._peer(self._other, False)
        self._other = None
        self._other_at = time.ticks_add(now, wait)

    def _choose(self, now):
        """A bar that serves us or our group, the lowest address first. Else the strongest."""
        best = None
        for bar, (has, signal) in self._offers.items():
            rank = (0, 0, bar) if has else (1, -signal, bar)
            if best is None or rank < best:
                best = rank
        self._bar = best[2]
        self._look_at = self._heard = now
        self._peer(self._bar, True)
        self._ask(self._bar, now)

    def _stop(self, why):
        self.why = why
        self._events.append(("off", why))

    # ─── Receiving ────────────────────────────

    def _take(self, d, bar, now):
        t = d.get("type")
        mine = d.get("to") == self.me and d.get("r") == self._r
        if t == "bar_here":
            if mine and self._bar is None:
                signal = self._mgr.get_rssi(":".join([bar[i:i + 2] for i in range(0, 12, 2)]).upper())
                self._offers[bar] = (d.get("has"), -200 if signal is None else signal)
        elif t == "bar_give" and mine and bar == self._other:
            if d.get("no"):
                self._no_other(now, ALIVE_MS)
            else:
                if self._left:
                    self._peer(self._left, False)
                self._left, self._bar, self._other = self._bar, bar, None
                self._left_at = now
                self._left_end = time.ticks_add(now, BAR_MS)
                self._take_give(d, now)
        elif t == "bar_free" and mine and bar == self._left:
            self._peer(bar, False)
            self._left = None
        elif t == "bar_state" and bar != self._bar:
            if (self._key is not None and d.get("k") == self._key and self._a and bar < self._bar
                    and self._other is None and time.ticks_diff(now, self._other_at) >= 0):
                # Two bars serve our group. Everybody goes to the lower address.
                self._other = bar
                self._other_end = time.ticks_add(now, BAR_MS)
                self._peer(bar, True)
        elif bar == self._bar:
            if t == "bar_give" and mine:
                if d.get("no"):
                    self.free = d.get("f")
                    self._stop(d["no"])
                else:
                    self._take_give(d, now)
            elif t == "bar_state" and self._a and d["a"] == self._a:
                self._heard = now
                self._changes(d)
                w = binascii.unhexlify(d["w"])
                if self._out and self._m < len(w) and w[self._m] == self._out["q"]:
                    self._out = None
            elif t == "bar_free" and (mine or self._a and d.get("a") == self._a):
                if d["why"] == "gone":
                    self._ask_at = now           # the bar restarted: it gives new ones
                    self._ask(self._bar, now)
                else:
                    self._stop(d["why"])

    def _take_give(self, d, now):
        self._heard = now
        self._m = d["m"]
        if d["a"] == self._a:
            self._changes(d)
            return
        for i in range(len(self._sp)):           # other Splats than before
            if self._down >> i & 1:
                self._events.append(("release", i))
        self._a, self._q, self._sp = d["a"], d["q"], d["sp"]
        self._n = binascii.unhexlify(d["n"])     # where counting begins
        self._down, self._there = d["d"], d["c"]
        self._ask_at = time.ticks_add(now, ALIVE_MS + _random(500))
        self._out, self._acts = None, []
        for i in self._looks:
            self._show_again(i)
        self._events.append(("ready", None))

    def _show_again(self, i):
        look = self._looks.get(i, {})
        for part in sorted(look, key=lambda p: p or ""):
            self._add(i, look[part], part, True)

    def _changes(self, d):
        """The difference between this bar_state and the last one, as events."""
        if not 0 < (d["q"] - self._q) & 0xFFFF < 0x8000:
            return                               # a copy, or late
        self._q = d["q"]
        old, self._sp = self._sp, d["sp"]
        n, down, there = binascii.unhexlify(d["n"]), d["d"], d["c"]
        for i in range(len(self._sp)):
            bit = 1 << i
            was = self._down & bit
            presses = (n[i] - (self._n[i] if i < len(self._n) else 0)) & 255
            if there & bit and self._there & bit and old[i:i + 1] != self._sp[i]:
                if was:                          # another Splat took this number
                    self._events.append(("release", i))
                    was = 0
                self._events += [("lost", i), ("back", i)]
            if there & bit and not self._there & bit:
                self._events.append(("back", i))
            for _ in range(presses):
                if was:
                    self._events.append(("release", i))
                self._events.append(("press", i))
                was = True
            if was and not down & bit:
                self._events.append(("release", i))
            if self._there & bit and not there & bit:
                self._events.append(("lost", i))
        self._n, self._down, self._there = n, down, there
