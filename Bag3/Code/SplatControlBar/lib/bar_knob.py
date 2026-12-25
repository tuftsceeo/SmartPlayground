"""
bar_knob.py -- the SparkFun Qwiic Twist: turns, presses and what they mean
==========================================================================
NOT VERIFIED ON HARDWARE.

Twist    registers -> (steps turned, pressed, clicked)
Knob     those     -> "turn", "down", "up", "press", "double", "hold"
KnobMenu those     -> pointer, picks, menu, and the actions the user chose

A press shows at once ("down") and counts once it cannot become a double press
("press"). A second press or a hold takes the shown pick back.
"""

import time
import bar_config as cfg

ADDR = 0x3F
REG_STATUS = 0x01       # bit 2 clicked (stays set until cleared), 1 pressed, 0 moved
REG_COLOR = 0x0D
JUMP = 24               # more steps than this in one read: the Twist restarted


class Twist:
    def __init__(self, i2c, addr=ADDR):
        self.i2c = i2c
        self.addr = addr
        self.ok = False
        self._count = None
        self._flip = False
        self._doubt = False
        self._read_at = 0
        self._was = False        # what the last read returned as pressed
        self._clicked = False    # a click was dropped since the last edge
        self._edge_at = None     # an edge this recent: the switch may still bounce
        self._color = None
        self._want = None

    def color(self, rgb):
        self._want = bytes(rgb)

    def read(self):
        """(steps, pressed, clicked), or None when the Twist did not answer.

        The Twist flips its pressed bit on every edge instead of reading the
        switch, so one missed edge inverts it from then on. A click that
        leaves a pressed button "pressed" sooner than a finger can press again
        means that; the next read confirms it.

        It does not filter bounce either, which looks like quick extra clicks.
        A press edge missed at rest looks the same as a bouncing press, and
        lasts until the next press. Then the button seems to be let go without
        a click, which cannot happen, so that corrects it.
        """
        now = time.ticks_ms()
        try:
            # Separate write and read, as SparkFun's own library does.
            self.i2c.writeto(self.addr, bytes([REG_STATUS]))
            d = self.i2c.readfrom(self.addr, 6)
            clicked = bool(d[0] & 4)
            if clicked:
                self.i2c.writeto(self.addr, bytes([REG_STATUS, 0]))
            if self._want != self._color:
                self.i2c.writeto(self.addr, bytes([REG_COLOR]) + self._want)
                self._color = self._want
        except OSError:
            self.ok = False
            self._color = None           # send it again when the Twist is back
            return None
        raw = bool(d[0] & 2)
        count = d[4] | d[5] << 8
        self.ok = True
        if self._count is None:
            # First answer ever: nobody is pressing. Not after a dropout, which
            # can fall in the middle of a press.
            self._count = count
            self._flip = raw
            self._read_at = now
            return 0, False, False
        steps = ((count - self._count + 0x8000) & 0xFFFF) - 0x8000
        self._count = count
        if abs(steps) > JUMP:
            steps = 0
            self._flip = raw             # nobody is pressing, as at the start
        pressed = raw != self._flip
        quick = time.ticks_diff(now, self._read_at) < 60
        self._read_at = now
        if self._doubt:
            self._doubt = False
            if pressed and not clicked:
                self._flip = not self._flip
                pressed = False
        if self._edge_at is not None:
            if time.ticks_diff(now, self._edge_at) < cfg.KNOB_SETTLE_MS:
                self._clicked = self._clicked or clicked
                return steps, self._was, False
            self._edge_at = None
        if self._was and not pressed and not clicked and not self._clicked:
            self._flip = not self._flip
            pressed = True
        if clicked and quick:
            if not self._was:
                clicked = False          # too short for a press: bounce
            elif pressed:
                self._doubt = True
                pressed = False
        if clicked or pressed != self._was:
            self._edge_at = now
            self._clicked = False
        self._was = pressed
        return steps, pressed, clicked


class Knob:
    def __init__(self, twist):
        self.twist = twist
        self._polled_at = None
        self._down = False
        self._down_at = 0
        self._waiting = False    # a first press that may still become a double
        self._second = False     # the button is down for a double's second press
        self._held = False

    def forget(self):
        """Drop a press that is waiting to see whether it becomes a double."""
        self._waiting = False

    def _press(self, now, out):
        if self._waiting and time.ticks_diff(now, self._down_at) <= cfg.DOUBLE_PRESS_MS:
            self._waiting = False
            self._second = True
            out.append(("double", 0))
        else:
            self._settle(out)
            self._waiting = True
            self._second = False
            out.append(("down", 0))
        self._down = True
        self._held = False
        self._down_at = now

    def _release(self, out):
        self._down = False
        if not self._second and not self._held:
            out.append(("up", 0))
        self._second = False

    def _settle(self, out):
        if self._waiting:
            self._waiting = False
            out.append(("press", 0))

    def poll(self):
        """List of (event, steps) since the last call. Call every loop pass."""
        now = time.ticks_ms()
        if self._polled_at is not None and time.ticks_diff(now, self._polled_at) < cfg.KNOB_POLL_MS:
            return ()
        self._polled_at = now
        r = self.twist.read()
        out = []
        if r is None:
            # Gone mid-press: forget it, or it would turn into a hold.
            self._down = self._waiting = self._second = False
            return out
        steps, pressed, clicked = r
        if steps and not self._down:     # a push often nudges the knob: ignored
            self._settle(out)
            out.append(("turn", steps))
        if clicked:
            if not self._down:           # the whole press fell between two reads
                self._press(now, out)
            self._release(out)
        if pressed and not self._down:
            self._press(now, out)
        elif not pressed and self._down:
            self._release(out)
        since = time.ticks_diff(now, self._down_at)
        if self._down and not self._held and since >= cfg.HOLD_MS:
            self._held = True
            self._waiting = False
            out.append(("hold", 0))
        if self._waiting and not self._down and since > cfg.DOUBLE_PRESS_MS:
            self._settle(out)
        return out


class KnobMenu:
    """mode is "idle", "select", "menu" or "move". handle() and tick() return
    the actions chosen: ("disconnect"|"reset"|"free", spots), ("move", spots,
    share number), ("stop_clear",), and ("point", spot or None) for the Splat to
    blink."""

    def __init__(self, filled, holders=lambda: ()):
        self._filled = filled    # callable: the spots that hold a Splat, in order
        self._holders = holders  # callable: bar_relay's holders()
        self.holder = None       # "move": the share number shown
        self.mode = "idle"
        self.pointer = None
        self.picks = set()
        self.item = 0
        self.fault = False
        self._preview = False    # the pointed pick is shown flipped, not yet counted
        self._used_at = 0

    # ─── What the lights show ───

    def shown_picks(self):
        return self.picks ^ {self.pointer} if self._preview else self.picks

    def draw(self, lights, twist):
        on = self.mode != "idle"
        shown = self.shown_picks()
        moving = self.mode == "move"
        lights.pointer = self.pointer if on and not moving else None
        lights.holder = moving
        if moving:                       # the Splats of the wand or group turned to
            shown = dict(self._holders()).get(self.holder, ())
        for i in range(cfg.SPOTS):
            lights.picked[i] = on and i in shown
        # The knob's own light: the menu entry, or white while the pointed
        # Splat is picked, which answers a press at once.
        if self.mode == "menu":
            twist.color(cfg.MENU[self.item][1])
        else:
            twist.color(cfg.WHITE if self.mode == "select" and self.pointer in shown else cfg.OFF)

    def targets(self):
        """The picks, or the pointed Splat when nothing is picked."""
        return sorted(self.picks) if self.picks else [self.pointer]

    # ─── Input ───

    def poll(self, knob):
        """Read the knob and return the actions chosen. Call every loop pass."""
        acts = self.tick()
        for ev, steps in knob.poll():
            was = self.mode
            acts += self.handle(ev, steps)
            if ev == "up" and self.mode != was:
                knob.forget()        # it closed a menu: not half of a double press
        return acts

    def _leave(self):
        was, self.mode = self.mode, "idle"
        self.picks = set()
        self._preview = False
        return [("point", None)] if was != "idle" else []

    def _refresh(self):
        """Drop spots that were freed. (a Splat is left, the pointer moved)."""
        filled = list(self._filled())
        self.picks = {s for s in self.picks if s in filled}
        if self.pointer not in filled:
            self._preview = False
            self.pointer = filled[0] if filled else None
            return self.pointer is not None, True
        return True, False

    def tick(self):
        """Call every loop pass: the timeout, and Splats that went away."""
        if self.mode == "idle":
            return []
        if time.ticks_diff(time.ticks_ms(), self._used_at) >= cfg.KNOB_TIMEOUT_MS or self.fault:
            return self._leave()
        left, moved = self._refresh()
        if not left:
            return self._leave()
        if self.mode == "move" and self.holder not in [h[0] for h in self._holders()]:
            self.mode = "select"             # that wand or group is gone: not to another by surprise
        return [("point", self.pointer)] if moved else []

    def handle(self, ev, steps=0):
        if self.fault:
            return []
        self._used_at = time.ticks_ms()
        if ev == "hold":
            return self._leave() + [("stop_clear",)]
        if self.mode == "idle":
            if ev not in ("turn", "down"):
                return []
            if not self._refresh()[0]:
                return []
            self.mode = "select"             # this turn or press only wakes it
            return [("point", self.pointer)]
        return getattr(self, "_in_" + self.mode)(ev, steps)

    def _in_select(self, ev, steps):
        if ev == "turn":
            filled = list(self._filled())
            if self.pointer in filled:
                self.pointer = filled[(filled.index(self.pointer) + steps) % len(filled)]
                return [("point", self.pointer)]
        elif ev == "down":
            self._preview = True
        elif ev == "press":
            if self._preview:
                self.picks = self.shown_picks()
                self._preview = False
        elif ev == "double":
            self._preview = False
            self.mode = "menu"
            self.item = [m[0] for m in cfg.MENU].index(cfg.MENU_START)
        return []

    def _in_menu(self, ev, steps):
        if ev == "turn":
            self.item = (self.item + steps) % len(cfg.MENU)
        elif ev == "up":
            name = cfg.MENU[self.item][0]
            if name == "move" and self._holders():
                self.mode = "move"
                self.holder = self._holders()[0][0]
                return []
            self.mode = "select"
            if name == "move":           # nobody has Splats
                return []
            if name != "cancel":
                spots = self.targets()
                self.picks = set()
                return [(name, spots)]
        return []

    def _in_move(self, ev, steps):
        numbers = [h[0] for h in self._holders()]
        if ev == "turn":
            at = numbers.index(self.holder) if self.holder in numbers else 0
            self.holder = numbers[(at + steps) % len(numbers)]
        elif ev == "up":
            return [("move", self.targets(), self.holder)] + self._leave()
        return []
