# send_mode.py -- finish a send on a fresh start, with nothing else loaded.
#
# The backup for a send the normal program could not do: too little memory just
# before it, or the radio refused during it. bdial_server saves what is left
# (Fleet.save: JOB, then FLAG) and restarts; main.py removes FLAG and runs this.
# The radio comes up first. No menus, reader, card writer or bdial_server.
#
# One try per device, then the real result, icons included, then a restart to
# the normal program. Meanwhile it answers identify (with "send_mode": 1, then
# every result again, for an app that was away during the restart), fleet.*,
# file.* and games.rescan, and serves getcode pulls. Anything else gets the
# error "sending".

import gc
import json
import os
import time
import machine

from json_link import JsonLink
from code_link import CodeLink, GAMES_DIR, ACTIVE_PATH

HEARTBEAT_MS = 5000
AGAIN_MS = 4000         # a device that has not asked for the game is told again
LEAVE_MS = 3000         # quiet time before the restart to normal
UNHEARD_MS = 30000      # the same, if no app has asked who we are yet
IDLE_MS = 180000        # the same, after the app started something else here
SUFFIXES = ("", "_icon", "_splat")


def load():
    """(identity, [slug, done, total, ok], [[mac, pushed, drop], ...]), or None."""
    from fleet import JOB
    try:
        with open(JOB) as f:
            who = json.loads(f.readline())
            slug, done, total, ok, n = json.loads(f.readline())
            left = [json.loads(f.readline()) for _ in range(n)]
        for mac, _, _ in left:
            if len(bytes([int(p, 16) for p in mac.split(":")])) != 6:
                raise ValueError(mac)
        if not left or done + n != total or not isinstance(who, dict) or not has_game(slug):
            raise ValueError("nothing to send")
        return who, [slug, done, total, ok], left
    except Exception as e:
        print("# send mode: no usable job: %s" % str(e))
        return None


def has_game(slug):
    names = os.listdir(GAMES_DIR)
    return any([slug + s + ".py" in names for s in SUFFIXES])


class Screen:
    """Fleet's ui: plain text, no LVGL."""

    def __init__(self):
        self.lcd = None
        try:
            import M5
            M5.begin()
            self.lcd = M5.Lcd
            self.lcd.fillScreen(0xF7F7FB)
            self.lcd.setTextColor(0x231F2E, 0xF7F7FB)
            self.lcd.setFont(self.lcd.FONTS.DejaVu24)
            self.lcd.drawCenterString("Sending game", 120, 90)
        except Exception as e:
            print("# send mode: screen: %s" % str(e))

    def show_progress(self, done, total):
        if self.lcd is not None and total:
            self.lcd.drawCenterString("  %d of %d  " % (done, total), 120, 130)


def make_fleet(mode, screen):
    import fleet

    class Again(fleet.Fleet):
        """A device still busy with the broken transfer ignores a code_push,
        though its radio acks it. So tell it again until it asks."""
        again = {}      # norm mac -> when to tell it next
        before = ()     # norm macs pushed before the restart: may be busy or restarting

        def resume(self, mgr, sender, job, left):
            self.sender = sender
            self.distribute(mgr, job[0], [m for m, _, _ in left],
                            {m: drop for m, _, drop in left if drop})
            self.again = {}
            self.before = [fleet._norm(m) for m, pushed, _ in left if pushed]
            self._done, self._total, self._ok = job[1], job[2], job[3]
            self.ui.show_progress(self._done, self._total)

        def _push(self, mac, now):
            key = fleet._norm(mac)
            if key not in self.before:
                super()._push(mac, now)
            else:       # no ack is no verdict yet
                self._next_at = time.ticks_add(now, fleet.STAGGER_MS)
                self._send_one(mac, self._push_msg(mac))
                self._inflight[key] = (mac, time.ticks_add(now, fleet.PUSH_TIMEOUT_MS))
                self.link.send({"type": "dist_progress", "done": self._done,
                                "total": self._total, "mac": mac, "ok": None,
                                "why": "pushed"})
            self.again[key] = time.ticks_add(now, AGAIN_MS)

        def step(self):
            super().step()
            now = time.ticks_ms()
            for key in list(self.again):
                entry = self._inflight.get(key)
                s = self.sender.sessions.get(entry[0]) if entry else None
                if entry is None or key in self._icons or (s is not None and not s.icon):
                    del self.again[key]
                elif s is not None:     # a display still on the icons of the broken send
                    self._inflight[key] = (entry[0], time.ticks_add(now, fleet.PUSH_TIMEOUT_MS))
                elif time.ticks_diff(now, self.again[key]) >= 0:
                    self.again[key] = time.ticks_add(now, AGAIN_MS)
                    self._send_one(entry[0], self._push_msg(entry[0]))

    return Again(mode, screen)


class SendMode:
    def __init__(self):
        self.link = JsonLink(self.dispatch)
        self.code = CodeLink()
        self.who = {}
        self.fleet = None
        self.results = {}       # mac -> its last dist_progress
        self.done = None        # the dist_done of this send
        self.heard = False      # an app has asked who we are since the restart
        self.upload = None
        self.running = True
        self.leave_at = time.ticks_add(time.ticks_ms(), UNHEARD_MS)

    # Fleet sends through here, so that the results can be told again.
    def send(self, obj):
        t = obj.get("type")
        if t == "dist_progress":
            self.results[obj["mac"]] = obj
        elif t == "dist_done":
            self.done = obj
            self._leave_in(LEAVE_MS if self.heard else UNHEARD_MS)
        self.link.send(obj)

    def _leave_in(self, ms):
        self.leave_at = time.ticks_add(time.ticks_ms(), ms)

    # -- commands ------------------------------------------------------

    def _ok(self, cmd, **more):
        more.update({"type": "ok", "id": cmd.get("id"), "cmd": cmd.get("cmd")})
        self.link.send(more)

    def _no(self, cmd, code, msg=""):
        self.link.send({"type": "error", "id": cmd.get("id"), "cmd": cmd.get("cmd"),
                        "code": code, "msg": msg})

    def dispatch(self, cmd):
        name = cmd.get("cmd") or ""
        if name == "identify":
            self.identify(cmd)
        elif name == "repl" or name == "reboot":
            hard = name == "reboot" and bool(cmd.get("hard"))
            self.link.send({"type": "bye", "id": cmd.get("id"), "reboot": "hard" if hard else "soft"})
            self.running = False
            if hard:
                machine.reset()
        elif name == "fleet.cancel":
            self.fleet.cancel("cancelled")
            self._leave_in(LEAVE_MS)
            self._ok(cmd)
        elif name[:5] == "file.":
            self._leave_in(IDLE_MS)
            self.file(cmd, name[5:])
        elif name == "games.rescan":
            self._leave_in(IDLE_MS)
            self.rescan(cmd)
        elif name in ("fleet.scan", "fleet.find", "fleet.start", "fleet.stop", "fleet.distribute"):
            self._leave_in(IDLE_MS)
            self.radio_cmd(cmd, name[6:])
        else:
            self._no(cmd, "sending", "The teacher hub is still sending a game. Try again in a moment.")

    def identify(self, cmd):
        who = dict(self.who)
        who["id"] = cmd.get("id")
        who["send_mode"] = 1
        self.link.send(who)
        if not self.heard:      # what it missed while USB was away
            self.heard = True
            for r in self.results.values():
                self.link.send(r)
            if self.done is not None:
                self.link.send(self.done)
                self._leave_in(LEAVE_MS)

    def radio_cmd(self, cmd, what):
        fl, mgr = self.fleet, self.code.mgr
        slug, macs, mac = cmd.get("slug"), cmd.get("macs"), cmd.get("mac")
        if not self.code.is_on:
            return self._no(cmd, "not_serving", "the radio did not start")
        if what == "scan":
            fl.scan(mgr)
            return self._ok(cmd)
        if what == "find":
            if not mac:
                return self._no(cmd, "no_mac")
            fl.find(mgr, mac)
            return self._ok(cmd, mac=mac)
        if what != "stop" and (not isinstance(slug, str) or not slug or
                               (what == "distribute" and not has_game(slug))):
            return self._no(cmd, "unknown_slug")
        if not isinstance(macs, list) or not macs:
            return self._no(cmd, "no_macs")
        if what == "stop":
            return self._ok(cmd, total=len(macs), acked=fl.stop(mgr, macs))
        if what == "start":
            return self._ok(cmd, slug=slug, total=len(macs), acked=fl.start(mgr, slug, macs))
        if fl.busy:
            return self._no(cmd, "busy")
        if len(slug) > fl.SLUG_MAX:
            return self._no(cmd, "slug_too_long", "game name over %d letters" % fl.SLUG_MAX)
        rep = cmd.get("replace")
        self.results = {}
        self.done = None
        fl.before = ()
        fl.distribute(mgr, slug, macs, rep if isinstance(rep, (str, dict)) and rep else None)
        self._ok(cmd, slug=slug, total=len(macs))

    def file(self, cmd, step):      # as bdial_server.do_file
        if self.upload is None:
            from game_upload import Upload
            self.upload = Upload()
        if step not in ("begin", "chunk", "end", "abort"):
            return self._no(cmd, "unknown_cmd")
        err = getattr(self.upload, step)(cmd)
        if err:
            err.update({"type": "error", "id": cmd.get("id"), "cmd": cmd.get("cmd")})
            self.link.send(err)
        elif step == "chunk":
            self._ok(cmd, seq=cmd.get("seq"))
        else:
            self._ok(cmd)

    # The normal start reads the games again; here the new one only has to be
    # the active one.
    def rescan(self, cmd):
        want = cmd.get("active") or ""
        for suf in SUFFIXES[1:]:
            if want.endswith(suf):
                want = want[:-len(suf)]
        if self.code.sender is not None:
            self.code.sender._digest = (None, None, None)
        if want and self.upload is not None:
            self.upload.prune(want)
        if want and has_game(want):
            with open(ACTIVE_PATH, "w") as f:
                f.write(want)
            self.code.set_game(want)
        games = set()
        for n in os.listdir(GAMES_DIR):
            if n.endswith(".py"):
                n = n[:-3]
                for suf in SUFFIXES[1:]:
                    if n.endswith(suf):
                        n = n[:-len(suf)]
                games.add(n)
        self._ok(cmd, active=self.code.active_slug, games=len(games))

    # -- radio ---------------------------------------------------------

    def on_event(self, event):
        r = self.code.last_result
        if event == "serving" or r is None:
            return
        self.link.send({"type": "pull", "id": None, "slug": r.get("slug"),
                        "role": r.get("hub") or "wand", "wand": r["mac"], "ok": r["ok"],
                        "ms": r["ms"], "why": r["why"] or None})
        self.fleet.on_pull(r)

    def step(self):
        self.link.pump(idle_ms=20, drain_ms=40)
        if self.code.is_on:
            self.code.poll(on_event=self.on_event, on_msg=self.fleet.on_msg)
            ref = self.code.sender.last_refused
            if ref is not None:
                self.code.sender.last_refused = None
                self.fleet.on_refused(*ref)
            self.fleet.step()
        now = time.ticks_ms()
        if self.fleet.busy or self.code.serving_count:
            if time.ticks_diff(self.leave_at, now) < LEAVE_MS:
                self._leave_in(LEAVE_MS)
        elif time.ticks_diff(now, self.leave_at) >= 0:
            self.running = False
            if self.upload is not None:
                self.upload.abort({})       # one the app never finished
            self.link.send({"type": "bye", "id": None, "reboot": "hard"})
            time.sleep_ms(200)
            machine.reset()

    def run(self):
        for _ in range(3):      # first of all, on untouched memory
            if self.code.radio_on():
                break
            time.sleep_ms(300)
        job = load()
        if job is None:
            machine.reset()     # FLAG is gone: the normal program
            return
        self.who = job[0]
        self.fleet = make_fleet(self, Screen())
        gc.collect()
        self.fleet.resume(self.code.mgr, self.code.sender, job[1], job[2])
        self.link.send({"type": "send_mode", "slug": job[1][0], "done": job[1][1],
                        "total": job[1][2], "up": time.ticks_ms(), "mem": gc.mem_free()})
        if not self.code.is_on:
            self.fleet.cancel("radio_off")
        last_hb = time.ticks_ms()
        while self.running:
            self.step()
            now = time.ticks_ms()
            if time.ticks_diff(now, last_hb) > HEARTBEAT_MS:
                self.link.send({"type": "heartbeat", "up": now, "mem": gc.mem_free()})
                last_hb = now
            time.sleep_ms(1)


def run():
    SendMode().run()
