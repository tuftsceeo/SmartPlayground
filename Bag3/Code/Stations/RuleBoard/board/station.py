"""
One screen of the Rule Board: its slider, its display, and its half of the rule.

Hardware is handed in, so the tests run this same file.
"""

import time

import pictures
from rules import Rules, PEER_LOST_MS

PICK_EVERY_MS = 1000          # repeated, so a lost one mends itself
READ_EVERY_MS = 60


class Station:
    def __init__(self, cfg, panel, mgr, epaper, fb, buf, reader, plan, buttons, speaker=None):
        self.cfg, self.panel, self.mgr = cfg, panel, mgr
        self.epaper, self.fb, self.buf = epaper, fb, buf
        self.reader, self.plan, self.buttons = reader, plan, buttons
        self.speaker = speaker    # screen 2 only
        self.given = 0            # rules given to wands; screen 1 counts, screen 2 chimes
        self.last_ask = None
        self.peer_on = None
        self.rules = Rules()
        self.peer_at = None
        self.boot_at = time.ticks_ms()
        self.pick_at = self.read_at = time.ticks_ms()
        self.drawing = None       # (how, view) while the display refreshes
        self.stuck = False
        self.send_pick()

    # ── radio ──

    def send_pick(self):
        d = {"type": "rb_pick", "h": self.cfg.BOARD_ID}
        d.update(self.rules.half(self.panel))
        if self.panel == "in":
            d["n"] = self.given
        self.mgr.broadcast(d)
        self.pick_at = time.ticks_ms()

    def heard(self, d, mac):
        if not isinstance(d, dict) or d.get("h") != self.cfg.BOARD_ID:
            return
        if d.get("type") == "rb_pick" and d.get("p") != self.panel:
            self.peer_at = time.ticks_ms()
            self.rules.take_half(d)
            if self.panel == "out":
                self.listen(d)
        elif d.get("type") == "rb_ask" and self.panel == "in":
            r = self.rules.rule() if self.linked() else None
            self.mgr.add_peer(mac)
            self.mgr.send_to(mac, {"type": "rb_rule", "h": self.cfg.BOARD_ID,
                                   "n": d.get("n"), "r": r})
            self.mgr.remove_peer(mac)
            ask = (bytes(mac) if isinstance(mac, bytearray) else mac, d.get("n"))
            if r and ask != self.last_ask:       # a repeated ask is the same tap
                self.last_ask = ask
                self.given = (self.given + 1) & 0x3FF
                self.send_pick()

    def listen(self, d):
        """Screen 2 hears what screen 1 has to play sounds for."""
        n, on = d.get("n"), d.get("v")
        if self.peer_on is not None:             # not for what was there at power-on
            if 0 < ((n or 0) - self.given & 0x3FF) < 9:     # not a count begun again
                self.sound("chime")
            elif on and self.peer_on and on != self.peer_on:
                self.sound("click")
        self.given, self.peer_on = n or 0, on or ""

    def sound(self, name):
        if self.speaker is not None and self.cfg.SOUNDS:
            self.speaker.play(name)

    def linked(self):
        return (self.peer_at is not None
                and time.ticks_diff(time.ticks_ms(), self.peer_at) < PEER_LOST_MS)

    # ── one pass ──

    def step(self, busy_radio=False):
        """busy_radio: a wand is copying the game, so leave the slow jobs."""
        now = time.ticks_ms()
        changed = False
        if not busy_radio and time.ticks_diff(now, self.read_at) >= READ_EVERY_MS:
            self.read_at = now
            got = self.reader.poll()
            if got and got[1] == self.panel:
                first = self.rules.on[self.panel] is None
                changed = self.rules.pick(got[0], self.panel)
                if changed and not first:
                    self.sound("click")
        presses = self.buttons.poll()
        for end in (0, 1):
            for _ in range(presses[end]):
                changed = self.rules.press(self.panel, end) or changed
        self.buttons.light(*self.lights())
        if changed or time.ticks_diff(now, self.pick_at) >= PICK_EVERY_MS:
            self.send_pick()
        if self.speaker is not None:
            self.speaker.poll()
        if not busy_radio:
            self.show(now)

    def lights(self):
        r = self.rules
        if r.on[self.panel] == "color":
            return [self.cfg.LIGHT_COLORS[v] for v in r.ends(self.panel)]
        return self.cfg.LIGHT_PLAIN, self.cfg.LIGHT_PLAIN

    def show(self, now):
        busy = self.epaper.busy()
        if self.drawing:
            if busy:
                if time.ticks_diff(now, self.epaper.started) > self.cfg.BUSY_LIMIT_MS:
                    self.stuck = True         # start again with a full refresh
                    self.drawing = None
                    self.plan.shown = None
                    self.epaper.reset()
                return
            how, view = self.drawing
            self.drawing = None
            self.stuck = False
            self.epaper.finish(self.buf, how)
            self.plan.done(how, view, now)
        # At power-on the other screen gets time to speak before it counts as gone.
        linked = self.linked() or (self.peer_at is None and
                                   time.ticks_diff(now, self.boot_at) < PEER_LOST_MS)
        self.plan.want(self.rules.view(self.panel, linked), now)
        how = self.plan.next(now, busy)
        if how:
            view = self.plan.view
            pictures.draw(self.fb, view)
            self.epaper.start(self.buf, how)
            self.drawing = (how, view)
