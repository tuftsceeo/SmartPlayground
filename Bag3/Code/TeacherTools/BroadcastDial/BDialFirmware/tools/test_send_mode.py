"""test_send_mode.py -- host tests for the backup send (CPython, no hardware).

    python3 Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/tools/test_send_mode.py

Runs main.py, bdial_server's send part, send_mode, fleet, code_link and
code_sender as they are, over a fake radio, clock, USB line and flash folder.
The devices are simulated from Wand Module/lib/espnow_code.py: a broken
transfer stalls for 5 s and ignores code_push, a display pulls its icons after
its game and then restarts.
"""

import builtins
import contextlib
import gc
import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
import types
import unittest
import warnings

warnings.simplefilter("ignore", ResourceWarning)
BD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BD)

NOW = [0]
time.sleep_ms = lambda ms: NOW.__setitem__(0, NOW[0] + ms)
time.ticks_ms = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
gc.mem_free = lambda: 50000
for name in ("M5", "machine", "network", "espnow", "esp32", "hardware"):
    sys.modules[name] = types.ModuleType(name)
machine, esp32, M5 = sys.modules["machine"], sys.modules["esp32"], sys.modules["M5"]
machine.unique_id = lambda: b"\x01\x02\x03\x04\x00\x4c"
machine.PWRON_RESET, machine.HARD_RESET = 1, 2
esp32.HEAP_DATA = 4
BLOCK = [25600]
esp32.idf_heap_info = lambda cap: [(8096, 7716, 7680, 7716), (240264, BLOCK[0], BLOCK[0], 0)]


class Reset(BaseException):
    pass


class PowerCut(BaseException):
    pass


class Stuck(BaseException):
    pass


sys.print_exception = lambda e, f: traceback.print_exception(type(e), e, e.__traceback__, file=f)


def _reset():
    raise Reset()


machine.reset = _reset

# /flash is a temporary folder; every change to it counts as one step, and the
# power can go before any of them.
ROOT = [None]
STEPS = [0]
CUT = [None]
real_open, real = builtins.open, {n: getattr(os, n) for n in ("remove", "listdir", "stat", "mkdir", "rename", "rmdir")}


def _path(p):
    if isinstance(p, str) and (p == "/flash" or p.startswith("/flash/")):
        return ROOT[0] + p[6:]
    return p


def _step():
    STEPS[0] += 1
    if CUT[0] == STEPS[0]:
        raise PowerCut()


class CutFile:
    def __init__(self, f):
        self.f = f

    def write(self, s):
        try:
            _step()
        except PowerCut:
            self.f.write(s[:len(s) // 2])       # half a line got there
            raise
        return self.f.write(s)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()


def _open(p, mode="r", *a, **k):
    if isinstance(p, str) and p.startswith("/flash/") and "w" in mode and "b" not in mode:
        _step()
        return CutFile(real_open(_path(p), mode, *a, **k))
    return real_open(_path(p), mode, *a, **k)


def _wrap(n):
    def f(p, *a, **k):
        if n in ("remove", "rename") and isinstance(p, str) and p.startswith("/flash/"):
            _step()
        return real[n](_path(p), *[_path(x) for x in a], **k)
    return f


builtins.open = _open
for _n in real:
    setattr(os, _n, _wrap(_n))
_ls = os.listdir
os.listdir = lambda p=".": ["flash"] if p == "/" else _ls(p)

import code_link                                # noqa: E402
import fleet                                    # noqa: E402
import send_mode                                # noqa: E402
import bdial_server as BS                       # noqa: E402

A, B, C, D = ("AA:00:00:00:00:0%d" % i for i in (1, 2, 3, 4))


class Device:
    """One wand ("wand") or display ("icon_display")."""

    def __init__(self, air, mac, hub="wand", on=True, icons_wanted=99):
        self.air, self.mac, self.hub, self.on = air, mac, hub, on
        self.icons_wanted = icons_wanted        # asks for no more than this many, once
        self.state, self.at, self.rid = "idle", 0, 0
        self.game = None
        self.icons = set()
        self.queue = []
        self.pushes, self.heard, self.replaces = 0, 0, []

    def tell(self, msg):
        self.air.inbox.append((bytes(int(p, 16) for p in self.mac.split(":")), json.dumps(msg).encode()))

    def req(self, **more):
        self.rid = (self.rid + 1) % 256
        self.tell(dict({"type": "code_req", "id": self.rid, "slug": self.slug, "hub": self.hub}, **more))
        self.at = NOW[0]

    def hear(self, msg):
        if isinstance(msg, dict) and msg.get("type") == "code_push":
            self.pushes += 1
            if self.state == "idle":            # else: dropped by receive()'s poll
                self.heard += 1
                self.replaces.append(msg.get("replace"))
                self.slug, self.state, self.names = msg["slug"], "asked", None
                self.req(host=msg["host"])
        elif isinstance(msg, dict) and msg.get("type") == "code_offer" and msg["id"] == self.rid:
            if not msg["size"]:
                self.state = "idle"
                return
            if "icons" in msg:
                self.names = list(msg["icons"])
            self.chunks, self.got = msg["chunks"], 0
            self.state = "pull"
            self.ask()
        elif isinstance(msg, bytes) and self.state == "pull" and msg[2] == self.rid:
            self.got += 1
            self.at = NOW[0]
            if self.got >= self.chunks:
                self.tell({"type": "code_done", "id": self.rid, "ok": True, "why": ""})
                if self.icon:
                    self.icons.add(self.icon)
                else:
                    self.game = self.slug
                    self.icons = set()
                self.next()
            elif self.got % 8 == 0:
                self.ask()

    icon = None

    def ask(self):
        self.at = NOW[0]
        self.tell({"type": "code_get", "id": self.rid, "from": self.got, "n": 8})

    def next(self):
        if self.names and self.icons_wanted > 0:
            self.icons_wanted -= 1
            self.icon = self.names.pop(0)
            self.state = "asked"
            self.req(file=self.icon)
        else:
            self.icon = None
            self.icons_wanted = 99
            self.state, self.at = ("restarting" if self.hub == "icon_display" else "idle"), NOW[0]

    def step(self):
        t = NOW[0] - self.at
        if self.state in ("asked", "pull") and t > (3300 if self.icon else 5000):
            if self.icon:
                self.next()                     # skipped, as in _receive_icons
            else:
                self.state, self.at = "failing", NOW[0]
        elif self.state == "failing" and t > 900 or self.state == "restarting" and t > 2500:
            self.state = "idle"


class Air:
    """The fake espnow module's radio, shared by every start of the Dial."""

    def __init__(self):
        self.inbox, self.devices, self.refuse_after = [], [], None
        self.sends = 0

    def send(self, mac, msg, sync=True):
        for d in self.devices:
            if bytes(int(p, 16) for p in d.mac.split(":")) != mac:
                continue
            self.sends += 1
            if self.refuse_after is not None and self.sends > self.refuse_after:
                time.sleep_ms(2000)
                raise OSError(-12391, "ESP_ERR_ESPNOW_NO_MEM")
            if not d.on or d.state == "restarting":
                return False
            d.hear(bytes(msg) if bytes(msg[:2]) == b"CX" else json.loads(msg)) if isinstance(msg, bytes) \
                else d.hear(json.loads(msg))
            return True
        return mac == b"\xff" * 6


AIR = [None]


class ESPNow:
    def active(self, on): pass
    def config(self, **k): pass
    def add_peer(self, m): pass
    def del_peer(self, m): pass
    def send(self, *a): return AIR[0].send(*a)
    def irecv(self, t): return AIR[0].inbox.pop(0) if AIR[0].inbox else (None, None)


class WLAN:
    def __init__(self, i): pass
    def active(self, on): pass
    def disconnect(self): pass


sys.modules["espnow"].ESPNow = ESPNow
sys.modules["network"].WLAN, sys.modules["network"].STA_IF = WLAN, 0


class Usb:
    """The USB line: out is all the Dial said, todo the commands still to send."""
    out, todo, when = [], [], None


class Link:
    def __init__(self, on_command, debug=False):
        self.on = on_command

    def send(self, obj):
        Usb.out.append(json.loads(json.dumps(obj)))

    def pump(self, idle_ms=20, drain_ms=40):
        time.sleep_ms(5)
        for d in AIR[0].devices:
            d.step()
        if Usb.when is not None:
            Usb.when()
        if NOW[0] > 900000:
            raise Stuck("never came back to normal: %s %s" % (Dial.starts, Usb.out[-3:]))
        while Usb.todo:
            self.on(Usb.todo.pop(0))


send_mode.JsonLink = BS.JsonLink = Link


class Screen:
    shown = []

    def show_progress(self, done, total):
        self.shown.append((done, total))


def normal_run(self):
    """bdial_server.run() without its screens and card reader."""
    Dial.normal = self
    self.ui = Screen()
    self.st = types.SimpleNamespace(serving=lambda: True, reload=lambda: None, _field=False)
    self._rebuild_entries = lambda reload=True: None
    self._boot_scan_games()
    self._serve()
    while self.running:
        self.link.pump()
        if self._rescan_asked:
            self._rescan()
        self._serve()
        if Dial.stop():
            return


BS.BdialServer.run = normal_run
MAIN = compile(real_open(os.path.join(BD, "main.py")).read(), "main.py", "exec")


class Dial:
    """Starts main.py again after every restart."""
    normal, starts, stop = None, [], None

    @staticmethod
    def start(cause=2):
        machine.reset_cause = lambda: cause
        g = {"__name__": "main"}
        try:
            exec(MAIN, g)
        except Reset:
            Dial.starts.append("send" if g["SENDING"] else "normal")
            return True
        Dial.starts.append("send" if g["SENDING"] else "normal")
        return False

    @staticmethod
    def run(stop, limit=6):
        Dial.stop = staticmethod(stop)
        while Dial.start():
            limit -= 1
            assert limit, "restarts without end: %s" % Dial.starts


def of(t):
    return [o for o in Usb.out if o["type"] == t]


class Base(unittest.TestCase):
    ICONS = 5

    def setUp(self):
        ROOT[0] = tempfile.mkdtemp()
        NOW[0], STEPS[0], CUT[0], BLOCK[0] = 1000, 0, None, 25600
        Usb.out, Usb.todo, Usb.when = [], [], None
        Dial.starts, Screen.shown = [], []
        AIR[0] = self.air = Air()
        os.mkdir("/flash/games")
        os.mkdir("/flash/games/g_icons")
        for n, size in [("g.py", 3000), ("g_icon.py", 2000)] + \
                [("g_icons/i%02d.py" % i, 400) for i in range(self.ICONS)]:
            with real_open(_path("/flash/games/" + n), "w") as f:
                f.write("#" * size)
        self.wand1, self.wand2 = Device(self.air, A), Device(self.air, B)
        self.disp = Device(self.air, C, "icon_display")
        self.air.devices = [self.wand1, self.wand2, self.disp]
        self.hush = contextlib.redirect_stdout(io.StringIO())
        self.said = self.hush.__enter__()

    def tearDown(self):
        self.hush.__exit__(None, None, None)
        shutil.rmtree(ROOT[0])

    def send(self, macs=(A, B, C), **more):
        Usb.todo.append(dict({"cmd": "fleet.distribute", "slug": "g", "macs": list(macs), "id": 7}, **more))

    def finish(self):
        """Run until the send is over and the normal program is back."""
        n = [None]

        def stop():
            if not of("dist_done") or Dial.normal.fleet is not None and Dial.normal.fleet.sending:
                return False
            n[0] = n[0] or NOW[0]
            return NOW[0] - n[0] > 500
        Dial.run(stop)

    def flag(self):
        return os.path.exists(_path(fleet.FLAG))

    def assertWhole(self, *devices):
        for d in devices or self.air.devices:
            self.assertEqual(d.game, "g", d.mac)
            if d.hub == "icon_display":
                self.assertEqual(len(d.icons), self.ICONS)

    def results(self):
        return {o["mac"]: (o["ok"], o["why"]) for o in of("dist_progress") if o["ok"] is not None}


class Fast(Base):
    def test_no_restart_when_all_is_well(self):
        self.send()
        self.finish()
        self.assertEqual(Dial.starts, ["normal"])
        self.assertWhole()
        self.assertEqual([d.pushes for d in self.air.devices], [1, 1, 1])
        self.assertEqual(of("dist_done"), [{"type": "dist_done", "done": 3, "total": 3, "ok": 3}])

    def test_display_is_done_only_with_its_icons(self):
        seen = []
        Usb.when = lambda: seen.append(len(self.disp.icons)) if C in self.results() and not seen else None
        self.send([C])
        self.finish()
        self.assertEqual(seen, [self.ICONS])

    def test_display_that_stops_asking_is_a_failure(self):        # E1.3, Jan 1
        self.disp.icons_wanted = 1
        self.send([C])
        self.finish()
        self.assertEqual(self.results(), {C: (False, "icons missing")})
        self.assertEqual(Dial.starts, ["normal"])

    def test_game_without_icons(self):
        shutil.rmtree(_path("/flash/games/g_icons"))
        self.send([C])
        self.finish()
        self.assertEqual(self.results(), {C: (True, None)})

    def test_waits_for_a_wand_that_is_pulling(self):
        self.wand2.hear({"type": "code_push", "slug": "g", "host": "004c"})
        BLOCK[0] = 128
        self.send([A])
        self.finish()
        self.assertWhole(self.wand1, self.wand2)
        self.assertEqual(self.wand2.heard, 1)       # its own pull was not broken off


class Backup(Base):
    def test_too_little_memory(self):
        BLOCK[0] = 1536
        self.send(replace={A: "old1", C: "old3", D: "not_sent_to"})
        self.finish()
        self.assertEqual(Dial.starts, ["normal", "send", "normal"])
        self.assertWhole()
        self.assertEqual(self.results(), {A: (True, None), B: (True, None), C: (True, None)})
        self.assertEqual([d.replaces for d in self.air.devices], [["old1"], [None], ["old3"]])
        self.assertEqual([d.heard for d in self.air.devices], [1, 1, 1])
        self.assertFalse(self.flag())
        self.assertEqual(of("dist_restart")[0]["why"], "memory")
        i = [o["type"] for o in Usb.out]
        self.assertEqual(i[i.index("dist_restart") + 1], "bye")

    def test_refused_at_every_point(self):
        """The radio gives out after n sends, for every n, and is back after the restart."""
        n = 0
        while True:
            with self.subTest(n=n):
                self.air.refuse_after, self.air.sends = n, 0
                real_mode = send_mode.SendMode.run

                def run(mode):
                    self.air.refuse_after = None
                    real_mode(mode)
                send_mode.SendMode.run = run
                try:
                    self.send()
                    self.finish()
                finally:
                    send_mode.SendMode.run = real_mode
                self.assertWhole()
                self.assertEqual(self.results(), {A: (True, None), B: (True, None), C: (True, None)})
                if Dial.starts == ["normal"]:       # n is past the last send
                    break
                self.assertEqual(Dial.starts, ["normal", "send", "normal"])
                self.assertEqual(of("dist_done"), [{"type": "dist_done", "done": 3, "total": 3, "ok": 3}])
                self.assertFalse(self.flag())
            n += 1
            self.tearDown()
            self.setUp()
        self.assertGreater(n, 30)

    def test_only_the_rest_is_sent(self):
        """Devices that have it all are left alone."""
        def when():
            if self.air.refuse_after is None and A in self.results() and "send" not in Dial.starts \
                    and not of("dist_restart"):
                self.air.refuse_after = 0
            if of("dist_restart"):
                self.air.refuse_after = None
        Usb.when = when
        self.send()
        self.finish()
        self.assertEqual(self.wand1.heard, 1)
        self.assertWhole()

    def test_device_that_is_off_gets_one_try(self):
        BLOCK[0] = 1536
        self.wand2.on = False
        self.send()
        self.finish()
        self.assertEqual(self.results()[B], (False, "no_ack"))
        self.assertWhole(self.wand1, self.disp)
        self.assertEqual(Dial.starts.count("send"), 1)

    def test_refused_in_send_mode_does_not_restart_into_it(self):
        BLOCK[0] = 1536
        self.air.refuse_after = 0
        self.send()
        self.finish()
        self.assertEqual(Dial.starts, ["normal", "send", "normal"])
        self.assertFalse(any(ok for ok, _ in self.results().values()))
        self.assertEqual(len(self.results()), 3)

    def test_icons_incomplete_in_send_mode_is_told(self):
        BLOCK[0] = 1536
        self.disp.icons_wanted = 2
        self.send()
        self.finish()
        self.assertEqual(self.results()[C], (False, "icons missing"))
        self.assertEqual(of("dist_done")[0]["ok"], 2)

    def test_cannot_save_goes_on_as_before(self):
        BLOCK[0] = 1536
        real_save = fleet.Fleet.save

        def full(fl, who):
            with real_open(_path(fleet.FLAG), "w"):
                pass
            raise OSError(28)
        fleet.Fleet.save = full
        try:
            self.send()
            self.finish()
        finally:
            fleet.Fleet.save = real_save
        self.assertEqual(Dial.starts, ["normal"])
        self.assertWhole()
        self.assertFalse(self.flag())

    def test_not_in_the_middle_of_an_upload(self):
        BLOCK[0] = 1536
        Usb.todo.append({"cmd": "file.begin", "path": "/flash/games/h.py", "size": 5, "id": 1})
        self.send()
        self.finish()
        self.assertEqual(Dial.starts, ["normal"])


class Flag(Base):
    def job(self, text=None):
        fl = fleet.Fleet(None, Screen())
        fl.distribute(None, "g", [A, C])
        fl.save({"type": "identity", "device": "broadcast_dial"})
        if text is not None:
            with real_open(_path(fleet.JOB), "w") as f:
                f.write(text)

    def once(self):
        t = NOW[0]
        Dial.run(lambda: NOW[0] - t > 100)

    def test_missing(self):
        self.once()
        self.assertEqual(Dial.starts, ["normal"])

    def test_set(self):
        self.job()
        Dial.run(lambda: bool(of("dist_done")))
        self.assertEqual(Dial.starts, ["send", "normal"])
        self.assertWhole(self.wand1, self.disp)

    def test_after_a_pulled_cable(self):
        self.job()
        t = NOW[0]
        Dial.stop = staticmethod(lambda: NOW[0] - t > 100)
        self.assertFalse(Dial.start(cause=machine.PWRON_RESET))
        self.assertEqual(Dial.starts, ["normal"])
        self.assertFalse(self.flag())

    def test_damaged_job(self):
        self.job()
        good = real_open(_path(fleet.JOB)).read()
        for bad in ["", "{", "\x00" * 40, good[:-1].rsplit("\n", 1)[0] + "\n", good[:len(good) // 2],
                    good.replace('"g"', '"gone"'), good.replace(A, "nonsense"), good.replace("0, 2, 0, 2", "0, 9, 0, 2")]:
            with self.subTest(bad=bad[:30]):
                Dial.starts = []
                self.job(bad)
                self.once()
                self.assertEqual(Dial.starts, ["send", "normal"])
                self.assertFalse(self.flag())

    def test_no_job_file(self):
        self.job()
        real["remove"](_path(fleet.JOB))
        self.once()
        self.assertEqual(Dial.starts, ["send", "normal"])

    def test_crash_in_send_mode(self):
        self.job()
        real_load, send_mode.load = send_mode.load, lambda: 1 / 0
        try:
            self.once()
        finally:
            send_mode.load = real_load
        self.assertEqual(Dial.starts, ["send", "normal"])
        self.assertIn('"fatal"', self.said.getvalue())

    def test_power_lost_at_every_write(self):
        cut, tried = 1, 0
        while True:
            BLOCK[0] = 1536
            self.send()
            CUT[0] = cut
            try:
                self.finish()
                break                       # no step left to cut
            except PowerCut:
                tried += 1
            CUT[0] = None
            Usb.todo, Usb.out, Dial.starts = [], [], []
            with self.subTest(cut=cut):
                t = NOW[0]
                Dial.stop = staticmethod(lambda: NOW[0] - t > 100)
                self.assertFalse(Dial.start(cause=machine.PWRON_RESET))
                self.assertEqual(Dial.starts, ["normal"])
                self.assertFalse(self.flag())
                self.assertIn("g", Dial.normal._index)
                BLOCK[0] = 25600            # and a new send works
                for d in self.air.devices:
                    d.state, d.game, d.icon = "idle", None, None
                self.air.inbox = []
                self.send()
                self.finish()
                self.assertWhole()
            cut += 1
            self.tearDown()
            self.setUp()
        self.assertGreater(tried, 10)

    def test_power_lost_during_the_backup_send(self):
        for after in (1, 5, 20, 40):
            BLOCK[0] = 1536

            def when():
                if of("send_mode") and self.air.sends > after:
                    raise PowerCut()
            Usb.when = when
            self.send()
            with self.assertRaises(PowerCut):
                self.finish()
            Usb.when = None
            Dial.starts, t = [], NOW[0]
            Dial.stop = staticmethod(lambda: NOW[0] - t > 100)
            self.assertFalse(Dial.start(cause=machine.PWRON_RESET))
            self.assertEqual(Dial.starts, ["normal"])
            self.tearDown()
            self.setUp()


class App(Base):
    """What an app sees and may do while the Dial is in send mode."""

    def setUp(self):
        super().setUp()
        BLOCK[0] = 1536

    def at(self, ready, *cmds):
        said = []

        def when():
            if not said and ready():
                said.append(NOW[0])
                Usb.todo.extend(cmds)
        Usb.when = when
        return said

    def test_cancel(self):
        self.disp.on = self.wand2.on = True
        said = self.at(lambda: of("send_mode") and of("dist_progress"), {"cmd": "fleet.cancel", "id": 3})
        self.send()
        t = [None]
        self.finish()
        self.assertEqual(Dial.starts, ["normal", "send", "normal"])
        self.assertIn((False, "cancelled"), self.results().values())
        self.assertEqual(of("dist_done")[0]["done"], 3)
        self.assertLess(NOW[0] - said[0], 20000, t)

    def test_results_are_told_again_to_a_late_app(self):
        """USB was away: all results come again, and not before normal is back."""
        said = self.at(lambda: bool(of("dist_done")), {"cmd": "identify", "id": 4})
        self.send()
        self.finish()
        i = [o for o in Usb.out if o.get("id") == 4][0]
        self.assertEqual((i["device"], i["send_mode"]), ("broadcast_dial", 1))
        after = Usb.out[Usb.out.index(i):]
        self.assertEqual({o["mac"] for o in after if o["type"] == "dist_progress" and o["ok"]}, {A, B, C})
        self.assertEqual([o["type"] for o in after].count("dist_done"), 1)
        self.assertLess(NOW[0] - said[0], 5000)

    def test_no_app_at_all(self):
        self.send()
        self.finish()
        self.assertLess(NOW[0], 120000)

    def test_upload_and_send_another_game_here(self):
        import base64
        said = self.at(lambda: bool(of("dist_done")),
                       {"cmd": "identify", "id": 1},
                       {"cmd": "file.begin", "path": "/flash/games/h.py", "size": 3, "id": 2},
                       {"cmd": "file.chunk", "seq": 0, "data": base64.b64encode(b"h=1").decode(), "id": 3},
                       {"cmd": "file.end", "id": 4}, {"cmd": "games.rescan", "active": "h", "id": 5},
                       {"cmd": "fleet.scan", "id": 6})
        again = []

        def when2(first=Usb.when):
            first()
            if said and not again and NOW[0] - said[0] > 8000:
                again.append(1)
                Usb.todo.append({"cmd": "fleet.distribute", "slug": "h", "macs": [A], "id": 8})
        Usb.when = when2
        self.send()

        def stop():
            return len(of("dist_done")) > 2 and Dial.starts[-1:] == ["send"]
        Dial.run(stop)
        replies = {o["id"]: o["type"] for o in Usb.out if o.get("id") in range(2, 9)}
        self.assertEqual(replies, {2: "ok", 3: "ok", 4: "ok", 5: "ok", 6: "ok", 7: "ok", 8: "ok"})
        self.assertEqual(self.wand1.game, "h")
        self.assertEqual(Dial.normal._active, "h")
        self.assertEqual(Dial.starts, ["normal", "send", "normal"])

    def test_failed_upload_then_idle(self):
        said = self.at(lambda: bool(of("dist_done")), {"cmd": "identify", "id": 1},
                       {"cmd": "file.begin", "path": "/flash/games/h.py", "size": 3, "id": 2},
                       {"cmd": "file.chunk", "seq": 4, "data": "", "id": 3})
        self.send()

        def stop():
            return bool(said) and Dial.starts[-1:] == ["send"]
        Dial.run(stop)
        self.assertEqual([o["code"] for o in of("error")], ["bad_seq"])
        self.assertTrue(send_mode.IDLE_MS <= NOW[0] - said[0] < send_mode.IDLE_MS + 5000)
        self.assertNotIn("h", Dial.normal._index)
        self.assertFalse(os.path.exists(_path("/flash/games/h.py.part")))

    def test_other_commands_get_a_clear_error(self):
        self.at(lambda: bool(of("send_mode")), {"cmd": "tags.write", "id": 9}, {"cmd": "games.clear", "id": 10})
        self.send()
        self.finish()
        self.assertEqual([(o["id"], o["code"]) for o in of("error")], [(9, "sending"), (10, "sending")])
        self.assertWhole()

    def test_start_stop_find(self):
        self.at(lambda: bool(of("send_mode")), {"cmd": "fleet.start", "slug": "g", "macs": [A], "id": 11},
                {"cmd": "fleet.stop", "macs": [A], "id": 12}, {"cmd": "fleet.find", "mac": A, "id": 13})
        self.send()
        self.finish()
        self.assertEqual([(o["id"], o["cmd"]) for o in of("ok") if o["id"] > 10],
                         [(11, "fleet.start"), (12, "fleet.stop"), (13, "fleet.find")])


class NothingElseLoaded(unittest.TestCase):
    def test_imports(self):
        import re
        src = real_open(os.path.join(BD, "send_mode.py")).read()
        mods = set(re.findall(r"^\s*(?:from|import) (\w+)", src, re.M))
        self.assertEqual(mods, {"gc", "json", "os", "time", "machine", "M5",
                                "json_link", "code_link", "fleet", "game_upload"})


if __name__ == "__main__":
    unittest.main(warnings="ignore")
