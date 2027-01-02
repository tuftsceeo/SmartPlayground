"""
bar_game.py -- what a bar game gets as `bar`, and its wands
===========================================================
NOT VERIFIED ON HARDWARE. For game authors: GAMES.md. tests/fake_bar.py behaves the same.

The board keeps running inside tick() and wait(). A game never sees a press from before
it was ready: begin() waits until every message about those has come in.

A bar game has exactly BAR_SPLATS Splats, numbered from 0 whatever their spots
(bar_relay.start_game). A Splat that is lost or taken away has "left"; the one that
takes its number, or the same one again, has "joined".
"""

import json
import time

import bar_config as cfg
from splat_api import ANIMAL_SOUNDS, COLOR_RGB, LED_PARTS, NOTE_VALUES


class Stop(BaseException):
    """Ends the game. Not an Exception, so a game can't swallow it by accident."""


class Wand:
    def __init__(self, r):
        self.r = r               # random number of this start of its game
        self.q = 0               # its last numbered message
        self.heard = time.ticks_ms()


class Bar:
    """board: step(), ending, far, relay, say(dict). step() must not call the game.
    Its Splats are relay.game, already there."""

    def __init__(self, board, slug):
        self._board = board
        self._slug = slug
        self._loading = True
        self._new = []           # events for the next tick()
        self._has = board.relay.game
        self.size = len(self._has.spots)
        self._now = []           # what splats() says: changes only in tick() and wait()
        self._wands = {}         # address -> Wand, here now
        self._order = []         # their addresses, in order of arrival
        self._roles = {}         # also of wands that left
        self._state = None
        self._state_at = None    # when it was sent; None: now

    # ─── From the board ───────────────────────

    def _look(self):
        self._new += self._has.events
        self._has.events = []

    def _here(self):
        up = self._board.relay.up
        return [i for i, spot in enumerate(self._has.spots) if spot in up]

    def take(self, d, mac):
        """bar_in and bar_say of this game's wands."""
        who, r = mac.replace(":", "").lower(), d.get("r")
        if d.get("game") != self._slug or not isinstance(r, int):
            return
        w = self._wands.get(who)
        if w is None or w.r != r:        # new, back, or its game started again
            if d["type"] != "bar_in":
                return                   # it says hello first, with the next bar_in
            if w is None:
                self._order.append(who)
            self._wands[who] = w = Wand(r)
            self._new.append(("wand_joined", who, None))
        w.heard = time.ticks_ms()
        if d["type"] == "bar_in":
            role = self._roles.get(who)
            if role is not None and d.get("role") != role:
                self._board.say(dict(type="bar_role", to=who, role=role))
            return
        q = d.get("q")
        if not isinstance(q, int) or not 1 <= q <= 255 or not isinstance(d.get("d"), dict):
            return
        if not w.q or 0 < (q - w.q) & 255 < 128:
            w.q = q
            self._new.append(("wand", who, d["d"]))
        self._board.say(dict(type="bar_ok", to=who, q=q))    # a copy too: it did not hear us

    # ─── Time ─────────────────────────────────

    def _step(self):
        self._board.step()
        time.sleep_ms(1)
        if self._board.ending:
            raise Stop()
        if self._loading:
            return
        self._look()
        now = time.ticks_ms()
        for who in list(self._order):
            if time.ticks_diff(now, self._wands[who].heard) >= cfg.GAME_WAND_MS:
                del self._wands[who]
                self._order.remove(who)
                self._new.append(("wand_left", who, None))
        if self._state is not None and (self._state_at is None
                or time.ticks_diff(now, self._state_at) >= cfg.GAME_STATE_MS):
            if self._board.say(dict(type="bar_game", game=self._slug, s=self._state)):
                self._state_at = now

    def _run(self, ms):
        end = time.ticks_add(time.ticks_ms(), ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            self._step()
        self._now = self._here()

    def begin(self):
        """Just before play(): drop what was pressed while the game loaded."""
        far = self._board.far
        n = far.mark()
        t = time.ticks_ms()
        while far.marked != n and time.ticks_diff(time.ticks_ms(), t) < cfg.LOADED_MS:
            self._step()
        self._loading = False
        self._has.events = []
        self._now = self._here()

    # ─── For the game ─────────────────────────

    def tick(self):
        self._run(cfg.TICK_MS)
        out, self._new = self._new, []
        return out

    def wait(self, ms):
        self._run(ms)
        self._new = [e for e in self._new if e[0] != "press"]

    def ms(self):
        return time.ticks_ms()

    def splats(self):
        return list(self._now)

    def pressed(self, n):
        return bool(self._has.down >> n & 1)

    def _each(self, splats, name, option=None):
        splats = [splats] if isinstance(splats, int) else splats
        for n in splats:
            if not 0 <= n < self.size:
                raise ValueError(f"no Splat {n}")
        if self._has is self._board.relay.game:      # else they are somebody else's now
            for n in splats:
                self._board.relay.act(self._has, n, name, option)

    def color(self, splats, name, part=None):
        COLOR_RGB[name]
        if part is not None:
            LED_PARTS[part]
        self._each(splats, name, part)

    def sound(self, splats, name):
        ANIMAL_SOUNDS[name]
        self._each(splats, name)

    def note(self, splats, name, hold=False):
        NOTE_VALUES[name]
        self._each(splats, name, "hold" if hold else None)

    def note_off(self, splats):
        self._each(splats, "note_off")

    def wands(self):
        return list(self._order)

    def role(self, wand):
        return self._roles.get(wand)

    def set_role(self, wand, role):
        self._roles[wand] = role
        self._board.say(dict(type="bar_role", to=wand, role=role))

    def deal(self, wand, roles):
        """The role the fewest wands here have; a wand that has one keeps it."""
        if self._roles.get(wand) not in roles:
            held = [self._roles.get(w) for w in self._order]
            self.set_role(wand, min(roles, key=held.count))
        return self._roles[wand]

    def share(self, state):
        self._fits(state)
        self._state = state
        self._state_at = None

    def tell(self, wand, data):
        self._fits(data)
        self._board.say(dict(type="bar_tell", to=wand, d=data))

    def _fits(self, d):
        if not isinstance(d, dict) or len(json.dumps(d)) > cfg.SHARE_MAX:
            raise ValueError("a game message is a dict of at most 140 bytes")
