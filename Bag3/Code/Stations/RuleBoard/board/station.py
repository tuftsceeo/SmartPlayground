"""
One panel of the Rule Board: its slider, its display, and its half of the rule.

Hardware is handed in, so the tests and the web page run this same file.
"""

import time

import pictures
from rules import Rules, PEER_LOST_MS

PICK_EVERY_MS = 1000          # repeated, so a lost one mends itself
READ_EVERY_MS = 60
KNOB_EVERY_MS = 25
# What the knob's own light shows for each color stop.
KNOB_COLORS = ((255, 0, 0), (255, 80, 0), (255, 200, 0), (0, 255, 0), (0, 0, 255), (120, 0, 255))
KNOB_PLAIN = (40, 40, 40)


class Station:
    def __init__(self, cfg, panel, mgr, epaper, fb, buf, reader, plan, twist=None):
        self.cfg, self.panel, self.mgr = cfg, panel, mgr
        self.epaper, self.fb, self.buf = epaper, fb, buf
        self.reader, self.plan, self.twist = reader, plan, twist
        self.rules = Rules(cfg.ENDS)
        self.peer_at = None
        self.boot_at = time.ticks_ms()
        self.pick_at = self.read_at = self.knob_at = time.ticks_ms()
        self.drawing = None       # (how, view) while the display refreshes
        self.stuck = False
        self.send_pick()

    # ── radio ──

    def send_pick(self):
        d = {"type": "rb_pick", "h": self.cfg.BOARD_ID}
        d.update(self.rules.half(self.panel))
        self.mgr.broadcast(d)
        self.pick_at = time.ticks_ms()

    def heard(self, d, mac):
        if not isinstance(d, dict) or d.get("h") != self.cfg.BOARD_ID:
            return
        if d.get("type") == "rb_pick" and d.get("p") != self.panel:
            self.peer_at = time.ticks_ms()
            self.rules.take_half(d)
        elif d.get("type") == "rb_ask" and self.panel == "in":
            r = self.rules.rule() if self.linked() else None
            self.mgr.add_peer(mac)
            self.mgr.send_to(mac, {"type": "rb_rule", "h": self.cfg.BOARD_ID,
                                   "n": d.get("n"), "r": r})
            self.mgr.remove_peer(mac)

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
                changed = self.rules.pick(got[0], self.panel)
        if self.twist is not None and time.ticks_diff(now, self.knob_at) >= KNOB_EVERY_MS:
            self.knob_at = now
            steps, pushed = self.twist.poll()
            changed = self.rules.turn(steps) or changed
            changed = (pushed and self.rules.push()) or changed
            self.twist.light(self.knob_color())
        if changed or time.ticks_diff(now, self.pick_at) >= PICK_EVERY_MS:
            self.send_pick()
        if not busy_radio:
            self.show(now)

    def knob_color(self):
        r = self.rules
        if r.ends != "knob" or r.o == "open":
            return (0, 0, 0)
        return KNOB_COLORS[r.values()[r.side]] if r.o == "color" else KNOB_PLAIN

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
        # At power-on the other panel gets time to speak before it counts as gone.
        linked = self.linked() or (self.peer_at is None and
                                   time.ticks_diff(now, self.boot_at) < PEER_LOST_MS)
        self.plan.want(self.rules.view(self.panel, linked), now)
        how = self.plan.next(now, busy)
        if how:
            view = self.plan.view
            pictures.draw(self.fb, view)
            self.epaper.start(self.buf, how)
            self.drawing = (how, view)
