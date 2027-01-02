"""
fake_boards.py -- both boards of the bar, with their real programs
==================================================================
Import this first. lib/bar_main.py and lib/bar_bluetooth.py run as they are, joined by
a made-up serial wire, with 12 made-up Splats and wands on a made-up radio. Time moves
only when the main board sleeps; the rest of the world then runs. Each pass of a loop
costs STEP_MS, a GUESS: it shows that the two programs fit together, not how fast they are.
Runs on CPython (run()) and on MicroPython's unix port (script()).
"""

import json
import os
import sys
UPY = sys.implementation.name == "micropython"
if not UPY:                      # before the clock is replaced
    import tempfile
    import threading
from fakes import Bus, FakePN532, FakeTwist, Pixels, Random, Reset, clock, uart_pair
import fake_air
from fake_air import Air, device
from fake_ble import BLE, Splat
import bar_config as cfg
import device_cfg
import game_store

if UPY:
    tmp = f"/tmp/splat_bar_{int.from_bytes(os.urandom(4), 'little')}"
    os.mkdir(tmp)
else:
    tmp = tempfile.mkdtemp()
    sys.dont_write_bytecode = True
device_cfg.PATH = tmp + "/device.json"
game_store.GAMES_DIR = tmp + "/games"
os.mkdir(tmp + "/games")
sys.path.append(tmp + "/games")
import game_slots
import bar_main
import bar_watchdog
from bar_bluetooth import BluetoothBoard
from bar_watchdog import Watchdog

bar_watchdog.CRASH_LOG = tmp + "/crash.txt"
bar_watchdog.NO_WDT = tmp + "/no_wdt"
MAIN_BOOT_MS = 2500      # GUESS
BT_BOOT_MS = 1500        # GUESS
plain_sleep = clock.sleep_ms


def game(slug, text):
    """A bar game, in /games on the main board."""
    with open(f"{tmp}/games/{slug}.py", "w") as f:
        f.write(text)
    sys.modules.pop(slug, None)


class Over(BaseException):
    """The script has ended."""


class ResetPin:
    """The wire to EN."""

    def __init__(self, world):
        self.world, self.level, self.pulses = world, 1, []

    def value(self, v):
        if v == 0:
            self.at = clock.ticks_ms()
        elif self.level == 0:
            self.pulses.append(clock.ticks_ms() - self.at)
            self.world.restart_bt()
        self.level = v


class World:
    def __init__(self, splats=12, step_ms=2, bare=False, seed=1, cls=None, air=None):
        self.step_ms = step_ms
        self.rnd = Random(seed)
        BLE.one = None
        self.ble = BLE()
        self.ble.limit = 12
        self.ble.splats = [Splat(i + 1) for i in range(splats)]
        self.u_main, self.u_bt = uart_pair()
        self.air = air or Air(seed=seed)
        self.mgr = device(self.air, 1, cls)
        self.teacher = device(self.air, 2, cls)
        self.np = Pixels()
        self.twist, self.nfc = FakeTwist(), FakePN532()
        self.twist.gone = self.nfc.gone = bare
        self.pin = ResetPin(self)
        self.spots_file = f"{tmp}/spots{id(self)}.json"
        self.wands = []
        self.every_ms = []       # called each pass: the test's children
        self.on_boot = lambda board: None
        self.main = self.bt = None
        self.bt_boots = self.main_boots = 0
        self.bt_on_at = clock.ticks_ms()
        self.bt_hangs = False
        self.main_reset_at = None
        self._inside = False
        self._until = None
        self.slowest = 0

    # ─── The boards ───────────────────────────

    def restart_bt(self):
        """Its Splats stay "connected" for a while, then advertise again."""
        self.bt = None
        self.bt_hangs = False
        self.u_bt.rx.data = b""
        self.bt_on_at = clock.ticks_ms() + BT_BOOT_MS
        b = self.ble
        b.handler = b.scan = b.pending = None
        b.queue = []
        for s in b.splats:
            s.conn, s.listening, s.lost_at, s.sounding = None, False, None, False
            s.quiet_since = clock.ticks_ms()

    def _boot_bt(self):
        self.bt_boots += 1
        self.bt_dog = Watchdog()
        self.bt_dog.start()
        self.bt = BluetoothBoard(self.u_bt, self.bt_dog)
        self.on_boot(self.bt)

    def boot_main(self):
        self.main_boots += 1
        self.main = None
        t = clock.ticks_ms() + MAIN_BOOT_MS
        while clock.ticks_ms() < t:
            self.sleep_ms(self.step_ms)
        self.u_main.rx.data = b""
        self.mgr.enow.box = []
        self.main_dog = Watchdog()
        self.main_dog.start()
        me = "".join(["%02x" % b for b in self.mgr.enow.mac])
        self.main = bar_main.MainBoard(self.u_main, self.mgr, me, self.np, Bus(self.twist, self.nfc),
                                       self.pin, self.main_dog, conf=device_cfg.load(), spots_file=self.spots_file)
        self.mgr.status_extra = self.main.status
        work, last = self.main.work, [clock.ticks_ms()]

        def timed(**k):                  # the longest time without a pass
            now = clock.ticks_ms()
            self.slowest = max(self.slowest, now - last[0])
            last[0] = now
            work(**k)
        self.main.work = timed
        self.main.reader._progress = lambda frame: timed()
        self.on_boot(self.main)

    # ─── Time ─────────────────────────────────

    def sleep_ms(self, ms):
        """What time.sleep_ms is while run() runs: the main board's sleep."""
        if self._inside:
            return plain_sleep(ms)
        end = clock.ticks_ms() + ms
        self._pass()
        while clock.ticks_ms() < end:
            self._pass()

    def _pass(self):
        self._inside = True
        plain_sleep(self.step_ms)
        now = clock.ticks_ms()
        try:
            for f in self.every_ms:
                f(now)
        except Exception as e:           # the test's own error, not the board's
            raise SystemExit(f"test: {e!r}")
        self.ble.run()
        if self.bt is None and now >= self.bt_on_at:
            self._boot_bt()
        if self.bt and not self.bt_hangs:
            self.bt.step()
        if self.bt and self.bt_dog._wdt and self.bt_dog._wdt.expired():
            self.restart_bt()
        for w in self.wands:
            w.step(now)
        self._inside = False
        if self.main and self.main_dog._wdt.expired():
            raise Reset()
        if self.main_reset_at is not None and now >= self.main_reset_at:
            self.main_reset_at = None
            raise Reset()
        if self._until and self._until():
            self._back.release()         # to the test, until its next run()
            self._turn.acquire()

    def run(self, ms, until=None):
        """Until `ms` have passed or until() holds: True. A game goes on in the next run()."""
        end = clock.ticks_ms() + ms
        self.held = False

        def stop():
            self.held = bool(until and until())
            return self.held or clock.ticks_ms() >= end
        self._until = stop
        self._go()
        return self.held

    def _go(self):
        # The program runs in a thread of its own, so that a test can look in between.
        if not hasattr(self, "_thread"):
            self._turn, self._back = threading.Semaphore(0), threading.Semaphore(0)
            self.error = None
            self._thread = threading.Thread(target=self._program, daemon=True)
            self._thread.start()
        clock.sleep_ms = self.sleep_ms
        self._turn.release()
        self._back.acquire()
        clock.sleep_ms = plain_sleep
        if self.error:
            raise self.error

    def script(self, steps):
        """steps: a generator. It yields ms to wait, or (ms at most, until), and runs
        between two passes. No threads, so this works in MicroPython too."""
        wake = [0, None]

        def step(now):
            if now >= wake[0] or wake[1] and wake[1]():
                try:
                    x = next(steps)
                except StopIteration:
                    raise Over()
                wake[:] = (now + x[0], x[1]) if isinstance(x, tuple) else (now + x, None)
        self.every_ms.append(step)
        clock.sleep_ms = self.sleep_ms
        try:
            self._boards()
        except Over:
            pass
        clock.sleep_ms = plain_sleep

    def _program(self):
        self._turn.acquire()
        try:
            self._boards()
        except BaseException as e:
            self.error = e
            self._back.release()

    def _boards(self):
        self.boot_main()
        while True:
            try:
                while True:
                    self.main.idle()
                    clock.sleep_ms(1)
            except Reset:
                self.main = None
                self.boot_main()

    # ─── For the test ─────────────────────────

    def up(self):
        return len(self.main.far.up) if self.main else 0

    def splat(self, spot):
        """The Splat on a spot."""
        return self.ble.at(self.bt.bar.links[spot].addr)

    def start(self, name):
        self.teacher.enow.send(fake_air.BROADCAST, json.dumps({"type": "start_game", "name": name}), False)

    def stop(self):
        self.teacher.enow.send(fake_air.BROADCAST, json.dumps({"type": "stop"}), False)

    def tap(self, spot, ms=120):
        s = self.splat(spot)
        self.ble.press(s, True)
        self.run(ms)
        self.ble.press(s, False)
        self.run(60)
