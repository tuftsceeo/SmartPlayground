"""
fake_bar.py -- the `bar` a game gets, without a bar
===================================================
Strict: a bad number, name or message raises. It is the draft of the real one's
interface (GAMES.md), so both must behave the same.
"""

import json
from fakes import clock
import bar_config as cfg
from splat_api import ANIMAL_SOUNDS, COLOR_RGB, LED_PARTS, NOTE_VALUES

TICK_MS = 20
SHARE_MAX = 140         # bytes of a game's own dict, inside a 240-byte message


class Stop(BaseException):
    """Ends the game. Not an Exception, so a game can't swallow it by accident."""


class FakeBar:
    def __init__(self, on_tick=None, size=cfg.SPOTS):
        self.size = size         # BAR_SPLATS
        self.on_tick = on_tick   # called before each tick: the test's children
        self.shown = {}          # number -> color of all its LEDs
        self.sent = []           # (ms, number, what) of every command
        self.shared = None
        self.told = []
        self._up = set()
        self._down = set()
        self._wands = []
        self._roles = {}
        self._new = []
        self._now_up = ()        # what the game may see: changes only in tick()
        self.stopping = False

    # ─── For the test ───

    def connect(self, *spots):
        for s in spots:
            self._up.add(s)
            self._new.append(("joined", s, None))

    def drop(self, spot):
        self.release(spot)
        self._up.discard(spot)
        self._new.append(("left", spot, None))

    def press(self, spot):
        if spot in self._up and spot not in self._down:
            self._down.add(spot)
            self._new.append(("press", spot, None))

    def release(self, spot):
        if spot in self._down:
            self._down.discard(spot)
            self._new.append(("release", spot, None))

    def wand(self, wand, data=None):
        if data is not None:
            self._new.append(("wand", wand, data))
        else:
            self._wands.append(wand)
            self._new.append(("wand_joined", wand, None))

    def begin(self):
        """As the real bar: Splats already connected are not news to a new game."""
        self._new = [e for e in self._new if e[0] != "joined"]
        self._now_up = sorted(self._up)

    # ─── For the game ───

    def _step(self):
        clock.sleep_ms(TICK_MS)
        if self.on_tick:
            self.on_tick(self)
        if self.stopping:
            raise Stop()
        self._now_up = sorted(self._up)

    def tick(self):
        self._step()
        out, self._new = self._new, []
        return out

    def wait(self, ms):
        end = clock.ticks_add(clock.ticks_ms(), ms)
        while clock.ticks_diff(end, clock.ticks_ms()) > 0:
            self._step()
        self._new = [e for e in self._new if e[0] != "press"]

    def ms(self):
        return clock.ticks_ms()

    def splats(self):
        return list(self._now_up)

    def pressed(self, spot):
        return spot in self._down

    def _each(self, splats, what):
        for s in [splats] if isinstance(splats, int) else splats:
            if not 0 <= s < self.size:
                raise ValueError(f"no Splat {s}")
            if s in self._up:       # a Splat that is away ignores commands
                self.sent.append((clock.ticks_ms(), s, what))

    def color(self, splats, name, part=None):
        COLOR_RGB[name]
        if part is not None:
            LED_PARTS[part]
        self._each(splats, name)
        if part is None:
            for s in [splats] if isinstance(splats, int) else splats:
                self.shown[s] = name

    def sound(self, splats, name):
        ANIMAL_SOUNDS[name]
        self._each(splats, name)

    def note(self, splats, name, hold=False):
        NOTE_VALUES[name]
        self._each(splats, name)

    def note_off(self, splats):
        self._each(splats, "note_off")

    def wands(self):
        return list(self._wands)

    def role(self, wand):
        return self._roles.get(wand)

    def set_role(self, wand, role):
        self._roles[wand] = role

    def deal(self, wand, roles):
        """The role the fewest wands here have; a wand that has one keeps it."""
        if self._roles.get(wand) not in roles:
            held = [self._roles.get(w) for w in self._wands]
            self._roles[wand] = min(roles, key=held.count)
        return self._roles[wand]

    def share(self, state):
        self._fits(state)
        self.shared = state

    def tell(self, wand, data):
        self._fits(data)
        self.told.append((wand, data))

    def _fits(self, d):
        if not isinstance(d, dict) or len(json.dumps(d)) > SHARE_MAX:
            raise ValueError("a game message is a dict of at most 140 bytes")
