"""
bar_relay.py -- the broker: who has which Splat, and the messages with wands
===========================================================================
NOT VERIFIED ON HARDWARE. Runs on the main board. Messages: SPEC.md section 3.
The other end is wand/splat_bar.py. "Wand" also means an icon display that asks.

A holder has Splats: the running bar game, or a share, lent to one wand or one group.
Its Splats are numbered from 0, whatever their spots. First come, first served.

- A Splat that is lost leaves a gap. After GAP_MS an available Splat takes its number
  and its last color, the oldest gap first. If the lost one is back sooner, it goes on.
- A Splat that is taken away (free()) leaves a hole that nobody fills.
- The colors belong to the number, not to the Splat.

Every message may be lost, come twice or come late:
- a request has a random number r. The same request gets the same answer. Requests
  that ended are remembered, so a late copy cannot bring one back to life.
- a wand sends one command message at a time, numbered q, until it sees that number
  in bar_state. A copy is not carried out again.
- bar_state has the number of presses so far, not the press, and its own number.

poll() must run every loop, and nothing here waits.
"""

import binascii
import json
import os
import time

import bar_config as cfg
from splat_api import ANIMAL_SOUNDS, COLOR_RGB, LED_PARTS, NOTE_VALUES

DIGITS = "0123456789abc"


def key_number(cls, group, game):
    """16 bits that name a group. wand/splat_bar.py has the same function."""
    n = 5381
    for b in f"{cls or ''}|{group}|{game}".encode():
        n = (n * 33 + b) & 0xFFFF
    return n


class Member:
    def __init__(self, who, r, share):
        self.who = who           # the wand's address, 12 hex digits
        self.r = r
        self.share = share
        self.last = 0            # number of its last command message, 1-255
        self.heard = time.ticks_ms()


class Holder:
    """A bar game's Splats; a wand's or group's are a Share."""

    def __init__(self, n):
        self.spots = [None] * n  # by the game's number. None: no Splat
        self.lost = [None] * n   # a gap: when it was lost. None: no gap
        self.looks = [{} for _ in range(n)]      # {part or None: color}
        self.down = 0            # bit per Splat
        self.events = []         # a bar game's: ("press"|"release"|"left"|"joined", number, None)


class Share(Holder):
    def __init__(self, number, key, n):
        super().__init__(n)
        self.number = number
        self.key = key           # (class label, group or None, wand or None, game)
        self.group_key = key_number(key[0], key[1], key[3]) if key[1] else None
        self.presses = bytearray(n)
        self.members = []        # Member or None, by member number
        self.q = 0
        self.due = []            # when bar_state goes out
        self.sent_at = time.ticks_ms()


class Relay:
    """me: the bar's address, 12 hex digits. send(text): broadcast, True if the radio
    took it; it must not wait. do(spot, name, option): act on a Splat; option is a part
    of the LEDs, "hold" or None. cls: the bar's class label or None."""

    def __init__(self, me, send, do, cls=None):
        self.me = me
        self.cls = cls
        self._radio = send
        self._do = do
        self.up = set()          # spots whose Splat is connected
        self.shares = []
        self.members = {}        # address -> Member
        self.game = None         # the bar game's Holder
        self.refused = 0         # commands that make no sense
        self._ended = []         # (address, r, why, free count or None), oldest first
        self._again = []         # (ms, message) to be sent once more
        self._leaving = set()    # spots to be disconnected: not available any more
        self._blind_at = None    # the Splats have only just reported again
        self._number = int.from_bytes(os.urandom(2), "little")   # not 1 again after a restart

    # ─── From the Splats ──────────────────────

    def connected(self, spot, up):
        """A Splat connected, or was lost. Nobody's Splat is dark."""
        h, i = self._holder(spot)
        if up:
            self.up.add(spot)
            self._show(spot, h.looks[i] if h else {})
            if h:
                h.lost[i] = None
                self._tell(h, i, "joined")
            return
        if h:
            self._off(h, i)
            h.lost[i] = time.ticks_ms()
        self.up.discard(spot)
        self._leaving.discard(spot)

    def replaced(self, spot):
        """Another Splat has this spot now. Whoever had the old one has a gap."""
        h, i = self._holder(spot)
        if h:
            self._off(h, i)
            h.spots[i] = None
            if h.lost[i] is None:
                h.lost[i] = time.ticks_ms()
            self._dark(spot)

    def press(self, spot, down):
        h, i = self._holder(spot)
        if h and (down or h.down >> i & 1):      # no release without its press
            self._tell(h, i, "press" if down else "release")

    # ─── From the knob and the bar's program ──

    def free(self, spots, why="knob", leaving=False):
        """Take Splats from whoever has them, the bar game too. leaving: they will be
        disconnected, so nobody gets them."""
        for spot in spots:
            if leaving and spot in self.up:
                self._leaving.add(spot)
            h, i = self._holder(spot)
            if h is None:
                continue
            self._off(h, i)
            h.spots[i] = h.lost[i] = None
            self._dark(spot)
            if h is not self.game and not [1 for k, x in enumerate(h.spots) if x is not None or h.lost[k] is not None]:
                self._end(h, why)

    def switch(self, a, b):
        """Two Splats trade holders, numbers and colors. One may be available or away."""
        (h, i), (g, k) = self._holder(a), self._holder(b)
        if a == b or a in self._leaving or b in self._leaving or not (h or g):
            return
        a_lost, b_lost = h and h.lost[i], g and g.lost[k]
        for x, n in ((h, i), (g, k)):
            if x:
                self._off(x, n)
        if h:
            self._on(h, i, b, b_lost)
        if g:
            self._on(g, k, a, a_lost)
        if not g:
            self._dark(a)
        if not h:
            self._dark(b)

    def stop(self, why="stop"):
        """The knob was held, or "stop" came: everybody loses their Splats."""
        self.end_game()
        for s in list(self.shares):
            self._end(s, why)

    def start_game(self, n):
        """n Splats for a bar game, from the running one too, which then ends. False, and
        nothing changes, if there are too few."""
        self._fill()
        have = len(self._available())
        if self.game:
            have += len([1 for x in self.game.spots if x in self.up])
        if have - self._gaps() < n:      # gaps come first
            return False
        self.end_game()
        self._fill()
        self.game = game = Holder(n)
        for i, spot in enumerate(self._available()[:n]):
            self._on(game, i, spot)
        return True

    def end_game(self):
        game, self.game = self.game, None
        if game:
            for spot in game.spots:
                self._dark(spot)

    def act(self, h, i, name, option=None):
        """Color, sound or note for a holder's number i. A color is kept for a Splat that
        is away."""
        spot = h.spots[i]
        if name in COLOR_RGB:
            if option is not None:
                LED_PARTS[option]
            if option is None:
                h.looks[i] = {}
            h.looks[i][option] = name
        elif name in NOTE_VALUES:
            if option not in (None, "hold"):
                raise ValueError
        elif name not in ANIMAL_SOUNDS and name != "note_off" or option is not None:
            raise ValueError
        if spot in self.up:
            self._do(spot, name, option)

    def label(self, cls):
        """A new class label. Wands of another class hear the bar no longer."""
        self.cls = cls
        for s in list(self.shares):
            if cls and s.key[0] and s.key[0] != cls:
                self._end(s, "old")

    # ─── From the radio ───────────────────────

    def take(self, data, mac):
        """A message, and the sender as ESPNowManager.poll() gives it. False if it is
        not one of ours."""
        if not isinstance(data, dict) or data.get("type") not in ("bar_ask", "bar_cmd", "bar_free"):
            return False
        who, r = mac.replace(":", "").lower(), data.get("r")
        if data["type"] == "bar_free" and data.get("b") != self.me:
            return True                  # another bar's: an answer would never end
        if isinstance(r, int):
            m = self.members.get(who)
            if m and m.r == r:
                m.heard = time.ticks_ms()
            else:
                m = None
            {"bar_ask": self._ask, "bar_cmd": self._cmd, "bar_free": self._bye}[data["type"]](who, r, m, data)
        return True

    def _ask(self, who, r, m, d):
        n, game, group = d.get("n"), d.get("game"), d.get("g")
        if (not isinstance(n, int) or not 1 <= n <= cfg.SPOTS or not isinstance(game, str)
                or not (group is None or isinstance(group, str)) or len(game) + len(group or "") > 60):
            self.refused += 1
            return
        key = (d.get("cls"), group or None, None if group else who, game)
        share = None
        for s in self.shares:
            if s.key == key:
                share = s
        if d.get("b") is None:           # which bars are here?
            self._send(type="bar_here", to=who, r=r, f=len(self._available()),
                       has=1 if share else 0)
            return
        if d["b"] != self.me or self._told_end(who, r):
            return
        if m:
            if d.get("a") != m.share.number:
                self._give(m)            # else it is only a sign of life
            return
        old = self.members.get(who)
        if old:                          # it restarted
            self._leave(old, "old", keep=old.share is share and (group or len(share.spots) == n))
            if share not in self.shares:
                share = None
        if share is None:
            self._fill()                 # gaps come first
            free = self._available()
            if len(free) < n:
                self._refuse(who, r, "full", len(free))
                return
            self._number = (self._number + 1) & 0xFFFF or 1
            share = Share(self._number, key, n)
            self.shares.append(share)
            for i in range(n):
                self._on(share, i, free[i])
        elif not group:
            for i, spot in enumerate(share.spots):   # its game starts from the beginning
                share.looks[i] = {}
                self._dark(spot)
        if None not in share.members:
            if len(share.members) >= cfg.RELAY_MEMBERS_MAX:
                self._refuse(who, r, "full", 0)
                return
            share.members.append(None)
        m = Member(who, r, share)
        share.members[share.members.index(None)] = self.members[who] = m
        self._changed(share)
        self._give(m)

    def _cmd(self, who, r, m, d):
        q, acts = d.get("q"), d.get("do")
        if m is None:
            if not self._told_end(who, r):
                self._send(type="bar_free", to=who, r=r, why="gone")     # the bar restarted
            return
        if not isinstance(q, int) or not 1 <= q <= 255 or not isinstance(acts, list):
            self.refused += 1
            return
        if m.last and not 0 < (q - m.last) & 255 < 128:
            if not m.share.due:          # a copy: it did not hear that we have it
                m.share.due = [time.ticks_ms()]
            return
        m.last = q
        for act in acts:
            try:
                name, numbers = act[0], act[1]
                option = act[2] if len(act) > 2 else None
                for x in numbers:
                    self.act(m.share, int(x, 16), name, option)
            except (ValueError, IndexError, TypeError, KeyError):
                self.refused += 1
        self._changed(m.share)

    def _bye(self, who, r, m, d):
        if m:
            self._leave(m, "bye")
        self._send(type="bar_free", to=who, r=r, why="bye")

    # ─── Shares ───────────────────────────────

    def _holders(self):
        return [self.game] + self.shares if self.game else self.shares

    def _holder(self, spot):
        """(holder, its number for the Splat on this spot) or (None, None)."""
        for h in self._holders():
            if spot in h.spots:
                return h, h.spots.index(spot)
        return None, None

    def _available(self):
        """Connected, and nobody has it. The lowest spot goes first."""
        return [x for x in sorted(self.up - self._leaving) if self._holder(x)[0] is None]

    def _gaps(self):
        """How many gaps of wands wait for a Splat."""
        now = time.ticks_ms()
        return len([1 for s in self.shares for t in s.lost
                    if t is not None and time.ticks_diff(now, t) >= cfg.GAP_MS])

    def _fill(self):
        """Available Splats take the numbers of lost ones, the oldest gap first."""
        now = time.ticks_ms()
        while self._blind_at is None:
            best = None
            for h in self._holders():
                for i, t in enumerate(h.lost):
                    if t is not None:
                        away = time.ticks_diff(now, t)
                        if away >= cfg.GAP_MS and (best is None or away > best[0]):
                            best = (away, h, i)
            free = best and self._available()
            if not free:
                return
            self._on(best[1], best[2], free[0])

    def _tell(self, h, i, what):
        """Something happened to a holder's number i."""
        if what == "press":
            h.down |= 1 << i
        elif what == "release":
            h.down &= ~(1 << i)
        if h is self.game:
            h.events.append((what, i, None))
            return
        if what == "press":
            h.presses[i] = (h.presses[i] + 1) & 255
        self._changed(h)

    def _off(self, h, i):
        """Number i loses its Splat."""
        if h.down >> i & 1:
            self._tell(h, i, "release")
        if h.spots[i] in self.up:
            self._tell(h, i, "left")

    def _on(self, h, i, spot, lost=None):
        """Number i gets this Splat, which may be away since `lost`."""
        h.spots[i] = spot
        if spot in self.up:
            h.lost[i] = None
            self._do(spot, "note_off", None)
            self._show(spot, h.looks[i])
            self._tell(h, i, "joined")
        else:
            h.lost[i] = time.ticks_ms() if lost is None else lost
            if h is not self.game:
                self._changed(h)

    def _changed(self, s):
        now = time.ticks_ms()
        s.q = (s.q + 1) & 0xFFFF
        s.due = [now] + [time.ticks_add(now, ms) for ms in cfg.RELAY_AGAIN_MS]

    def _leave(self, m, why, keep=False):
        """One wand goes. The last one takes the share with it, unless keep."""
        s = m.share
        if why != "quiet":               # a silent one may ask again by itself
            self._remember(m.who, m.r, why)
        del self.members[m.who]
        s.members[s.members.index(m)] = None
        if not keep and not any(s.members):
            self._end(s, why)

    def _end(self, s, why):
        told = False
        for m in s.members:
            if m:
                self._remember(m.who, m.r, why)
                del self.members[m.who]
                told = True
        self.shares.remove(s)
        for spot in s.spots:
            self._dark(spot)
        if told:
            now = time.ticks_ms()
            for ms in (0,) + cfg.RELAY_AGAIN_MS:
                self._again.append((time.ticks_add(now, ms), dict(type="bar_free", a=s.number, why=why, cls=s.key[0])))

    # ─── Splats ───────────────────────────────

    def _show(self, spot, look):
        """These colors and no other."""
        self._do(spot, look.get(None, "turnoff"), None)
        for part in sorted([p for p in look if p]):
            self._do(spot, look[part], part)

    def _dark(self, spot):
        if spot in self.up:
            self._do(spot, "note_off", None)
            self._do(spot, "turnoff", None)

    # ─── Answers ──────────────────────────────

    def _remember(self, who, r, why, free=None):
        self._ended.append((who, r, why, free))
        del self._ended[:-cfg.RELAY_ENDED_MAX]

    def _told_end(self, who, r):
        for w, x, why, free in self._ended:
            if w == who and x == r:
                if free is None:
                    self._send(type="bar_free", to=who, r=r, why=why)
                else:
                    self._send(type="bar_give", to=who, r=r, no=why, f=free)
                return True
        return False

    def _refuse(self, who, r, why, free):
        self._remember(who, r, why, free)
        self._told_end(who, r)

    def _state(self, s):
        up = 0
        for i, spot in enumerate(s.spots):
            if spot in self.up:
                up |= 1 << i
        return dict(a=s.number, q=s.q, d=s.down, c=up, n=binascii.hexlify(s.presses).decode(),
                    sp="".join(["0" if x is None else DIGITS[x + 1] for x in s.spots]))

    def _give(self, m):
        # Not left to a repeat: until this arrives, the wand repeats its request.
        self._send(type="bar_give", to=m.who, r=m.r, m=m.share.members.index(m), **self._state(m.share))

    def _send(self, **d):
        cls = d.pop("cls", None) or self.cls
        if cls:
            d["cls"] = cls
        return self._radio(json.dumps(d, separators=(",", ":")))

    # ─── Every loop ───────────────────────────

    def poll(self, known=True):
        """known: False while the Splats have not reported. What is away then may only be
        coming back, so gaps are filled GAP_MS after that at the earliest."""
        now = time.ticks_ms()
        if not known:
            self._blind_at = now
        elif self._blind_at is not None and time.ticks_diff(now, self._blind_at) >= cfg.GAP_MS:
            self._blind_at = None
        self._fill()
        for m in list(self.members.values()):
            if time.ticks_diff(now, m.heard) >= cfg.RELAY_HOLD_MS:
                self._leave(m, "quiet")
        for x in list(self._again):
            if time.ticks_diff(now, x[0]) >= 0 and self._send(**x[1]):
                self._again.remove(x)
        for s in self.shares:
            quiet = time.ticks_diff(now, s.sent_at)
            if quiet < cfg.RELAY_GAP_MS:
                continue
            if quiet < cfg.RELAY_STATE_MS and not (s.due and time.ticks_diff(now, s.due[0]) >= 0):
                continue
            d = self._state(s)
            d["w"] = binascii.hexlify(bytes([m.last if m else 0 for m in s.members])).decode()
            if s.group_key is not None:
                d["k"] = s.group_key
            if self._send(type="bar_state", **d):
                s.sent_at = now
                s.due = [t for t in s.due if time.ticks_diff(now, t) < 0]
