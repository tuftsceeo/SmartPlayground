"""
bar_main.py -- the main board's program
=======================================
NOT VERIFIED ON HARDWARE. Started by boards/main/main.py, after the radio has its memory.

step() is one pass over everything: radio, serial link, relay, knob, card reader, lights.
It never waits. The idle loop calls it, and so does a running game, from tick() and
wait(). What takes long (loading a game, fetching one) is only noted there, in `next`,
and done by the idle loop after the game has ended.

Runs without rings, knob and reader: they are looked for now and then.

Splats go to whoever asks first, a wand or a bar game (bar_relay.py). A game file says how
many it needs: BAR_SPLATS = 4. It gets exactly that many, or it doesn't start and the
game before it goes on.
"""

import gc
import json
import os
import sys
import time

import bar_config as cfg
import bar_link as L
import game_store
from bar_far import FarSplats
from bar_game import Bar, Stop
from bar_knob import Knob, KnobMenu, Twist
from bar_lights import Lights
from bar_nfc import BarPN532, CardReader
from bar_relay import Relay

VERSION = "1"
KIND = "splat_bar"
SPOTS_FILE = "/spots.json"
AWAKE = b"splatbar"     # in the RTC's memory as long as there was power
SAY_MAX = 40            # messages to wands waiting for the radio


def switched_on():
    """Was the power off? A watchdog, a crash and machine.reset() give other causes. A short
    dip in the power gives this one, but then the RTC's memory is normally still there.
    Not tried on a board. The reset button probably counts as switching on."""
    import machine
    rtc = machine.RTC()
    was = rtc.memory() == AWAKE
    rtc.memory(AWAKE)
    return machine.reset_cause() == machine.PWRON_RESET and not was


def splats_needed(slug):
    """BAR_SPLATS of a game file, 1 to 12, or None. Read as text: loading it takes memory,
    and the running game may have to go on."""
    try:
        with open(game_store.path(slug)) as f:
            for line in f:
                name, _, n = line.partition("=")
                if name.rstrip() == "BAR_SPLATS":
                    n = int(n.partition("#")[0])
                    return n if 1 <= n <= cfg.SPOTS else None
    except (OSError, ValueError):
        pass
    return None


class ResetWire:
    """D1 to the Bluetooth board's EN. pin: open-drain, and let go."""

    def __init__(self, pin):
        self.pin = pin
        self.used = 0
        self._down_at = time.ticks_ms()
        self._used_at = None

    def poll(self, up):
        now = time.ticks_ms()
        if up:
            self._down_at = now
            self._used_at = None
        elif (time.ticks_diff(now, self._down_at) >= cfg.RESET_AFTER_MS
                and (self._used_at is None or time.ticks_diff(now, self._used_at) >= cfg.RESET_AGAIN_MS)):
            self._used_at = now
            self.used += 1
            print("  bar: no Bluetooth board for 10 s, restarting it")
            if self.pin:
                self.pin.value(0)
                time.sleep_ms(cfg.RESET_LOW_MS)
                self.pin.value(1)        # open-drain: let go, not driven


class PullRadio:
    """ESPNowManager for espnow_code.receive(), which waits inside: the board runs on."""

    def __init__(self, board):
        self._board = board

    def poll(self, timeout_ms=0):
        board = self._board
        board.work(radio=False)
        kind, d, mac = board.radio.poll(timeout_ms)
        if kind in ("raw", "stop", "start_game"):
            board._message(kind, d, mac)     # receive() leaves these alone
        return kind, d, mac

    def __getattr__(self, name):
        return getattr(self._board.radio, name)


class MainBoard:
    """radio: an ESPNowManager. np: 96 NeoPixels. me: the bar's address, 12 hex digits."""

    def __init__(self, uart, radio, me, np, i2c, pin=None, dog=None, tick=None,
                 conf=None, spots_file=SPOTS_FILE):
        self.radio = radio
        self.dog = dog
        self._tick = tick                # reads USB, so that Ctrl-C works
        self._spots_file = spots_file
        self.conf = conf or {}           # /device.json
        radio.cls = self.conf.get("cls")
        self.link = L.Link(uart)
        self._linked = False
        self._linked_ever = False
        self._link_at = time.ticks_ms()
        self.addrs = self._load_spots()
        self.far = FarSplats(self.link, self._press, self._up, self._addrs)
        self.relay = Relay(me, self._send, self.far.do, radio.cls)
        self.wire = ResetWire(pin)
        self.lights = Lights(np)
        self._mirrored = [None] * cfg.SPOTS
        self.twist = Twist(i2c)
        self.knob = Knob(self.twist)
        self._knob_fails = 0
        self._knob_at = None
        self.menu = KnobMenu(lambda: [i for i, a in enumerate(self.addrs) if a])
        self.commands = {"stop"}
        self.reader = CardReader(BarPN532(i2c), self.commands, {"getcode", "claim"}, on_progress=self.work,
                                 on_card=self.lights.card, on_bad=self.lights.failed)
        self.bar = None                  # the running game's Bar
        self.running = None              # and its name
        self.ending = False              # it has to stop
        self.next = None                 # ("game", slug) or ("pull", slug, host, replace, card)
        self._started = None             # (name, ms, how long the same is a copy) of the last Start
        self._say = []
        self._note_games()

    # ─── Every pass ───────────────────────────

    def step(self):
        """One pass of the loop, without the sleep."""
        self.work()
        got = self.reader.poll()
        if got and got[0]:
            self._card(got[0])

    def work(self, radio=True):
        """All but the card reader, so this may run between the pages of a card."""
        if self.dog:
            self.dog.feed()
        if self._tick:
            self._tick()
        if radio:
            for _ in range(8):
                kind, data, mac = self.radio.poll()
                if kind is None:
                    break
                self._message(kind, data, mac)
        self._serial()
        self.wire.poll(self.link.up)
        self.relay.poll(self.far.known())
        while self._say and self._send(self._say[0]):
            self._say.pop(0)
        self._knob()
        self.far.poll()
        self._draw()

    # ─── Serial link ──────────────────────────

    def _serial(self):
        for kind, d in self.link.poll():
            if kind == "up":
                self.far.lost_link()     # also after a restart too quick to be noticed
                self._linked_ever = True
                self.link.send(L.SPOTS, L.pack_spots(self.addrs))
            else:
                self.far.take(kind, d)
        if self.link.up != self._linked:
            self._linked = self.link.up
            self._link_at = time.ticks_ms()
            if not self._linked:
                self.far.lost_link()

    def _addrs(self, addrs):
        n = self.link.peer_limit         # on stock firmware it knows only the first 4
        addrs = addrs[:n] + self.addrs[n:]
        if addrs == self.addrs:
            return
        old, self.addrs = self.addrs, addrs
        for spot in range(cfg.SPOTS):
            if old[spot] and old[spot] != addrs[spot]:
                self.relay.replaced(spot)
        try:
            with open(self._spots_file + ".tmp", "w") as f:
                json.dump(["".join(["%02x" % b for b in a]) if a else None for a in addrs], f)
            os.rename(self._spots_file + ".tmp", self._spots_file)
        except OSError as e:
            print(f"  [WARN] spots not saved: {e}")

    def _load_spots(self):
        try:
            with open(self._spots_file) as f:
                got = [bytes([int(a[i:i + 2], 16) for i in range(0, 12, 2)]) if a else None
                       for a in json.load(f)]
            if len(got) == cfg.SPOTS:
                return got
        except (OSError, ValueError, TypeError):
            pass
        return [None] * cfg.SPOTS

    def _press(self, spot, down):
        self.relay.press(spot, down)     # nobody has it: nothing happens (user, 2027-01-02)

    def _up(self, spot, up):
        self.relay.connected(spot, up)

    # ─── Radio ────────────────────────────────

    def _send(self, text):
        """To everybody, without waiting. True if the radio took it."""
        try:
            self.radio.enow.send(b"\xff\xff\xff\xff\xff\xff", text, False)
            return True
        except (OSError, AttributeError):
            return False                 # its queue is full, or there is no radio

    def say(self, d):
        """A bar game's message to its wands. False if too many wait."""
        if len(self._say) >= SAY_MAX:
            return False
        if self.radio.cls:
            d["cls"] = self.radio.cls
        self._say.append(json.dumps(d, separators=(",", ":")))
        return True

    def _message(self, kind, d, mac):
        if kind == "raw":
            if not isinstance(d, dict):
                return
            if d.get("type") in ("bar_in", "bar_say"):
                if self.bar:
                    self.bar.take(d, mac)
            elif cfg.RELAY_ON:
                # Before the Splats have reported, a wand that asks would hear "full", and that
                # is for good. So no answer yet: it asks again.
                if (d.get("type") != "bar_ask" or self.far.known()
                        or mac.replace(":", "").lower() in self.relay.members):
                    self.relay.take(d, mac)
        elif kind == "stop":
            self.stop_all()
        elif kind == "start_game":
            name = d.get("name")
            if name != "finddevice":
                self._start(name)
        elif kind == "code_push":
            self._fetch(d.get("slug") or "", d.get("host") or "", d.get("replace") or "", False)
        elif kind == "set_config":
            import device_cfg
            try:
                new = device_cfg.set_config(self.conf, d)
            except OSError as e:
                print(f"  [WARN] set_config not saved: {e}")
                return
            if new is not None:
                self.conf = new
                self.radio.broadcast_status_report(None, self.radio.get_rssi(mac))

    def status(self):
        """For status_report."""
        import game_slots
        d = game_slots.report("")
        d.update(self.conf)
        if self.running:
            d["r"] = self.running
        d["v"] = VERSION
        return d

    def _start(self, name):
        now = time.ticks_ms()
        old = self._started
        if old and old[0] == name and time.ticks_diff(now, old[1]) < old[2]:
            return                       # a copy of the last Start
        ok = True
        if game_store.exists(name):
            ok = self._begin(name)
        else:
            self._end(None)              # only the wands have it: the class has moved on
        self._started = (name, now, cfg.START_AGAIN_MS if ok else cfg.REFUSED_AGAIN_MS)

    def _begin(self, name):
        """Give a game its Splats and let the idle loop run it. If there are too few, the
        running game goes on."""
        n = splats_needed(name)
        if n is None or not self.relay.start_game(n):
            print(f"  {name}: " + ("no BAR_SPLATS from 1 to 12" if n is None else f"needs {n} Splats"))
            self.lights.failed()
            return False
        self.ending = True
        self.next = ("game", name)
        return True

    def _fetch(self, *what):
        self._end(("pull",) + what)

    def _end(self, next):
        """The running game, and one that was about to run."""
        self.ending = True
        self.next = next
        self.relay.end_game()

    # ─── Cards and knob ───────────────────────

    def _card(self, text):
        print(f"  card: {text}")
        if text == "stop":
            self.stop_all()
        elif text.startswith("getcode"):
            from nfc_reader import split_prefixed
            _, slug, host = split_prefixed(text)
            self._fetch(slug or "", host or "", "", True)
        elif text.startswith("claim"):
            self._claim(text)
        else:
            self._start(text)            # only here, not on the wands (user, 2027-01-02)

    def _claim(self, text):
        """"claim@7a3f", as for the wands: the class label, which is a Dial's or Box's id."""
        import device_cfg
        from nfc_reader import split_prefixed
        cls = split_prefixed(text)[2]
        try:
            self.conf = device_cfg.set_cls(self.conf, cls)
        except OSError as e:
            print(f"  [WARN] class label not saved: {e}")
            cls = None
        if not cls:
            self.lights.failed()
            return
        self.radio.cls = cls
        self.relay.label(cls)

    def stop_all(self):
        """"Stop", or the knob held for 2 s: nobody has a Splat, and all are dark."""
        self._end(None)
        self._started = None
        self.relay.stop()
        for spot in range(cfg.SPOTS):
            self.far.dark(spot)

    def _knob(self):
        now = time.ticks_ms()
        fault = self.lights.fault
        if self._knob_fails >= cfg.KNOB_GONE and time.ticks_diff(now, self._knob_at) < cfg.KNOB_RETRY_MS:
            acts = self.menu.tick()
        else:
            self._knob_at = now
            acts = self.menu.poll(self.knob)
            self._knob_fails = 0 if self.twist.ok else self._knob_fails + 1
        self.menu.fault = fault
        for act in acts:
            name = act[0]
            if name == "point":
                self.far.point(act[1])
            elif name == "stop_clear":
                self.stop_all()
            elif name == "switch":
                self.relay.switch(*act[1])
            else:
                if name != "reset":      # a reset Splat stays with who has it
                    self.relay.free(act[1], leaving=name == "unpair")
                if name != "release":
                    for spot in act[1]:
                        self.far.order(spot, name)

    def _draw(self):
        lights, far = self.lights, self.far
        down = time.ticks_diff(time.ticks_ms(), self._link_at)
        lights.fault = not self.link.up and down >= (
            cfg.FAULT_MS if self._linked_ever else cfg.FAULT_START_MS)
        for spot in range(cfg.SPOTS):
            if far.leds[spot] != self._mirrored[spot]:
                self._mirrored[spot] = far.leds[spot]
                lights.mirror(spot, far.leds[spot])
            lights.pairing[spot] = far.state[spot] == "looking"
            lights.error[spot] = far.state[spot] == "error"
        self.menu.draw(lights, self.twist)
        lights.render()

    # ─── What takes long: the idle loop ───────

    def idle(self):
        """One pass while no game runs."""
        self.step()
        job, self.next = self.next, None
        self.ending = False
        if job and job[0] == "game":
            self.play(job[1])
        elif job:
            self.pull(*job[1:])

    def _note_games(self):
        """The games a card may start."""
        self.commands.clear()
        self.commands.add("stop")
        for slug in game_store.slugs():
            self.commands.add(slug)

    def _unload(self, slug):
        if slug in sys.modules:
            del sys.modules[slug]
        gc.collect()

    def play(self, slug):
        """Load a game, which has its Splats already, and run it until it ends. True if it
        ran without an error."""
        mine = self.relay.game
        if mine is None:                 # stopped
            return False
        self._unload(slug)
        ok = False
        try:
            if self.dog:
                self.dog.feed()
            mod = __import__(slug)
            print(f"  game: {slug}")
            self.running = slug
            self.radio.class_only = getattr(mod, "CLASS_ONLY", False) is True
            self.bar = Bar(self, slug)
            self.bar.begin()
            mod.play(self.bar)
            ok = True
        except Stop:
            ok = True
        except Exception as e:
            print(f"  [FAIL] game {slug}")
            sys.print_exception(e)
            self.lights.failed()
        finally:
            self.bar = self.running = None
            self.radio.class_only = False
            self._say = []
            if self.relay.game is mine:  # else the next game's are there already
                self.relay.end_game()
            self._unload(slug)
        return ok

    def pull(self, slug, host, replace, card):
        """Fetch a game from a Dial or Box, then play it."""
        import espnow_code
        self._unload(slug)
        ok = espnow_code.receive(PullRadio(self), slug=slug, hubtype=KIND, verbose=True, host_id=host)
        if ok is not True:
            # A game for wands only has no file for the bar: no error, unless a card asked.
            if card or ok not in ("nohost", "norequest"):
                self.lights.failed()
            return False
        name = (espnow_code.LAST_STATS or {}).get("name") or slug
        import game_slots
        for old in game_slots.record(name, replace):
            self._unload(old)
        self._note_games()
        if not self.ending:              # no Stop or other Start came meanwhile
            return self._begin(name)
        return True


def start():
    """On the board. Never returns."""
    import machine
    import neopixel
    from espnow_manager import ESPNowManager, get_own_mac
    radio = ESPNowManager()
    try:
        radio.init()
    except Exception as e:
        sys.print_exception(e)
    import device_cfg
    import stdin_drain
    from bar_watchdog import Watchdog, run
    game_store.ensure_dir()
    if game_store.GAMES_DIR not in sys.path:
        sys.path.append(game_store.GAMES_DIR)
    dog = Watchdog()
    if switched_on():                    # a new day: no Splat has a light position
        try:
            os.remove(SPOTS_FILE)
        except OSError:
            pass
    # Own pull-ups too: with no knob and no reader the wires would float, and each try be slow.
    sda, scl = [machine.Pin(n, machine.Pin.IN, machine.Pin.PULL_UP) for n in (cfg.I2C_SDA, cfg.I2C_SCL)]
    i2c = machine.SoftI2C(sda=sda, scl=scl, freq=cfg.I2C_FREQ)
    pin = machine.Pin(cfg.RESET_PIN, machine.Pin.OPEN_DRAIN, value=1)
    np = neopixel.NeoPixel(machine.Pin(cfg.LED_PIN), cfg.SPOTS * cfg.LEDS_PER_RING)
    board = MainBoard(L.open_uart(), radio, get_own_mac().replace(":", "").lower(), np, i2c, pin,
                      dog, stdin_drain.Drainer().tick, device_cfg.load())
    radio.status_extra = board.status
    radio.set_status_provider(lambda: None, kind=KIND)
    try:
        import bar_bench                 # only there when bench/two_boards.py put it there
        bar_bench.Bench(board)
    except ImportError:
        pass

    def loop(dog):
        dog.start()
        while True:
            board.idle()
            time.sleep_ms(1)

    run(loop, dog)
