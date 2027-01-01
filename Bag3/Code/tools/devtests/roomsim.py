"""A room of teacher hubs and wands on one virtual clock and one fake radio.

Every device runs its real firmware in its own set of modules:
  Wand  Wand Module/main.py main(), with everything it imports.
  Hub   Broadcast Dial (bdial_server.BdialServer) or Box (bbox_server.BboxServer)
        with the real json_link, code_link, code_sender and fleet. run() needs
        the M5 screen, so _hub_loop() repeats its serve loop with a stub screen.
Only the drivers under the firmware are fake (radio, NFC chip, accelerometer,
fuel gauge, light sensor, pins, USB serial).

Clock. One thread per device, one running at a time. time.sleep_ms() and a
waiting radio or serial read park the thread until virtual time gets there; no
real sleeps. The script driving the room is a task too: it calls room.wait(ms).
The same seed gives the same run.

Radio (class Air). One shared channel at 1 Mbit/s. Devices with something to
send draw a random backoff; a tie is a collision. Broadcasts are sent once;
unicasts are retried until acknowledged. Each device has the receive buffer
its firmware asks for (rxbuf); a frame that does not fit is dropped, after the
sender has already had its acknowledgement, as on the ESP32. `loss`, `dup` and
`delay_ms` add random loss, repeats and lateness.

Code run time is not simulated: only sleeps, driver waits and airtime take
virtual time. The *_MS constants stand in for the rest.

Used by test_room.py (the room), room_bench.py (bench comparison) and
test_roomsim.py (checks of the radio).
"""
import builtins
import heapq
import json
import os
import random
import shutil
import subprocess
import tempfile
import threading
import traceback
import types

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.abspath(os.path.join(HERE, "..", ".."))      # Bag3/Code
STUBS = os.path.join(HERE, "stubs")
DIAL_DIR = "TeacherTools/BroadcastDial/BDialFirmware"
BOX_DIR = "TeacherTools/BroadcastBox/BBoxFirmware"
WAND_DIR = "Wand Module"
BCAST = b"\xff" * 6

# Time a pass takes beyond the sleeps in the firmware. Set from the 2026-11-18
# bench log: two report copies are 0.21 s apart from a sleeping wand (two
# passes of 100 ms plus ACCEL_MS) and 0.49-0.53 s from an awake one (one pass
# of 450 ms plus NFC_EXTRA_MS). Each wand draws its own value.
ACCEL_MS = (4, 12)
NFC_EXTRA_MS = (25, 60)
LED_MS = 1              # NeoPixel write
HUB_WORK_MS = 6         # guess: screen and touch work per hub loop
MSG_MS = 0              # not measured: reading and parsing one message
NFC_CMD_MS = 20         # guess: one PN532 command with a card present


class _Kill(BaseException):
    pass


class _Reset(BaseException):
    pass


# -- clock ------------------------------------------------------------------

class _Task:
    def __init__(self, name):
        self.name = name
        self.lock = threading.Lock()
        self.lock.acquire()
        self.token = 0
        self.parked = False
        self.done = False
        self.thread = None


class Clock:
    def __init__(self):
        self.now = 0.0
        self._heap = []
        self._seq = 0
        self.cur = _Task("script")
        self.tasks = []
        self.dead = False
        self.switches = 0

    def _push(self, t, what, token):
        self._seq += 1
        heapq.heappush(self._heap, (t, self._seq, what, token))

    def after(self, ms, fn):
        self._push(self.now + ms, fn, None)

    def spawn(self, name, fn, start_ms=0):
        t = _Task(name)

        def body():
            t.lock.acquire()
            try:
                if not self.dead:
                    fn()
            except _Kill:
                pass
            t.done = True
            if not self.dead:
                self._next(None)
        t.thread = threading.Thread(target=body, daemon=True, name=name)
        t.parked = True
        self.tasks.append(t)
        self._push(self.now + start_ms, t, 0)
        t.thread.start()
        return t

    def wait(self, ms):
        """Park the running task for ms, or until wake()."""
        if self.dead:
            raise _Kill()
        me = self.cur
        me.token += 1
        me.parked = True
        self._push(self.now + max(0, ms), me, me.token)
        self._next(me)
        if self.dead and me.thread is not None:
            raise _Kill()

    def wake(self, task):
        if task is not None and task.parked:
            task.token += 1
            self._push(self.now, task, task.token)

    def _next(self, me):
        while True:
            t, _, what, token = heapq.heappop(self._heap)
            if token is None:
                self.now = t
                what()
                continue
            if token != what.token or what.done:
                continue
            self.now = t
            what.parked = False
            self.cur = what
            if what is me:
                return
            self.switches += 1
            what.lock.release()
            if me is not None:
                me.lock.acquire()
            return

    def close(self):
        self.dead = True
        for t in self.tasks:
            if not t.done:
                t.lock.release()
                t.thread.join(5)


# -- radio ------------------------------------------------------------------

class Air:
    SLOT_MS = 0.02
    DIFS_MS = 0.05
    RETRIES = 7
    TX_QUEUE = 8

    def __init__(self, clock, rng, loss=0.0, dup=0.0, delay_ms=0.0):
        self.k, self.rng = clock, rng
        self.loss, self.dup, self.delay_ms = loss, dup, delay_ms
        self.radios = []
        self.pending = []           # radios with a frame to send
        self.busy = False
        self.tx = {}                # message type -> frames sent
        self.collisions = 0
        self.air_ms = 0.0
        self.drop_hook = None       # fn(src, dst, msg) -> True to lose a frame

    @staticmethod
    def airtime(n):
        return 0.192 + 0.008 * (n + 43)     # long preamble, MAC + vendor header

    def submit(self, radio, frame):
        radio.txq.append(frame)
        if radio not in self.pending:
            self.pending.append(radio)
        self._contend()

    def _contend(self):
        if self.busy or not self.pending:
            return
        self.busy = True
        self.k.after(self.DIFS_MS, self._pick)

    def _pick(self):
        draws = [(self.rng.randrange(32), r) for r in self.pending]
        low = min(d for d, _ in draws)
        winners = [r for d, r in draws if d == low]
        length = max(self.airtime(len(r.txq[0]["msg"])) for r in winners)
        self.air_ms += length
        self.k.after(low * self.SLOT_MS + length, lambda: self._sent(winners))

    def _sent(self, winners):
        self.busy = False
        clash = len(winners) > 1
        if clash:
            self.collisions += 1
        for r in winners:
            f = r.txq[0]
            t = _mtype(f["msg"])
            self.tx[t] = self.tx.get(t, 0) + 1
            again = False
            if f["dst"] == BCAST:
                if not clash:
                    for other in self.radios:
                        if other is not r:
                            self._deliver(r, other, f["msg"])
                f["ok"] = True
            else:
                got = False
                if not clash:
                    for other in self.radios:
                        if other.mac == f["dst"]:
                            got = self._deliver(r, other, f["msg"])
                f["ok"] = got
                if not got and f["tries"] < self.RETRIES:
                    f["tries"] += 1
                    again = True
            if not again:
                r.txq.pop(0)
                f["done"] = True
                self.k.wake(f["task"])
            if not r.txq:
                self.pending.remove(r)
        self._contend()

    def _deliver(self, src, dst, msg):
        if not dst.on or self.rng.random() < self.loss:
            return False
        if self.drop_hook is not None and self.drop_hook(src, dst, msg):
            return False
        for _ in range(2 if self.dup and self.rng.random() < self.dup else 1):
            if self.delay_ms:
                self.k.after(self.rng.random() * self.delay_ms,
                             lambda: dst.arrive(src.mac, msg))
            else:
                dst.arrive(src.mac, msg)
        return True


_TYPES = {}


def _mtype(msg):
    t = _TYPES.get(msg)
    if t is None:
        try:
            d = json.loads(msg)
            t = (d.get("type", "dict") if isinstance(d, dict)
                 else str(d[:1]) if isinstance(d, list) else "raw")
        except ValueError:
            t = "raw"
        if len(_TYPES) > 5000:
            _TYPES.clear()
        _TYPES[msg] = t
    return t


class Radio:
    """One device's ESP-NOW hardware; ESPNow objects are handles on it."""
    HDR = 13                # bytes MicroPython stores ahead of each message

    def __init__(self, air, mac):
        self.air, self.k, self.mac = air, air.k, mac
        self.on = False
        self.rxbuf = 526    # MicroPython's default
        self.rx, self.used = [], 0
        self.txq = []
        self.peers = set()
        self.table = {}
        self.waiter = None
        self.got = self.dropped = 0
        self.dropped_types = {}
        self.max_wait = 0.0     # longest time a frame sat in the buffer
        air.radios.append(self)

    def arrive(self, mac, msg):
        if not self.on:
            return
        self.table[mac] = [-50, int(self.k.now)]
        if self.used + len(msg) + self.HDR > self.rxbuf:
            self.dropped += 1
            t = _mtype(msg)
            self.dropped_types[t] = self.dropped_types.get(t, 0) + 1
            return
        self.used += len(msg) + self.HDR
        self.rx.append((mac, msg, self.k.now))
        self.k.wake(self.waiter)

    def take(self):
        mac, msg, t = self.rx.pop(0)
        self.used -= len(msg) + self.HDR
        self.got += 1
        self.max_wait = max(self.max_wait, self.k.now - t)
        return mac, msg


def _espnow_module(radio):
    k = radio.k

    class ESPNow:
        def active(self, on=None):
            if on is not None:
                radio.on = bool(on)
                if not on:
                    radio.rx, radio.used = [], 0
                    radio.peers.clear()
            return radio.on

        def config(self, *a, rxbuf=None, **kw):
            if rxbuf:
                radio.rxbuf = rxbuf

        def add_peer(self, mac, *a, **kw):
            if mac in radio.peers:
                raise OSError(-12395, "ESP_ERR_ESPNOW_EXIST")
            if len(radio.peers) >= 20:
                raise OSError(-12392, "ESP_ERR_ESPNOW_FULL")
            radio.peers.add(bytes(mac))

        def del_peer(self, mac):
            if mac not in radio.peers:
                raise OSError(-12393, "ESP_ERR_ESPNOW_NOT_FOUND")
            radio.peers.discard(mac)

        @property
        def peers_table(self):
            return radio.table

        def send(self, mac, msg, sync=True):
            msg = msg.encode() if isinstance(msg, str) else bytes(msg)
            if not radio.on:
                raise OSError(-12389, "ESP_ERR_ESPNOW_NOT_INIT")
            if len(msg) > 250:
                raise ValueError("ESP-NOW message over 250 bytes")
            if mac not in radio.peers:
                raise OSError(-12393, "ESP_ERR_ESPNOW_NOT_FOUND")
            if len(radio.txq) >= Air.TX_QUEUE:
                raise OSError(-12391, "ESP_ERR_ESPNOW_NO_MEM")
            f = {"dst": bytes(mac), "msg": msg, "tries": 0, "ok": False,
                 "done": False, "task": k.cur if sync else None}
            radio.air.submit(radio, f)
            while sync and not f["done"]:
                k.wait(1000)
            return f["ok"] if sync else True

        def any(self):
            return bool(radio.rx)

        def irecv(self, timeout=0):
            end = k.now + (timeout or 0)
            while not radio.rx:
                if k.now >= end:
                    return None, None
                radio.waiter = k.cur
                k.wait(end - k.now)
                radio.waiter = None
            mac, msg = radio.take()
            if MSG_MS:
                k.wait(MSG_MS)
            return mac, bytearray(msg)

        recv = irecv

    return _mod("espnow", ESPNow=ESPNow)


# -- devices ----------------------------------------------------------------

def _mod(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    return m


class Stub:
    """Answers any method with nothing (the hub's screen)."""
    def __init__(self, **attrs):
        self.__dict__.update(attrs)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **kw: None


_CODE_CACHE = {}
_PASS = {"json", "binascii", "math", "struct", "hashlib", "io", "errno",
         "collections", "re", "array"}
_PASS |= {"u" + n for n in _PASS}


class Device:
    """A flash directory, a radio and a private set of modules."""

    def __init__(self, room, name, mac, roots):
        self.room, self.k, self.name = room, room.k, name
        self.mac = bytes(int(p, 16) for p in mac.split(":"))
        self.mac_str = mac
        self.radio = Radio(room.air, self.mac)
        self.roots = list(roots)
        self.flash = os.path.join(room.tmp, name)
        os.makedirs(self.flash)
        self.rng = random.Random("%s/%s" % (room.seed, name))
        self.boot_off = self.rng.randrange(1000, 100000)
        self.log = []           # (ms, printed line)
        self.events = []        # (ms, dict) for each printed JSON line
        self.stdin = ""
        self.stdin_task = None
        self.resets = 0
        self.card = None        # text of the NFC card on the reader
        self.moving = False     # True: the accelerometer reads movement
        self.presses = 0
        self.mods = {}
        self.sound = []         # (ms, Hz) each time the buzzer pin is given a tone

    # firmware-facing file system
    def path(self, p):
        p = str(p)
        return os.path.join(self.flash, p.lstrip("/"))

    def _os(self):
        d = self

        def wrap(fn):
            return lambda p, *a: fn(d.path(p), *a)
        return _mod(
            "os", stat=wrap(os.stat), remove=wrap(os.remove), mkdir=wrap(os.mkdir),
            rmdir=wrap(os.rmdir), listdir=lambda p="/": sorted(os.listdir(d.path(p))),
            rename=lambda a, b: os.replace(d.path(a), d.path(b)),
            ilistdir=lambda p="/": [
                (n, 0x4000 if os.path.isdir(os.path.join(d.path(p), n)) else 0x8000, 0,
                 os.path.getsize(os.path.join(d.path(p), n)))
                for n in sorted(os.listdir(d.path(p)))],
            urandom=lambda n: bytes(d.rng.randrange(256) for _ in range(n)),
            statvfs=lambda p: (4096, 4096, 512, 300, 300, 0, 0, 0, 0, 255),
            sync=lambda: None, uname=lambda: types.SimpleNamespace(machine="sim"))

    def _time(self):
        k, off = self.k, self.boot_off
        return _mod(
            "time", ticks_ms=lambda: int(k.now) + off,
            ticks_us=lambda: int((k.now + off) * 1000),
            ticks_diff=lambda a, b: a - b, ticks_add=lambda a, b: a + b,
            sleep_ms=k.wait, sleep=lambda s: k.wait(s * 1000),
            sleep_us=lambda us: None, time=lambda: int(k.now / 1000),
            time_ns=lambda: int(k.now * 1e6))

    def _sys(self):
        d = self

        def print_exception(e, *a):
            d.write("".join(traceback.format_exception(type(e), e, e.__traceback__)))

        def read(n=1):
            out, d.stdin = d.stdin[:n], d.stdin[n:]
            return out

        def readinto(buf):
            c = read(len(buf)).encode()
            buf[:len(c)] = c
            return len(c)
        stdin = types.SimpleNamespace(
            read=read, buffer=types.SimpleNamespace(readinto=readinto, read=read))
        return _mod("sys", stdin=stdin, modules=self.mods, path=["", "/lib"],
                    stdout=types.SimpleNamespace(write=d.write, buffer=None),
                    print_exception=print_exception, platform="esp32",
                    implementation=types.SimpleNamespace(name="micropython", version=(1, 28)))

    def _select(self):
        d = self

        class poll:
            def register(self, *a):
                pass

            def poll(self, ms=0):
                if not d.stdin and ms:
                    d.stdin_task = d.k.cur
                    d.k.wait(ms)
                    d.stdin_task = None
                return [(None, 1)] if d.stdin else []

            def ipoll(self, ms=0):
                return iter(self.poll(ms))
        return _mod("select", poll=poll, POLLIN=1)

    def _machine(self):
        d = self

        class Pin:
            OUT, IN, PULL_UP, PULL_DOWN = 1, 0, 2, 3
            IRQ_FALLING, IRQ_RISING = 2, 1

            def __init__(self, n=None, mode=0, *a, value=None, **kw):
                self.out = value or 0
                self.mode = mode

            def value(self, *v):
                if v:
                    self.out = v[0]
                elif self.mode != Pin.OUT:
                    return 1            # inputs idle high: button not pressed
                return self.out
            __call__ = value

            def on(self):
                self.out = 1

            def off(self):
                self.out = 0

            def irq(self, *a, **kw):
                pass

        class PWM:
            def __init__(self, *a, **kw):
                self._f = 0

            def freq(self, *f):
                if f:
                    self._f = f[0]
                    d.sound.append((d.k.now, f[0]))
                return self._f

            def duty_u16(self, *a):
                return 0
            duty = duty_u16

            def deinit(self):
                pass

        stub = d.load_file(os.path.join(STUBS, "machine.py"), "machine")
        stub.Pin, stub.PWM = Pin, PWM
        stub.I2C = stub.SoftI2C
        stub.unique_id = lambda: d.mac

        def reset():
            raise _Reset()
        stub.reset = stub.soft_reset = reset
        return stub

    def _network(self):
        d = self

        class WLAN:
            def __init__(self, *a):
                pass

            def active(self, *a):
                return True

            def disconnect(self):
                pass

            def config(self, *a, **kw):
                return d.mac if a and a[0] == "mac" else None
        return _mod("network", WLAN=WLAN, STA_IF=0, AP_IF=1)

    def write(self, text):
        t = self.k.now
        for line in str(text).split("\n"):
            if line:
                self.log.append((t, line))
                if line[0] == "{":
                    try:
                        self.events.append((t, json.loads(line)))
                    except ValueError:
                        pass

    # module loading
    def fresh_modules(self):
        self.mods.clear()
        k = self.k

        def d_print(*a, sep=" ", end="\n", **kw):
            self.write(sep.join(str(x) for x in a))

        def d_open(p, mode="r", *a, **kw):
            return open(self.path(p), mode)

        def d_import(name, globs=None, locs=None, fromlist=(), level=0):
            return self.load(name)
        self.bi = dict(builtins.__dict__)
        self.bi.update(print=d_print, open=d_open, __import__=d_import)
        gc = _mod("gc", collect=lambda *a: 0, mem_free=lambda: 100_000,
                  mem_alloc=lambda: 50_000, threshold=lambda *a: 0,
                  enable=lambda: None, disable=lambda: None)
        rnd = _mod("random", **{n: getattr(self.rng, n) for n in (
            "random", "randint", "choice", "randrange", "getrandbits", "uniform", "seed")})
        self.mods.update(
            os=self._os(), time=self._time(), sys=self._sys(), select=self._select(),
            gc=gc, random=rnd, network=self._network(), espnow=_espnow_module(self.radio),
            micropython=_mod("micropython", const=lambda x: x, mem_info=lambda *a: None,
                             native=lambda f: f, viper=lambda f: f,
                             schedule=lambda f, a: f(a), kbd_intr=lambda *a: None))
        # The radio's memory block, whole: fleet.room() sends with no restart.
        self.mods["esp32"] = _mod("esp32", HEAP_DATA=4, idf_heap_info=lambda c: [(0, 0, 25600, 0)])
        self.mods["_thread"] = _mod(
            "_thread", allocate_lock=threading.Lock, stack_size=lambda *a: 0,
            start_new_thread=lambda fn, args: k.spawn(self.name + "+", lambda: fn(*args)))
        for n in ("os", "time", "sys", "select", "random"):
            self.mods["u" + n] = self.mods[n]
        self.mods["machine"] = self._machine()
        self.mods["memprobe"] = self.load_file(os.path.join(STUBS, "memprobe.py"), "memprobe")
        np = self.load_file(os.path.join(STUBS, "neopixel.py"), "neopixel")
        np.NeoPixel.write = lambda s: k.wait(LED_MS)
        self.mods["neopixel"] = np

    def load_file(self, path, name, src=None):
        key = (path, src)
        if key not in _CODE_CACHE:
            if src is None:
                with open(path) as f:
                    src = f.read()
            _CODE_CACHE[key] = compile(src, path, "exec")
        m = _mod(name, __file__=path, __builtins__=self.bi)
        self.mods[name] = m
        try:
            exec(_CODE_CACHE[key], m.__dict__)
        except BaseException:
            self.mods.pop(name, None)
            raise
        return m

    def load(self, name):
        if name in self.mods:
            return self.mods[name]
        for root in self.roots + [self.path("games"), self.flash]:
            p = os.path.join(root, name + ".py")
            if os.path.isfile(p):
                return self.load_file(p, name)
        if name in _PASS:
            return builtins.__import__(name[1:] if name[0] == "u" else name)
        raise ImportError("no module named '%s'" % name)

    def start(self, start_ms):
        self.k.spawn(self.name, self._run, start_ms)

    def _run(self):
        while True:
            self.fresh_modules()
            try:
                self.body()
                return
            except _Reset:
                self.resets += 1
                self.radio.on = False
                self.radio.rx, self.radio.used = [], 0
                self.radio.peers.clear()
                self.k.wait(1500)       # ROM boot
            except _Kill:
                raise
            except BaseException as e:
                self.write("[SIM] %s stopped: %s" % (
                    self.name, "".join(traceback.format_exception(e))))
                self.crashed = True
                return

    crashed = False


def ndef_pages(text):
    rec = b"\xd1\x01" + bytes([len(text) + 3]) + b"T\x02en" + text.encode()
    data = b"\x03" + bytes([len(rec)]) + rec + b"\xfe"
    return data + b"\x00" * (64 - len(data))


class Wand(Device):
    def __init__(self, room, name, mac, tree, device=None, games=()):
        base = os.path.join(tree, WAND_DIR)
        self.base = base
        super().__init__(room, name, mac, [os.path.join(base, "lib"), base])
        os.makedirs(self.path("games"))
        for f in os.listdir(base):          # main.py looks for its games on flash
            if f.endswith(".py") or f == "hubtype.txt":
                shutil.copy(os.path.join(base, f), self.flash)
        for g in games:
            shutil.copy(g, self.path("games"))
        with open(self.path("boot_ok"), "w") as f:
            f.write("1")
        if device:
            with open(self.path("device.json"), "w") as f:
                f.write(json.dumps(device))
        self.accel_ms = self.rng.uniform(*ACCEL_MS)
        self.nfc_extra_ms = self.rng.uniform(*NFC_EXTRA_MS)

    def _drivers(self):
        d, k = self, self.k

        class PN532:
            def __init__(self, *a):
                pass

            def begin(self):
                k.wait(NFC_CMD_MS)
                return 0x32, 1, 6

            def power_down(self):
                k.wait(5)

            def read_passive_target(self, baud=0, timeout=500):
                if d.card is None:
                    k.wait(timeout + d.nfc_extra_ms)
                    return None
                k.wait(NFC_CMD_MS)
                return {"uid": b"\x04\x01\x02\x03", "uid_hex": "04010203", "sak": 0}

            def ntag_read_page(self, page):
                k.wait(NFC_CMD_MS)
                if d.card is None:
                    raise RuntimeError("card gone")
                return ndef_pages(d.card)[(page - 4) * 4:(page - 3) * 4]

        class LIS2DW12:
            def __init__(self, i2c, addr=0x19):
                pass

            def read(self):
                k.wait(d.accel_ms)
                if d.moving:
                    return tuple(d.rng.uniform(0.6, 1.2) for _ in range(3))
                return 0.0, 0.0, 1.0
            data_ready = True

            def __getattr__(self, name):
                return lambda *a, **kw: 0

        class MAX17048:
            voltage, soc = 3.9, 80.0

            def __init__(self, i2c):
                pass

            def read_all(self):
                return 3.9, 80.0

        self.mods["pn532"] = _mod("pn532", PN532=PN532, MIFARE_AUTH_A=0x60, MIFARE_AUTH_B=0x61)
        self.mods["lis2dw12"] = _mod("lis2dw12", LIS2DW12=LIS2DW12, RANGE_2G=4, RANGE_4G=0x14,
                                     RANGE_8G=0x24, RANGE_16G=0x34)
        self.mods["max17048"] = _mod("max17048", MAX17048=MAX17048)

        class OPT3002:
            def __init__(self, i2c):
                raise OSError("no light sensor in the simulator")
        self.mods["opt3002"] = _mod("opt3002", OPT3002=OPT3002)

    def body(self):
        self._drivers()
        self.load("main")       # its last line calls main()

    def tap(self, text, ms=2500):
        self.card = text
        self.k.after(ms, lambda: setattr(self, "card", None))

    def cls(self):
        try:
            with open(self.path("device.json")) as f:
                return json.load(f).get("cls")
        except OSError:
            return None

    def prints(self, text, since=0):
        return [(t, l) for t, l in self.log if t >= since and text in l]


class Hub(Device):
    """kind "dial" or "box"."""

    def __init__(self, room, name, mac, tree, kind="dial", games=()):
        self.kind = kind
        root = os.path.join(tree, DIAL_DIR if kind == "dial" else BOX_DIR)
        super().__init__(room, name, mac, [root])
        os.makedirs(self.path("flash/games"))
        for g in games:
            shutil.copy(g, self.path("flash/games"))
        self.host_id = "%02x%02x" % (self.mac[4], self.mac[5])
        self._id = 0

    def body(self):
        ui = Stub()
        if self.kind == "dial":
            self.mods["dial_board"] = _mod("dial_board", make_reader=None, SCREEN_W=240, SCREEN_H=240)
            m = self.load("bdial_server")
            srv = m.BdialServer()
            srv.ui, srv.st = ui, Stub(_field=False, mode="home", _wait_until=None)
        else:
            self.mods["buttons"] = _mod("buttons", Buttons=Stub)
            self.mods["card_writer"] = _mod("card_writer", NfcWriter=Stub, existing_text=None,
                                            write_text=None)
            self.mods["bbox_ui"] = _mod("bbox_ui", BboxUI=lambda: ui)
            m = self.load("bbox_server")
            srv = m.BboxServer()
        self.srv = srv
        srv._load_stats()
        srv._boot_scan_games()
        self._hub_loop(srv, m.HEARTBEAT_MS)

    def _hub_loop(self, srv, heartbeat_ms):
        # The while loop of BdialServer.run() / BboxServer.run().
        time = self.mods["time"]
        last_hb = time.ticks_ms()
        while srv.running:
            srv.link.pump(idle_ms=20, drain_ms=40)
            self.k.wait(HUB_WORK_MS)
            srv._serve()
            now = time.ticks_ms()
            if time.ticks_diff(now, last_hb) > heartbeat_ms:
                last_hb = now
            time.sleep_ms(1)

    def cmd(self, cmd, **kw):
        """Send one app command over the fake USB serial. Returns its id."""
        self._id += 1
        kw.update(cmd=cmd, id=self._id)
        self.stdin += json.dumps(kw) + "\n"
        self.k.wake(self.stdin_task)
        return self._id

    def got(self, typ, since=0):
        return [(t, e) for t, e in self.events if t >= since and e.get("type") == typ]


class Room:
    def __init__(self, seed=1, loss=0.0, dup=0.0, delay_ms=0.0):
        self.seed = seed
        self.k = Clock()
        self.rng = random.Random("room/%s" % seed)
        self.air = Air(self.k, random.Random("air/%s" % seed), loss, dup, delay_ms)
        self.tmp = tempfile.mkdtemp(prefix="roomsim-")
        self.wands, self.hubs = [], []

    def add_wand(self, mac, tree=CODE, start_ms=None, **kw):
        w = Wand(self, "wand%02d" % len(self.wands), mac, tree, **kw)
        self.wands.append(w)
        w.start(self.rng.uniform(0, 3000) if start_ms is None else start_ms)
        return w

    def add_hub(self, mac, tree=CODE, **kw):
        h = Hub(self, "hub%d" % len(self.hubs), mac, tree, **kw)
        self.hubs.append(h)
        h.start(self.rng.uniform(0, 500))
        return h

    def wait(self, ms):
        self.k.wait(ms)

    def now(self):
        return self.k.now

    def close(self):
        self.k.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


def export_tree(rev, dest):
    """Copy the wand, Dial and Box firmware of a git revision to dest."""
    os.makedirs(dest, exist_ok=True)
    tar = subprocess.run(["git", "archive", rev, WAND_DIR, DIAL_DIR, BOX_DIR],
                         cwd=CODE, stdout=subprocess.PIPE, check=True).stdout
    subprocess.run(["tar", "x", "-C", dest], input=tar, check=True)
    return dest
