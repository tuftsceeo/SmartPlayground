"""
bar_relay.py -- the broker: lends Splats to wands, passes commands and presses
==============================================================================
NOT VERIFIED ON HARDWARE. Runs on the main board. Messages: SPEC.md section 3.
The other end is wand/splat_bar.py. "Wand" also means an icon display that asks.

A share is the Splats lent to one wand or one group. Its Splats are numbered from
0 in the wand's game, whatever their spots. A Splat that is taken away leaves a
hole, so the others keep their numbers.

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


class Share:
    def __init__(self, number, key, spots):
        self.number = number
        self.key = key           # (class label, group or None, wand or None, game)
        self.group_key = key_number(key[0], key[1], key[3]) if key[1] else None
        self.spots = spots       # by the wand's number; None = taken away
        self.presses = bytearray(len(spots))
        self.down = 0            # bit per Splat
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
        self.game = set()        # spots the running bar game has: not free for anybody
        self.refused = 0         # commands that make no sense
        self._ended = []         # (address, r, why, free count or None), oldest first
        self._again = []         # (ms, message) to be sent once more
        self._looks = {}         # spot -> {part or None: color}, for a Splat that comes back
        self._number = int.from_bytes(os.urandom(2), "little")   # not 1 again after a restart

    # ─── From the Splats ──────────────────────

    def connected(self, spot, up):
        """A Splat connected, or was lost. It keeps its place in the share."""
        if up:
            self.up.add(spot)
            look = self._looks.get(spot, {})
            for part in sorted(look, key=lambda p: p or ""):      # the whole Splat first
                self._do(spot, look[part], part)
        else:
            self.up.discard(spot)
        s, i = self._share_of(spot)
        if s:
            if not up:
                s.down &= ~(1 << i)
            self._changed(s)

    def press(self, spot, down):
        s, i = self._share_of(spot)
        if s is None:
            return
        if down:
            s.presses[i] = (s.presses[i] + 1) & 255
            s.down |= 1 << i
        else:
            s.down &= ~(1 << i)
        self._changed(s)

    # ─── From the knob and the bar's program ──

    def holders(self):
        """[(share number, its spots)], for the knob's "move"."""
        return [(s.number, [x for x in s.spots if x is not None]) for s in self.shares]

    def free(self, spots, why="knob"):
        """Take Splats from whoever has them, the bar game too. Also before a spot is
        disconnected."""
        for spot in spots:
            s, i = self._share_of(spot)
            if s is None:
                if spot in self.game:
                    self.game.discard(spot)
                    self._clear(spot)
                continue
            s.spots[i] = None
            s.down &= ~(1 << i)
            self._clear(spot)
            if any(x is not None for x in s.spots):
                self._changed(s)
            else:
                self._end(s, why)

    def move(self, spots, number):
        """Give Splats to another share. False if that share is gone."""
        for to in self.shares:
            if to.number == number:
                break
        else:
            return False
        for spot in spots:
            if spot in to.spots:
                continue
            self.free([spot])
            if None in to.spots:
                to.spots[to.spots.index(None)] = spot
            else:
                to.spots.append(spot)
                to.presses += b"\0"
            self._changed(to)
        return True

    def stop(self, why="stop"):
        """The knob was held, or "stop" came: everybody loses their Splats."""
        for s in list(self.shares):
            self._end(s, why)

    def start_game(self, least):
        """First come, first served: a bar game gets every spot that no wand holds, or
        none. False if fewer than `least` of them have a Splat now."""
        spots = {x for x in range(cfg.SPOTS) if self._share_of(x)[0] is None}
        if len(spots & self.up) < least:
            return False
        self.game = spots
        for spot in spots:
            self._looks.pop(spot, None)
        return True

    def end_game(self):
        for spot in self.game:
            self._clear(spot)
        self.game = set()

    def holds(self, spot):
        """Does a wand have it?"""
        return self._share_of(spot)[0] is not None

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
            self._send(type="bar_here", to=who, r=r, f=len(self._free_spots()),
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
            free = self._free_spots()
            if len(free) < n:
                self._refuse(who, r, "full", len(free))
                return
            self._number = (self._number + 1) & 0xFFFF or 1
            share = Share(self._number, key, free[:n])
            self.shares.append(share)
        elif not group:
            for spot in share.spots:     # its game starts from the beginning
                if spot is not None:
                    self._clear(spot)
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
                    self._act(m.share.spots[int(x, 16)], name, option)
            except (ValueError, IndexError, TypeError, KeyError):
                self.refused += 1
        self._changed(m.share)

    def _bye(self, who, r, m, d):
        if m:
            self._leave(m, "bye")
        self._send(type="bar_free", to=who, r=r, why="bye")

    # ─── Shares ───────────────────────────────

    def _free_spots(self):
        return [x for x in sorted(self.up - self.game) if self._share_of(x)[0] is None]

    def _share_of(self, spot):
        for s in self.shares:
            if spot in s.spots:
                return s, s.spots.index(spot)
        return None, None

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
            if spot is not None:
                self._clear(spot)
        if told:
            now = time.ticks_ms()
            for ms in (0,) + cfg.RELAY_AGAIN_MS:
                self._again.append((time.ticks_add(now, ms), dict(type="bar_free", a=s.number, why=why)))

    # ─── Splats ───────────────────────────────

    def _act(self, spot, name, option):
        if spot is None:
            return
        if name in COLOR_RGB:
            if option is None:
                self._looks[spot] = {}
            else:
                LED_PARTS[option]
            self._looks.setdefault(spot, {})[option] = name
        elif name in NOTE_VALUES:
            if option not in (None, "hold"):
                raise ValueError
        elif name not in ANIMAL_SOUNDS and name != "note_off" or option is not None:
            raise ValueError
        if spot in self.up:
            self._do(spot, name, option)

    def _clear(self, spot):
        self._looks.pop(spot, None)
        if spot in self.up:
            self._do(spot, "note_off", None)
            self._do(spot, "turnoff", None)
        else:
            self._looks[spot] = {None: "turnoff"}    # when it is back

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
        if self.cls:
            d["cls"] = self.cls
        return self._radio(json.dumps(d, separators=(",", ":")))

    # ─── Every loop ───────────────────────────

    def poll(self):
        now = time.ticks_ms()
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
